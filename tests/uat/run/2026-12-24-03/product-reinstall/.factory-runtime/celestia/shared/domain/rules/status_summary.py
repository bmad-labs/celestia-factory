"""The plain-words `control.status` summary (FR-2, `03-ingress-api/user-control.md`).

Three lines at most, one fact per line: the Factory state and its Agents, today's budget with any guard
that is on and the open health problems, then what needs the User. Working and idle Agents are counts
because a per-Agent line grows with the chosen Term Set; a blocked Agent is named because the User must
act, and more than two blocked Agents are named two and counted so the line stays short.
"""

from collections.abc import Sequence

from celestia.shared.domain.entities.control import DEFAULT_PAUSE_REASON
from celestia.shared.domain.enums.agent_state import AgentState
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.session_status import SessionStatus

BLOCKED_STATES = frozenset({SessionStatus.BLOCKED, SessionStatus.WAITING})
WORKING_STATES = frozenset({SessionStatus.STARTING, SessionStatus.BUSY})
# The order the counts are read in: what works, what waits, what the User set, what is down.
STATE_ORDER = (AgentState.WORKING, AgentState.IDLE, AgentState.BLOCKED, AgentState.HELD, AgentState.DOWN)
GUARD_WORDS = {
    BudgetGuard.CLAIMS_STOPPED: "claims stopped",
    BudgetGuard.STEPS_STOPPED: "steps stopped",
    BudgetGuard.RATE_LIMITED: "rate limited",
}
NO_QUESTION = "No question for you."
HEADLINES = {
    "stopping": "Stopping. Each Agent saves its work first.",
    "stopped": "Stopped. No Agent runs.",
}


def agent_state(status: SessionStatus, held: bool) -> AgentState:
    """One Agent's plain state: a blocked Agent outranks a hold, and a hold outranks its work."""
    if status in BLOCKED_STATES:
        return AgentState.BLOCKED
    if held:
        return AgentState.HELD
    if status in WORKING_STATES:
        return AgentState.WORKING
    if status is SessionStatus.DOWN:
        return AgentState.DOWN
    return AgentState.IDLE


def summarize(
    state: str,
    agents: Sequence[AgentState],
    blocked_names: Sequence[str],
    budget_share: float,
    guard: BudgetGuard,
    health_problems: int,
    open_escalations: int = 0,
    pause_reason: str | None = None,
) -> str:
    """The whole answer, as three lines joined by a newline. `state` is `running`, `paused`, `stopping` or `stopped`."""
    return "\n".join(
        (
            _state_line(state, agents, pause_reason),
            _budget_line(budget_share, guard, health_problems),
            _attention_line(blocked_names, open_escalations),
        )
    )


def _state_line(state: str, agents: Sequence[AgentState], pause_reason: str | None) -> str:
    if state in HEADLINES:
        return HEADLINES[state]
    headline = "Paused." if state == "paused" else "Running."
    line = f"{headline} No Agent runs yet." if not agents else f"{headline} {_counts(agents)}."
    if _reason_is_new(state, pause_reason):
        return f"{line} {pause_reason}"
    return line


def _reason_is_new(state: str, pause_reason: str | None) -> bool:
    """A pause the User did not take says why; the default reason adds nothing to "Paused"."""
    return state == "paused" and pause_reason is not None and pause_reason != DEFAULT_PAUSE_REASON


def _counts(agents: Sequence[AgentState]) -> str:
    counts = dict.fromkeys(STATE_ORDER, 0)
    for state in agents:
        counts[state] += 1
    return ", ".join(f"{counts[state]} {state!s}" for state in STATE_ORDER if counts[state])


def _budget_line(budget_share: float, guard: BudgetGuard, health_problems: int) -> str:
    parts = [f"Budget used today: {round(budget_share * 100)} %."]
    words = GUARD_WORDS.get(guard)
    if words is not None:
        parts.append(f"Guard on: {words}.")
    parts.append("No health problem." if not health_problems else f"{_problems(health_problems)}.")
    return " ".join(parts)


def _problems(count: int) -> str:
    return "1 health problem" if count == 1 else f"{count} health problems"


def _attention_line(blocked_names: Sequence[str], open_escalations: int) -> str:
    parts = [_blocked_sentence(blocked_names)] if blocked_names else []
    parts.append(_question_sentence(open_escalations) if open_escalations else NO_QUESTION)
    return " ".join(parts)


def _question_sentence(count: int) -> str:
    return "1 question for you." if count == 1 else f"{count} questions for you."


def _blocked_sentence(names: Sequence[str]) -> str:
    if len(names) == 1:
        return f"{names[0]} is blocked. Look in its tab."
    if len(names) == 2:
        return f"{names[0]} and {names[1]} are blocked. Look in their tabs."
    return f"{names[0]}, {names[1]} and {len(names) - 2} more are blocked. Look in their tabs."
