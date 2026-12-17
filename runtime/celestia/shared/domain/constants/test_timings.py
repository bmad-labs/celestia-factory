from datetime import timedelta

import pytest

from celestia.shared.domain.constants import timings


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("HELP_STEP_TIME_LIMIT", timedelta(minutes=5)),
        ("ESCALATION_DEFAULT_DEADLINE", timedelta(hours=24)),
        ("DISAGREEMENT_EXCHANGE_CAP", 10),
        ("REVIEW_CYCLE_CAP", 5),
        ("LAB_LOOP_CAP", 3),
        ("LAB_REPLAN_CAP", 1),
        ("HEALTH_DIGEST_INTERVAL", timedelta(minutes=15)),
        ("PARKED_STORIES_PER_LAB", 2),
        ("LAB_PORT_BASE", 4000),
        ("LAB_PORT_STEP", 100),
        ("SLEEP_GAP", timedelta(seconds=60)),
        ("SHUTDOWN_GRACE", timedelta(seconds=10)),
        ("SEND_KEYS_QUIET_TIME", timedelta(minutes=5)),
        ("STATUS_LINE_REFRESH_INTERVAL", timedelta(seconds=30)),
        ("APP_TOKEN_RENEWAL_INTERVAL", timedelta(minutes=55)),
        ("GIT_COMMAND_TIMEOUT", timedelta(seconds=120)),
        ("GITHUB_CALL_TIMEOUT", timedelta(seconds=30)),
        ("TRANSCRIPT_KEEP", timedelta(days=30)),
        ("RUNNER_TICK_INTERVAL", timedelta(seconds=5)),
        ("RUNNER_LOOP_INTERVAL", timedelta(seconds=60)),
        ("FINAL_SAVE_TIMEOUT", timedelta(seconds=180)),
        ("INBOX_REWAKE_AGE", timedelta(seconds=5)),
        ("GITHUB_WATCH_INTERVAL", timedelta(seconds=60)),
        ("RECORD_LOCK_WAIT", timedelta(seconds=1)),
        ("RUNNER_CONNECT_TIMEOUT", timedelta(seconds=1)),
        ("RUNNER_ANSWER_TIMEOUT", timedelta(seconds=30)),
        ("HOOK_ANSWER_TIMEOUT", timedelta(seconds=2)),
        ("RUNNER_START_WAIT", timedelta(seconds=10)),
        ("TIMER_FAILURES_BEFORE_HEALTH_PROBLEM", 3),
        ("CLAUDE_VERSION_TIMEOUT", timedelta(seconds=10)),
        ("RUNNER_START_ANSWER_TIMEOUT", timedelta(minutes=14, seconds=52)),
        ("CLAUDE_AGENTS_TIMEOUT", timedelta(seconds=2)),
        ("LAUNCH_CRASH_WINDOW", timedelta(seconds=10)),
        ("AGENTS_FAILURES_BEFORE_PROBLEM", 2),
        ("CLIPBOARD_READ_TIMEOUT", timedelta(seconds=2)),
        ("LOGIN_CLIPBOARD_POLL", timedelta(seconds=1)),
        ("LOGIN_STATUS_POLL", timedelta(seconds=5)),
        ("LOGIN_ENV_TIMEOUT", timedelta(seconds=10)),
        ("TMUX_COMMAND_TIMEOUT", timedelta(seconds=10)),
        ("ITERM_VIEW_SESSION_WAIT", timedelta(seconds=10)),
        ("ITERM_VIEW_POLL_INTERVAL", timedelta(seconds=0.25)),
        ("OSASCRIPT_TIMEOUT", timedelta(seconds=60)),
    ],
)
def test_should_hold_configuration_value_when_constant_is_read(name, expected):
    # Arrange
    target = timings

    # Act
    result = getattr(target, name)

    # Assert
    assert result == expected
