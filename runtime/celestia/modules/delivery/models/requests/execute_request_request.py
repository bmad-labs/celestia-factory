from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller
from celestia.shared.domain.entities.config import name_of, pronouns_of
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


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
        )

    def submitted_fields(self) -> dict[str, object]:
        """The `request.submitted` fields: every field the call named, and none it left out."""
        fields: dict[str, object] = {"action": self.action}
        for name in ("story_id", "pr", "sha", "lab_id", "work_unit", "names", "board_status"):
            value = getattr(self, name)
            if value is not None:
                fields[name] = value
        if self.names is not None:
            fields["names"] = _submitted_names(self.names)
        return fields


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _submitted_names(names: dict[str, object]) -> dict[str, str]:
    """The request record keeps each member as `Name (pronouns)`, so a changed pronoun is other input.

    `P_REQUEST_SUBMITTED` holds `{lab, dev, validator}` strings. The member string carries the pronouns
    beside the bare name, the prose form an Agent reads; `lab.created` keeps the two fields apart.
    """
    submitted = {key: name_of(value) for key, value in names.items()}
    for member in ("dev", "validator"):
        submitted[member] = f"{name_of(names.get(member))} ({pronouns_of(names.get(member))})"
    return submitted
