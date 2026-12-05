from datetime import UTC, datetime, timedelta, timezone

import pytest

from celestia.shared.domain.rules.pane_end_line import pane_end_line
from celestia.shared.domain.types.session_verdict import END_REASONS

ENDED = datetime(2026, 11, 2, 9, 12, 30, 123456, tzinfo=UTC)


@pytest.mark.parametrize("reason", sorted(END_REASONS))
def test_should_print_the_reason_and_the_record_time_when_a_pane_keeps_its_end(reason):
    # Arrange
    expected = f"session ended {reason} at 2026-11-02T09:12:30Z"

    # Act
    line = pane_end_line(reason, ENDED)

    # Assert
    assert line == expected


def test_should_print_the_time_in_utc_when_the_record_time_carries_another_offset():
    # Arrange
    ended = ENDED.astimezone(timezone(timedelta(hours=2)))

    # Act
    line = pane_end_line("stop", ended)

    # Assert
    assert line == "session ended stop at 2026-11-02T09:12:30Z"
