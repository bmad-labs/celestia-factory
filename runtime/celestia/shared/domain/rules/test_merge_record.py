from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.merge_record import already_merged_outcome, merge_key, merged_head

SHA = "a" * 40


def _record(kind="request.done", key=None, outcome="PR 7 squash-merged to staging"):
    fields = {"outside_key": key if key is not None else merge_key(7, SHA), "outcome": outcome}
    return Record.create("runner", kind, "runner:request-done:1", fields, datetime.now(UTC))


def test_should_answer_the_head_when_the_runner_merged_the_pr():
    # Arrange
    record = _record()

    # Act
    head = merged_head(record)

    # Assert
    assert head == SHA


@pytest.mark.parametrize(
    "record",
    [
        _record(kind="request.refused"),
        _record(key="grade:7:" + SHA),
        _record(key="merge:7"),
        _record(key="merge:seven:" + SHA),
        _record(key="merge:7:" + SHA + ":extra"),
        _record(outcome=already_merged_outcome(7)),
    ],
)
def test_should_answer_none_when_the_record_proves_no_merge(record):
    # Arrange
    target = merged_head

    # Act
    head = target(record)

    # Assert
    assert head is None
