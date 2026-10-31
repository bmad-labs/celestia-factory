from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.constants.timings import LAUNCH_CRASH_WINDOW
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.session_health import is_early_crash, verdict_for
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.session_verdict import SessionVerdict
from celestia.shared.domain.types.tmux_window_state import TmuxWindowState

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
PID = 48211
WINDOW = "@3"
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
# A session that has run for five minutes: past the crash window.
STARTED = NOW - timedelta(minutes=5)
EARLY_START = NOW - timedelta(seconds=5)

LIVE_IDLE = AgentStatus(SESSION, "Nahida", PID, "idle")
LIVE_BUSY = AgentStatus(SESSION, "Nahida", PID, "busy")
LIVE_WAITING = AgentStatus(SESSION, "Nahida", PID, "waiting")
LIVE_UNKNOWN = AgentStatus(SESSION, "Nahida", PID, None)
DEAD_ENTRY = AgentStatus(SESSION, "Nahida", None, None)
OTHER_WINDOW = TmuxWindowState("@9", 999, False)
WINDOW_ALIVE = TmuxWindowState(WINDOW, PID, False)
WINDOW_DEAD = TmuxWindowState(WINDOW, PID, True)


@pytest.mark.parametrize(
    ("agents", "windows", "changes", "crashes", "expected"),
    [
        pytest.param([LIVE_IDLE], [], {}, 0, SessionVerdict("live", SessionStatus.IDLE), id="live-idle"),
        pytest.param([LIVE_BUSY], [], {}, 0, SessionVerdict("live", SessionStatus.BUSY), id="live-busy"),
        pytest.param(
            [LIVE_WAITING],
            [],
            {},
            0,
            SessionVerdict("live", SessionStatus.BLOCKED),
            id="waiting-becomes-blocked",
        ),
        pytest.param(
            [LIVE_IDLE],
            [],
            {"status": SessionStatus.BLOCKED},
            0,
            SessionVerdict("live", SessionStatus.IDLE),
            id="blocked-clears-on-idle",
        ),
        pytest.param(
            [LIVE_UNKNOWN],
            [],
            {"status": SessionStatus.BUSY},
            0,
            SessionVerdict("live", SessionStatus.BUSY),
            id="unknown-status-keeps-the-last",
        ),
        pytest.param(
            [DEAD_ENTRY],
            [],
            {},
            0,
            SessionVerdict("window-closed", end_reason="window-closed"),
            id="closed-tab",
        ),
        pytest.param(
            [DEAD_ENTRY],
            [OTHER_WINDOW],
            {},
            0,
            SessionVerdict("window-closed", end_reason="window-closed"),
            id="missing-window",
        ),
        pytest.param(
            [DEAD_ENTRY], [WINDOW_DEAD], {}, 0, SessionVerdict("crash", end_reason="crash"), id="dead-pane"
        ),
        pytest.param(
            [LIVE_IDLE],
            [],
            {"window_id": "@9"},
            0,
            SessionVerdict("live", SessionStatus.IDLE),
            id="live-process-no-window",
        ),
        pytest.param(
            [DEAD_ENTRY], [WINDOW_ALIVE], {}, 0, SessionVerdict("keep"), id="window-alive-not-listed"
        ),
        pytest.param(
            [DEAD_ENTRY],
            [WINDOW_DEAD],
            {"started_at": EARLY_START},
            0,
            SessionVerdict("crash", end_reason="crash"),
            id="early-crash-retried",
        ),
        pytest.param(
            [DEAD_ENTRY],
            [WINDOW_DEAD],
            {"started_at": EARLY_START},
            1,
            SessionVerdict("keep", end_reason="crash"),
            id="early-crash-stops-after-one-retry",
        ),
        pytest.param(
            [DEAD_ENTRY],
            [],
            {"started_at": EARLY_START},
            1,
            SessionVerdict("keep", end_reason="window-closed"),
            id="early-close-stops-after-one-retry",
        ),
        pytest.param(
            [DEAD_ENTRY],
            [WINDOW_DEAD],
            {},
            0,
            SessionVerdict("crash", end_reason="crash"),
            id="late-crash-resumed",
        ),
        pytest.param(
            [DEAD_ENTRY],
            [WINDOW_DEAD],
            {},
            1,
            SessionVerdict("keep", end_reason="crash"),
            id="late-crash-stops-after-one-retry",
        ),
    ],
)
def test_should_decide_the_next_step_of_a_session_when_a_tick_asks(
    agents, windows, changes, crashes, expected
):
    # Arrange
    values = {"window_id": WINDOW, "started_at": STARTED} | changes
    entry = make_session("po", Role.PO, SESSION, PID, **values)
    target = verdict_for

    # Act
    result = target(entry, agents, windows, crashes)

    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (timedelta(0), True),
        (timedelta(seconds=9, milliseconds=999), True),
        (LAUNCH_CRASH_WINDOW, True),
        (LAUNCH_CRASH_WINDOW + timedelta(microseconds=1), False),
        (timedelta(minutes=5), False),
    ],
    ids=["at-start", "just-inside", "exactly-ten-seconds", "just-outside", "late"],
)
def test_should_hold_the_crash_window_at_exactly_ten_seconds_when_the_start_is_measured(age, expected):
    # Arrange
    started_at = NOW - age
    target = is_early_crash

    # Act
    result = target(started_at, NOW, LAUNCH_CRASH_WINDOW)

    # Assert
    assert result is expected
