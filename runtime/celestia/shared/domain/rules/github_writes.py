"""What an Agent GitHub write carries and who may make it (AD-14, AD-16, AD-23).

Every free-text body starts with the Agent's display name and Role, and ends with a hidden marker that
names the fixed id and the outside-action key. The key is the idempotency token of one call: the runner
looks for it on GitHub before it writes and returns the object it finds (AD-16).
"""

import hashlib
import re
from collections.abc import Iterable
from pathlib import Path

from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import (
    PLAN_BRANCH_PREFIX,
    RETRO_BRANCH_PREFIX,
    SETUP_BRANCH_PREFIX,
)
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.github_objects import Comment

# Human titles of the fixed Roles. The Term Set names Agents, not Roles, so the header of a body uses these.
ROLE_TITLES: dict[Role, str] = {
    Role.PO: "PO",
    Role.ARCHITECT: "Architect",
    Role.DELIVERY_MANAGER: "Delivery Manager",
    Role.REVIEW_LEAD: "Review Lead",
    Role.OPERATIONS_DIRECTOR: "Operations Director",
    Role.DEV: "Dev Agent",
    Role.VALIDATOR: "App Validator",
}
# AD-23: the PR kind picks the base, and never the Agent. Wiki publish is the runner's and not here.
PR_BASES: dict[str, str] = {
    "story": "staging",
    "plan": "staging",
    "retro": "staging",
    "blueprint": "main",
    "proposal": "main",
    "setup": "main",
}
PR_KIND_ROLES: dict[str, tuple[Role, ...]] = {
    "story": (Role.DEV,),
    "plan": (Role.PO,),
    "retro": (Role.DELIVERY_MANAGER,),
    "blueprint": (Role.PO, Role.ARCHITECT),
    "proposal": (Role.OPERATIONS_DIRECTOR,),
    "setup": (Role.DEV,),
}
# The branch kinds each Role owns (AD-8, AD-23); a Dev Agent's own kind names its Story (see `own_branch`).
BRANCH_PREFIXES: dict[Role, tuple[str, ...]] = {
    Role.PO: (PLAN_BRANCH_PREFIX, "blueprint/"),
    Role.ARCHITECT: ("blueprint/",),
    Role.DELIVERY_MANAGER: (RETRO_BRANCH_PREFIX,),
    Role.OPERATIONS_DIRECTOR: ("proposal/",),
}
# The Roles that may assign the User to an issue (`github.md` field sources).
ASSIGN_USER_ROLES = frozenset({Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR})
_STORY_WORKTREE = "story-"
_KEY_DIGEST = 12
_OBJECT_URL = re.compile(r"^https://github\.com/[^/]+/[^/]+/(?:issues|pull)/(\d+)(?:[/#?].*)?$")


def agent_header(display_name: str, role: Role) -> str:
    """The first line of every Agent body: `**[<display name> · <Role>]**`."""
    return f"**[{display_name} · {ROLE_TITLES[role]}]**"


def agent_marker(agent_id: str, key: str) -> str:
    """The last line of every Agent body: the hidden marker with the fixed id and the key (AD-16)."""
    return f"<!-- factory-agent={agent_id}; key={key} -->"


def body_for(text: str, display_name: str, role: Role, agent_id: str, key: str) -> str:
    """One Agent body: the header, the text, then the marker."""
    return f"{agent_header(display_name, role)}\n\n{text}\n\n{agent_marker(agent_id, key)}"


def comment_once(
    github: GitHubApi,
    number: int,
    target: str,
    text: str,
    display_name: str,
    role: Role,
    agent_id: str,
    request_id: str,
    in_reply_to: int | None = None,
) -> Comment:
    """One Agent comment, with the lookup that makes a retry answer the comment the first call wrote (AD-16).

    `target` is `pr` or `issue` and is part of the key, so one request id writes one comment at one place.
    A review-thread reply is looked up in the review comments, where the reply itself lives.
    """
    key = outside_action_key("comment", f"{target}-{number}", request_id)
    existing = github.find_comment(number, key, review_thread=in_reply_to is not None)
    if existing is not None:
        return existing
    body = body_for(text, display_name, role, agent_id, key)
    return github.comment(number, body, in_reply_to)


def display_name_of(agent_id: str, sessions: Iterable[Session]) -> str:
    """The Agent's display name from its registry entry: the name its launch and its tmux window carry."""
    return next((session.display_name for session in sessions if session.agent_id == agent_id), agent_id)


def outside_action_key(kind: str, target: str, request_id: str) -> str:
    """`<kind>:<story-or-pr>:<sha-or-seq>` (AD-16), stable for every retry of one call.

    The digest of the request id plays the `<sha-or-seq>` part: a retry sends the same request id, so it
    computes the same key and the lookup finds the write that went through.
    """
    digest = hashlib.sha256(request_id.encode("utf-8")).hexdigest()[:_KEY_DIGEST]
    return f"{kind}:{target}:{digest}"


def pr_base(kind: str) -> str:
    """The base branch of a PR kind (AD-23); an unknown kind has no base."""
    return PR_BASES[kind]


def issue_or_pr_number(url: str) -> int | None:
    """The number in an issue or PR URL; None for a link that names neither."""
    match = _OBJECT_URL.match(url.strip())
    return int(match.group(1)) if match is not None else None


def may_open_kind(role: Role, kind: str) -> bool:
    """True when AD-23 makes this Role the author of this PR kind."""
    return role in PR_KIND_ROLES.get(kind, ())


def may_assign_user(role: Role) -> bool:
    """The DM, the Review Lead and the Operations Director may assign the User to an issue."""
    return role in ASSIGN_USER_ROLES


def own_branch(role: Role, worktree: Path, branch: str, setup_branch: str | None = None) -> bool:
    """True when `branch` is the caller's own branch: its Role's kind, and its own Story for a Dev Agent.

    A shared Role's worktree is `<work>/<role>`; a Dev Agent's is `<work>/lab-<n>/story-<id>`, so the Story
    id comes from the folder AD-8 gives it (AD-23: a Dev Agent pushes only its own Story branch). A Dev
    worktree whose `worktrees.json` entry says `kind: setup` also owns that one recorded `setup/<slug>`
    branch, and no other setup branch: a setup Story starts on `main`, so its name carries no Story id.
    """
    if role is Role.DEV:
        story = worktree.name.removeprefix(_STORY_WORKTREE)
        if not worktree.name.startswith(_STORY_WORKTREE) or not story:
            return False
        # A setup worktree owns the one recorded `setup/<slug>` branch and no `story/` branch: a setup
        # Story starts on `main`, so its spec is no Ticket Tree file its PR may carry (AD-23, J13).
        if setup_branch is not None:
            return branch == setup_branch and branch.startswith(SETUP_BRANCH_PREFIX)
        return branch.startswith(f"story/{story}-")
    return any(branch.startswith(prefix) for prefix in BRANCH_PREFIXES.get(role, ()))
