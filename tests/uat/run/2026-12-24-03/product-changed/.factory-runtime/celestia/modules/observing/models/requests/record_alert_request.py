from dataclasses import dataclass, replace
from typing import Any

from celestia.shared.domain.constants.alerts import ALERT_RULES
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# `P_ALERT`: the fields a guard alert carries, beside its own request id.
ALERT_FIELDS = ("rule", "agent_id", "session_id", "tool", "target")
REQUIRED_FIELDS = (*ALERT_FIELDS, "request_id")


@dataclass(frozen=True)
class RecordAlertRequest:
    """One `guard.alert` to append, from a hook or from a spooled report (AD-9)."""

    rule: str
    agent_id: str
    session_id: str
    tool: str
    target: str
    request_id: str

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> RecordAlertRequest:
        missing = [
            name for name in REQUIRED_FIELDS if not isinstance(params.get(name), str) or not params[name]
        ]
        if missing:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"hook.alert: missing {', '.join(sorted(missing))}")
        if params["rule"] not in ALERT_RULES:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"hook.alert: unknown rule {params['rule']!r}")
        return cls(**{name: params[name] for name in REQUIRED_FIELDS})

    def under(self, agent_id: str, session_id: str) -> RecordAlertRequest:
        """The same alert, attributed to the caller the socket bound: never the ids the input claims."""
        return replace(self, agent_id=agent_id, session_id=session_id)

    def fields(self) -> dict[str, str]:
        return {name: getattr(self, name) for name in ALERT_FIELDS}
