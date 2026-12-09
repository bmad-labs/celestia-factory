from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.entities.fakes import SHA, make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.restart_limits import restart_reason, stuck_cause, stuck_due

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DEPLOYED = "f" * 40
PROFILE = Profile(
    model="claude-sonnet-5-5",
    effort="high",
    autocompact_window=500000,
    active_compact_at=0.7,
    active_compact_idle_min=40,
    active_compact_idle_min_tokens=100000,
    late_checkpoint_at=0.9,
    checkpoint_wait_min=10,
    max_compactions=3,
    max_rss_mb=6144,
    max_age_hours=168,
)


def _entry(**changes):
    """A PO session on the deployed SHA, freshly started, with the typical Profile."""
    values = {
        "runtime_sha": DEPLOYED,
        "started_at": NOW,
        "profile": PROFILE,
        "compactions": 0,
    } | changes
    return make_session("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", 4321, **values)


@pytest.mark.parametrize(
    ("changes", "rss_mb", "expected"),
    [
        ({}, 1024, None),
        ({"runtime_sha": SHA}, 1024, "runtime-update"),
        ({"runtime_sha": SHA, "compactions": 99}, 1024, "runtime-update"),
        ({"compactions": 3}, 1024, "signal-restart"),
        ({"compactions": 4}, 1024, "signal-restart"),
        ({"compactions": 2}, 1024, None),
        ({}, 6144, "signal-restart"),
        ({}, 6143, None),
        ({}, None, None),
        ({"started_at": NOW - timedelta(hours=168)}, 1024, "signal-restart"),
        ({"started_at": NOW - timedelta(hours=167)}, 1024, None),
        ({"profile": replace(PROFILE, max_age_hours=None)}, 1024, None),
        ({"profile": None, "compactions": 99}, 1024, None),
        ({"profile": None, "runtime_sha": SHA}, 1024, "runtime-update"),
    ],
    ids=[
        "fresh-session",
        "older-runtime",
        "the-deploy-outranks-the-limits",
        "at-the-compaction-limit",
        "past-the-compaction-limit",
        "under-the-compaction-limit",
        "at-the-rss-limit",
        "under-the-rss-limit",
        "no-rss-reading",
        "at-the-age-limit",
        "under-the-age-limit",
        "no-age-limit",
        "pre-1-17-entry",
        "pre-1-17-entry-on-an-older-runtime",
    ],
)
def test_should_answer_the_restart_reason_when_the_session_state_is_given(changes, rss_mb, expected):
    # Arrange
    entry = _entry(**changes)

    # Act
    result = restart_reason(entry, DEPLOYED, rss_mb, NOW)

    # Assert
    assert result == expected


def test_should_read_the_profile_the_session_launched_with_when_the_config_changed_meanwhile():
    # Arrange
    entry = _entry(compactions=3, profile=replace(PROFILE, max_compactions=9))

    # Act
    result = restart_reason(entry, DEPLOYED, 1024, NOW)

    # Assert
    assert result is None


def test_should_name_the_deaf_cause_when_the_idle_session_has_the_problem():
    # Arrange
    entry = _entry(status=SessionStatus.IDLE)

    # Act
    result = stuck_cause(entry, frozenset({"po"}))

    # Assert
    assert result == "deaf-session"


@pytest.mark.parametrize("status", [SessionStatus.BLOCKED, SessionStatus.WAITING])
def test_should_name_the_blocked_cause_when_the_session_waits_on_a_prompt(status):
    # Arrange
    entry = _entry(status=status)

    # Act
    result = stuck_cause(entry, frozenset())

    # Assert
    assert result == "blocked-session"


def test_should_answer_no_cause_when_the_session_is_idle_and_not_deaf():
    # Arrange
    entry = _entry(status=SessionStatus.IDLE)

    # Act
    result = stuck_cause(entry, frozenset({"delivery-manager"}))

    # Assert
    assert result is None


@pytest.mark.parametrize(
    ("onset", "expected"),
    [
        (NOW - timedelta(minutes=10), True),
        (NOW - timedelta(minutes=11), True),
        (NOW - timedelta(minutes=9, seconds=59), False),
        (NOW, False),
    ],
    ids=["at-the-minute", "past-the-minute", "under-the-minute", "now"],
)
def test_should_answer_due_at_the_minute_when_the_onset_is_old_enough(onset, expected):
    # Act
    result = stuck_due(onset, NOW, 10)

    # Assert
    assert result is expected
