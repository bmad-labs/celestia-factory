from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.types.auth_status import AuthStatus

DEFAULT_PAUSE_REASON = "User asked"
LOGIN_PAUSE_REASON = "Claude Code is not logged in; run `celestia login`."
PLAN_PAUSE_REASON = "The plan rate limit was reached; the Factory waits for the reset."
BUDGET_PAUSE_REASON = "The budget guard is on; the Factory waits for the next day or the User."
LOGIN_RESUMED = "The login is back; the Factory resumed."
LOGIN_RUNNING = "The login is back; the Factory is running."
LOGIN_STAYS_PAUSED = "The login is back; the Factory stays paused."
LOGIN_STAYS_PAUSED_PLAN = "The login is back; the Factory stays paused: the plan rate limit."
LOGIN_STAYS_PAUSED_BUDGET = "The login is back; the Factory stays paused: the budget guard."
CONTROL = "control.json"


@dataclass(frozen=True)
class ResumeDecision:
    """What a release path may do: whether to resume, whether the login cleanup runs, and the words.

    `relabel_login` asks a plan pause to take the login reason while the login is lost;
    `relabel_reason` names the guard reason when the login is back but a guard keeps the pause.
    """

    resume: bool
    cleanup: bool
    relabel_login: bool
    relabel_reason: str | None
    outcome: str | None


@dataclass(frozen=True)
class ControlState:
    """`.factory/control.json`: the User's switches (AD-1, AD-12).

    A missing file means a running Factory with no Agent held, which is what a fresh product repo has
    until `control.*` writes it.

    One pause holds one reason. The writer keeps the precedence: a User pause always writes its own
    reason, and a runner pause writes only when no pause is open, so a login or plan pause never
    overwrites the User's words.
    """

    paused: bool = False
    holds: frozenset[str] = frozenset()
    # Present only while paused: when, and in plain words why (06-data-modeling `control.jsonc`).
    paused_at: datetime | None = None
    pause_reason: str | None = None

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
        )

    def to_document(self, now: datetime, pause_reason: str = DEFAULT_PAUSE_REASON) -> dict[str, Any]:
        """The whole file: the switches, `paused_at` and `pause_reason` only while paused."""
        document: dict[str, Any] = {
            "paused": self.paused,
            "holds": sorted(self.holds),
            "updated_at": _date(now),
        }
        if self.paused:
            document["paused_at"] = _date(self.paused_at or now)
            document["pause_reason"] = self.pause_reason or pause_reason
        return document

    def is_held(self, agent_id: str) -> bool:
        """True when the User holds this Agent: no `send-keys` wake reaches its pane."""
        return agent_id in self.holds

    def resume_decision(
        self, released_reason: str, budget_guard: BudgetGuard, auth: AuthStatus | None
    ) -> ResumeDecision:
        """What one release path may do, in one place (AD-13, D31).

        `auth` is the one read of the tick: `None` means it did not read, and `logged_in` false means
        the login is lost. A lost or unreadable login never resumes; a lost login asks the caller to
        relabel the pause to the login reason (the plan wait hands over). With the login back, only the
        login reason resumes, and only when no guard holds; every other reason is never resumed by this
        path, which only cleans up.
        """
        if auth is None:
            return ResumeDecision(False, False, False, None, None)
        if not auth.logged_in:
            return ResumeDecision(False, False, True, None, None)
        if not self.paused or self.pause_reason != released_reason:
            return ResumeDecision(False, True, False, None, LOGIN_STAYS_PAUSED)
        if released_reason != LOGIN_PAUSE_REASON:
            return ResumeDecision(True, False, False, None, None)
        if budget_guard is BudgetGuard.NORMAL:
            return ResumeDecision(True, True, False, None, LOGIN_RESUMED)
        plan = budget_guard is BudgetGuard.RATE_LIMITED
        return ResumeDecision(
            False,
            True,
            False,
            PLAN_PAUSE_REASON if plan else BUDGET_PAUSE_REASON,
            LOGIN_STAYS_PAUSED_PLAN if plan else LOGIN_STAYS_PAUSED_BUDGET,
        )


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
