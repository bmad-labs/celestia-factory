import re
from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import (
    bound_caller,
    change_explanation,
    user_text,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.change_explanation import ChangeExplanation
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The PR kinds whose PR names its Factory Story (AD-23) and shows a picture of its change.
STORY_ID_KINDS = frozenset({"story", "setup"})
# A GitHub login: letters, digits, hyphens and underscores, at most 39 characters, starting with a letter
# or digit. An Enterprise Managed User login is `<handle>_<shortcode>`, so the underscore is a real login.
LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_-]{0,38})$")


@dataclass(frozen=True)
class OpenPullRequestRequest:
    """`agent.pr.open`: the PR kind picks the base (AD-23); the Agent never chooses it.

    `draft` and `assignee` are RD-6's: a Plan PR that carries the split question opens as a draft assigned
    to the User, so GitHub notifies the User. `assignee` is the `user_github_login` the PO reads from
    `factory.toml`, never a login it picks.
    """

    agent_id: str
    role: Role
    request_id: str
    kind: str
    branch: str
    title: str
    summary: str
    body: str
    story_id: str | None = None
    draft: bool = False
    assignee: str | None = None
    explanation: ChangeExplanation | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> OpenPullRequestRequest:
        call = bound_caller(caller)
        kind = str(params["kind"])
        story_id = params.get("story_id")
        # A Setup PR names its Story too: the runner writes that Story's `done` on the next sync (AD-23).
        if kind in STORY_ID_KINDS and not story_id:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"story_id: a `{kind}` PR names the Factory Story id; add it",
            )
        assignee = params.get("assignee")
        draft = _draft(params.get("draft"))
        if draft and kind != "plan":
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"draft: only a Plan PR opens as a draft (RD-6); a {kind} PR sets no draft",
            )
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            kind=kind,
            branch=str(params["branch"]),
            title=user_text(params, "title"),
            summary=user_text(params, "summary"),
            body=user_text(params, "body"),
            story_id=story_id,
            draft=draft,
            assignee=_assignee(assignee),
            explanation=_explanation(params.get("explanation"), kind),
        )


def _draft(value: object) -> bool:
    """`draft` is a boolean, so a string like `"false"` never reaches `gh pr create --draft` (CF101)."""
    if value is None:
        return False
    if not isinstance(value, bool):
        raise FactoryError(ErrorCode.INPUT_INVALID, "draft: a boolean true or false; the PR is a draft")
    return value


def _explanation(value: Any, kind: str) -> ChangeExplanation | None:
    """What a Story or a Setup PR changes; the runner checked its shape against the contract of the call."""
    if kind not in STORY_ID_KINDS:
        if value is not None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"explanation: only a `story` or `setup` PR carries it; leave it out of a `{kind}` PR",
            )
        return None
    if value is None:
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            f"explanation: a `{kind}` PR shows the User what it changes; say it with `headline`, `before`, "
            "`after` and `changes`",
        )
    return change_explanation(value)


def _assignee(value: object) -> str | None:
    """`assignee` is one GitHub login or absent; a blank or malformed value is `CF101` naming the field."""
    if value is None:
        return None
    if not isinstance(value, str) or not LOGIN.match(value):
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            "assignee: one GitHub login, letters, digits, hyphens and underscores; use the User's "
            "`user_github_login`",
        )
    return value
