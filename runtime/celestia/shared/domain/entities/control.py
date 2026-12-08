from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

DEFAULT_PAUSE_REASON = "User asked"
CONTROL = "control.json"


@dataclass(frozen=True)
class ControlState:
    """`.factory/control.json`: the User's switches (AD-1, AD-12).

    A missing file means a running Factory with no Agent held, which is what a fresh product repo has
    until `control.*` writes it.

    A pause can have more than one open reason: the User asks and a plan limit waits and the login is
    lost, all at once. `pause_reasons` keeps every open one, so releasing one reason never releases
    another; `pause_reason` is the words the status line shows, and the User's own reason outranks a
    runner reason.
    """

    paused: bool = False
    holds: frozenset[str] = frozenset()
    # Present only while paused: when, and in plain words why (06-data-modeling `control.jsonc`).
    paused_at: datetime | None = None
    pause_reason: str | None = None
    pause_reasons: tuple[str, ...] = ()

    @classmethod
    def from_document(cls, document: Any) -> ControlState:
        """The state of one `control.json`; an absent file is a running Factory with no Agent held.

        A document that is not a JSON object, or whose `paused` is not a boolean, raises `ValueError`: two
        readers of one file must agree, and a control file this build cannot read must not read as running
        where a pause decides whether work starts. A caller that only reports or wakes catches it and counts
        the Factory as running, which `read_control` does; the claim and the request path refuse `CF410`.
        """
        if document is None:
            return cls()
        if not isinstance(document, Mapping):
            # The value comes from a file, not from a caller, so a bad body is a bad value (TRY004).
            raise ValueError(  # noqa: TRY004
                f"{CONTROL} is not a JSON object ({type(document).__name__})"
            )
        paused = document.get("paused")
        if not isinstance(paused, bool):
            raise ValueError(f"{CONTROL} names no boolean `paused` ({paused!r})")  # noqa: TRY004
        holds = document.get("holds")
        reason = document.get("pause_reason")
        return cls(
            paused=paused,
            holds=frozenset(hold for hold in holds if isinstance(hold, str))
            if isinstance(holds, list)
            else frozenset(),
            paused_at=_moment(document.get("paused_at")),
            pause_reason=reason if isinstance(reason, str) and reason else None,
            pause_reasons=_reasons(document.get("pause_reasons"), reason),
        )

    def has_pause(self, reason: str) -> bool:
        """True while this reason is one of the open ones."""
        return reason in self.pause_reasons

    def to_document(self, now: datetime, pause_reason: str = DEFAULT_PAUSE_REASON) -> dict[str, Any]:
        """The whole file: the switches, `paused_at` and the open reasons only while paused."""
        document: dict[str, Any] = {
            "paused": self.paused,
            "holds": sorted(self.holds),
            "updated_at": _date(now),
        }
        if self.paused:
            reasons = self.pause_reasons or (self.pause_reason or pause_reason,)
            document["paused_at"] = _date(self.paused_at or now)
            document["pause_reasons"] = list(reasons)
            document["pause_reason"] = DEFAULT_PAUSE_REASON if DEFAULT_PAUSE_REASON in reasons else reasons[0]
        return document

    def is_held(self, agent_id: str) -> bool:
        """True when the User holds this Agent: no `send-keys` wake reaches its pane."""
        return agent_id in self.holds


def _reasons(value: Any, reason: Any) -> tuple[str, ...]:
    """Every open reason, from the list, or the one `pause_reason` a file written before it holds."""
    if isinstance(value, list):
        return tuple(entry for entry in value if isinstance(entry, str) and entry)
    return (reason,) if isinstance(reason, str) and reason else ()


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
