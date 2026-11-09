from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.enums.login_state import LoginState


@dataclass(frozen=True)
class LoginSession:
    """One pending `claude auth login` of the Factory config folder (FR-39, AD-25).

    It holds the authorize URL, a secret: the runner keeps it in `registry/login.json` (mode `0600`) and
    answers it only to the User's caller. A `repr` of this entity must never reach a log line.
    """

    url: str
    started_at: datetime
    deadline: datetime
    state: LoginState = LoginState.PENDING

    def expired(self, now: datetime) -> bool:
        return now >= self.deadline

    def to_document(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "started_at": _date(self.started_at),
            "deadline": _date(self.deadline),
            "state": str(self.state),
        }

    @classmethod
    def from_document(cls, document: Any) -> LoginSession | None:
        """The saved login; None when the file holds no usable one."""
        if not isinstance(document, dict):
            return None
        url = document.get("url")
        started_at = _moment(document.get("started_at"))
        deadline = _moment(document.get("deadline"))
        if not isinstance(url, str) or not url or started_at is None or deadline is None:
            return None
        try:
            state = LoginState(document.get("state", LoginState.PENDING))
        except ValueError:
            return None
        return cls(url, started_at, deadline, state)


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value).astimezone(UTC)
    except ValueError:
        return None


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
