"""What an Agent GitHub write carries and who may make it (AD-14, AD-16, AD-23).

Every free-text body starts with the Agent's display name and Role, and ends with a hidden marker that
names the fixed id and the outside-action key. The key is the idempotency token of one call: the runner
looks for it on GitHub before it writes and returns the object it finds (AD-16).
"""

import hashlib
import logging
import re
from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path

from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import (
    PLAN_BRANCH_PREFIX,
    RETRO_BRANCH_PREFIX,
    SETUP_BRANCH_PREFIX,
)
from celestia.shared.domain.constants.labels import CATEGORY_LABELS, MANUAL_LABEL
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.escalation_status import EscalationStatus
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import RUNNER
from celestia.shared.domain.rules.role_title import ROLE_TITLES
from celestia.shared.domain.types.github_objects import Comment, IssueComment, OpenPull
from celestia.shared.domain.types.main_branch import MainBranch

logger = logging.getLogger(__name__)

# AD-23: the PR kind picks the base, and never the Agent. Wiki publish is the runner's and not here.
PR_BASES: dict[str, str] = {
    "story": "staging",
    "plan": "staging",
    "retro": "staging",
}
# These kinds target the main branch, whose name `factory.toml` `main_branch` gives.
MAIN_PR_KINDS = frozenset({"blueprint", "proposal", "setup"})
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
_QUESTION_MARKER = re.compile(r"<!-- factory-agent=[^;]+; question=true(?P<keys>(?:; key=[^;\s]+)+) -->\s*\Z")
_OWNER_MARKER = re.compile(r"<!-- factory-agent=(?P<agent>[^;\s]+); key=[^;\s]+ -->")
_BOT_SUFFIX = "[bot]"
_OBJECT_URL = re.compile(r"^https://github\.com/[^/]+/[^/]+/(?:issues|pull)/(\d+)(?:[/#?].*)?$")


class QuestionOpen(Exception):
    """A second question on a PR whose first one still waits for the User; the caller answers `CF101`."""

    def __init__(self, number: int, escalation: Escalation) -> None:
        super().__init__(
            f"PR {number} already asks the User one question, and it has no answer yet: "
            f"“{escalation.question}” (Escalation {escalation.id}); wait for that answer, then ask"
        )


def agent_header(display_name: str, role: Role) -> str:
    """The first line of every Agent body: `**[<display name> · <Role>]**`."""
    return f"**[{display_name} · {ROLE_TITLES[role]}]**"


def agent_marker(agent_id: str, key: str) -> str:
    """The last line of every Agent body: the hidden marker with the fixed id and the key (AD-16)."""
    return f"<!-- factory-agent={agent_id}; key={key} -->"


def question_marker(agent_id: str, keys: Sequence[str]) -> str:
    """The marker of a question to the User; it keeps the key of every request the comment ever answered."""
    named = "".join(f"; key={key}" for key in keys)
    return f"<!-- factory-agent={agent_id}; question=true{named} -->"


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


def ask_once(
    github: GitHubApi,
    number: int,
    target: str,
    text: str,
    display_name: str,
    role: Role,
    agent_id: str,
    request_id: str,
    user_login: str,
    escalations: Iterable[Escalation],
) -> Comment:
    """The one open question comment of a PR or issue: edited while the User has not answered, else a new one.

    A request id the place already holds answers its comment and writes nothing, so a late retry never puts
    older words back. An Agent is refused (`QuestionOpen`) while the question of any open Escalation on the PR
    has no word from the User since it was posted. The User's word decides and not the record: an answer that
    asks for changes to a Silver PR writes no record. The runner is never refused, since that would block the
    grade: it asks in a comment of its own. A question on a PR assigns the PR to the User
    first, which is what sends the GitHub notice.
    """
    key = outside_action_key("comment", f"{target}-{number}", request_id)
    comments = github.issue_comments(number)
    written = next((comment for comment in comments if key in comment.body), None)
    if written is not None:
        return Comment(written.id, written.url)
    waiting = _waiting_escalations(escalations, number, agent_id)
    asked = _question_comments(comments, github.bot_login())
    if agent_id == RUNNER:
        asked = [comment for comment in asked if _holder(comment, waiting) is None]
    last_word = _last_user_word(github, number, target, user_login, comments) if asked else None
    unanswered = [comment for comment in asked if last_word is None or last_word < comment.created_at]
    for comment in unanswered:
        holder = _holder(comment, waiting)
        if holder is not None:
            raise QuestionOpen(number, holder)
    replaced = unanswered[-1] if unanswered else None
    if target == "pr":
        _assign_user(github, number, user_login)
    keys = [*(_question_keys(replaced) if replaced is not None else ()), key]
    body = f"{agent_header(display_name, role)}\n\n{text}\n\n{question_marker(agent_id, keys)}"
    if replaced is None:
        return github.comment(number, body)
    return github.edit_comment(replaced.id, body)


def question_waits(
    github: GitHubApi, number: int, user_login: str, escalations: Iterable[Escalation]
) -> bool | None:
    """Whether a question on the PR still waits for the User; None when nobody asked one there.

    The User's word ends the wait, as in `ask_once`. An Escalation that ended waits for nobody, even when
    the User never wrote. Only the default of an approval question changes nothing: the PR still waits.
    """
    comments = github.issue_comments(number)
    asked = _question_comments(comments, github.bot_login())
    if not asked:
        return None
    ended = {
        outside_action_key("comment", f"pr-{number}", escalation.request_id)
        for escalation in escalations
        if escalation.on_pr
        and escalation.pr == number
        and not escalation.is_open
        and not (
            escalation.status is EscalationStatus.DEFAULT_USED
            and escalation.escalation_kind == EscalationKind.SILVER_REVIEW
        )
    }
    # An edited comment keeps the keys of the questions it replaced; the last key is the one it shows.
    live = [comment for comment in asked if _question_keys(comment)[-1] not in ended]
    if not live:
        return False
    last_word = _last_user_word(github, number, "pr", user_login, comments)
    return any(last_word is None or last_word < comment.created_at for comment in live)


def pr_owner(body: str) -> str | None:
    """The fixed id of the Agent that opened the PR, from the last marker of its text; None without one.

    The runner writes that marker under the words of the Agent. The User may add words of their own below it.
    """
    markers = _OWNER_MARKER.findall(body)
    return markers[-1] if markers else None


def _waiting_escalations(
    escalations: Iterable[Escalation], number: int, agent_id: str
) -> dict[str, Escalation]:
    """The comment key of each open question on the PR that this caller must leave as it is.

    The runner replaces its own Silver question, because the new grade supersedes it.
    """
    return {
        outside_action_key("comment", f"pr-{number}", escalation.request_id): escalation
        for escalation in escalations
        if escalation.on_pr
        and escalation.pr == number
        and escalation.is_open
        and not (agent_id == RUNNER and escalation.opener == RUNNER)
    }


def _holder(comment: IssueComment, waiting: dict[str, Escalation]) -> Escalation | None:
    """The open Escalation whose question this comment shows, or None."""
    return next((waiting[key] for key in _question_keys(comment) if key in waiting), None)


def _question_comments(comments: Iterable[IssueComment], bot_login: str) -> list[IssueComment]:
    """The Factory's question comments, oldest first; a marker another account pasted does not count.

    `gh` names the App without the `[bot]` ending that the REST API adds.
    """
    ours = bot_login.removesuffix(_BOT_SUFFIX)
    return [
        comment
        for comment in comments
        if comment.author.removesuffix(_BOT_SUFFIX) == ours and _question_keys(comment)
    ]


def _question_keys(comment: IssueComment) -> tuple[str, ...]:
    """The request keys a question comment carries; empty for a comment that asks nothing."""
    match = _QUESTION_MARKER.search(comment.body)
    return tuple(match["keys"].split("; key=")[1:]) if match is not None else ()


def _last_user_word(
    github: GitHubApi, number: int, target: str, user_login: str, comments: Iterable[IssueComment]
) -> datetime | None:
    """When the User last wrote on the place; a PR review counts too. None when the User never did."""
    user = user_login.casefold()
    times = [comment.created_at for comment in comments if comment.author.casefold() == user]
    if target == "pr":
        reviews = github.pull_reviews(number)
        times += [review.submitted_at for review in reviews if review.author.casefold() == user]
    return max(times, default=None)


def _assign_user(github: GitHubApi, number: int, user_login: str) -> None:
    try:
        github.assign(number, user_login)
    except Exception as error:  # noqa: BLE001 -- the assignment is a notice; the question still goes out
        logger.warning("PR %d was not assigned to the User: %r", number, error)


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


def pr_base(kind: str, main_branch: MainBranch) -> str:
    """The base branch of a PR kind (AD-23); an unknown kind has no base."""
    if kind in MAIN_PR_KINDS:
        return main_branch.name
    return PR_BASES[kind]


def needs_manual_label(pull: OpenPull, main_branch: MainBranch) -> bool:
    """True for a Factory PR into the main branch, where the User merges by default, with no label yet.

    GitHub compares label names without case, so a repository's own `manual` label counts.
    """
    kind, separator, _ = pull.branch.partition("/")
    return (
        pull.by_factory
        and bool(separator)
        and kind in MAIN_PR_KINDS
        and pull.base == main_branch.name
        and MANUAL_LABEL.casefold() not in (label.casefold() for label in pull.labels)
    )


def category_label(branch: str) -> str | None:
    """What a PR is for, from the start of its head branch; None for a branch of no Factory kind."""
    kind, separator, _ = branch.partition("/")
    return CATEGORY_LABELS.get(kind) if separator else None


def needs_category_label(pull: OpenPull) -> bool:
    """True for a Factory PR that carries no category yet; GitHub compares label names without case.

    A category the User put there instead stays, so a PR never carries two.
    """
    known = {category.casefold() for category in CATEGORY_LABELS.values()}
    return (
        pull.by_factory
        and category_label(pull.branch) is not None
        and known.isdisjoint(label.casefold() for label in pull.labels)
    )


def label_category(github: GitHubApi, number: int, branch: str) -> bool:
    """Set the category of one PR; False when GitHub refused it."""
    category = category_label(branch)
    if category is None:
        return True
    try:
        github.add_category_label(number, category)
    except Exception as error:  # noqa: BLE001 -- a label never stops the open, the merge or the watch
        logger.warning("PR %d did not get the label %s: %r", number, category, error)
        return False
    return True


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
