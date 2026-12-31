from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller
from celestia.shared.domain.entities.config import name_of, pronouns_of
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.user_message import raw_id_problem
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ChangeWords:
    """One change of a `merge-proposal`, in words for the User."""

    change: str
    reason: str


@dataclass(frozen=True)
class ExecuteRequestRequest:
    """`agent.request`: the DM's ask, with the fields its action needs and no identity of its own.

    The conditional rules live in the command schema (`03-ingress-api`), so a `merge` arrives with `pr`
    and `sha`, and a Plan merge also names the `work_unit` its Decision Record approves.
    """

    agent_id: str
    role: Role
    request_id: str
    action: str
    story_id: str | None = None
    pr: int | None = None
    sha: str | None = None
    lab_id: str | None = None
    work_unit: str | None = None
    names: dict[str, object] | None = None
    board_status: str | None = None
    changes: tuple[ChangeWords, ...] | None = None
    # A record written before `changes` holds one `change` and `reason`; it replays as it was written.
    single_change: bool = False
    story_ids: tuple[str, ...] | None = None
    # A record written before the pronoun fields replays without them, so its identity stays unchanged.
    carry_pronouns: bool = True

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> ExecuteRequestRequest:
        call = bound_caller(caller)
        pr = params.get("pr")
        if pr is not None and (not isinstance(pr, int) or isinstance(pr, bool)):
            raise FactoryError(ErrorCode.INPUT_INVALID, f"pr: {pr!r} is not a pull request number")
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            action=str(params["action"]),
            story_id=_text(params.get("story_id")),
            pr=pr,
            sha=_text(params.get("sha")),
            lab_id=_text(params.get("lab_id")),
            work_unit=_text(params.get("work_unit")),
            names=params.get("names"),
            board_status=_text(params.get("board_status")),
            changes=_changes(params),
            story_ids=tuple(map(str, params["story_ids"])) if "story_ids" in params else None,
        )

    def submitted_fields(self) -> dict[str, object]:
        """The `request.submitted` fields: every field the call named, and none it left out."""
        fields: dict[str, object] = {"action": self.action}
        for name in (
            "story_id",
            "pr",
            "sha",
            "lab_id",
            "work_unit",
            "names",
            "board_status",
        ):
            value = getattr(self, name)
            if value is not None:
                fields[name] = value
        if self.story_ids is not None:
            fields["story_ids"] = list(self.story_ids)
        if self.changes is not None:
            listed = [{"change": words.change, "reason": words.reason} for words in self.changes]
            fields.update(listed[0] if self.single_change else {"changes": listed})
        if self.names is not None:
            fields["names"] = {key: name_of(value) for key, value in self.names.items()}
            if self.carry_pronouns:
                for member in ("dev", "validator"):
                    fields[f"{member}_pronouns"] = pronouns_of(self.names.get(member))
        return fields


def _changes(params: dict[str, Any]) -> tuple[ChangeWords, ...] | None:
    entries = params.get("changes")
    if entries is None:
        return None
    return tuple(
        ChangeWords(
            _user_text(entry, "change", f"changes.{index}.change"),
            _user_text(entry, "reason", f"changes.{index}.reason"),
        )
        for index, entry in enumerate(entries)
    )


def _user_text(params: dict[str, Any], name: str, field: str) -> str:
    """A text the User reads on GitHub: present, and it holds no record id (FR-20)."""
    text = _text(params.get(name))
    if text is None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{field}: give this text")
    problem = raw_id_problem(text)
    if problem is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{field}: {problem}")
    return text


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
