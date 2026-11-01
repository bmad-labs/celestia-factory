from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.enums.compaction_phase import CompactionPhase

MOMENT = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
NOW = "2026-11-02T09:00:00Z"
CHECKPOINT = "0199a6f0-0800-7000-8000-000000000800"


def _state(**changes) -> CompactionState:
    fields = {
        "session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e",
        "phase": CompactionPhase.CHECKPOINT_REQUESTED,
        "checkpoint_due": False,
        "written_at": MOMENT,
        "context_pct": 91.4,
        "last_checkpoint_id": CHECKPOINT,
        "quiet_baseline_cost_usd": 4.21,
    }
    return CompactionState(**{**fields, **changes})


def test_should_write_the_five_required_fields_and_the_two_optional_ones_when_a_state_is_saved():
    # Arrange
    state = _state()

    # Act
    document = state.to_document()

    # Assert
    assert document == {
        "session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e",
        "context_pct": 91.4,
        "phase": "checkpoint-requested",
        "checkpoint_due": False,
        "written_at": NOW,
        "last_checkpoint_id": CHECKPOINT,
        "quiet_baseline_cost_usd": 4.21,
    }


def test_should_keep_the_absent_optional_fields_out_when_no_checkpoint_or_baseline_exists_yet():
    # Arrange
    state = _state(last_checkpoint_id=None, quiet_baseline_cost_usd=None)

    # Act
    document = state.to_document()

    # Assert
    assert "last_checkpoint_id" not in document
    assert "quiet_baseline_cost_usd" not in document


def test_should_read_back_the_same_state_when_a_written_document_is_parsed():
    # Arrange
    written = _state()

    # Act
    read = CompactionState.from_document(written.to_document())

    # Assert
    assert read == written


@pytest.mark.parametrize(
    "document",
    [
        {},
        {"session_id": "s", "context_pct": 1, "phase": "teleport", "checkpoint_due": True, "written_at": NOW},
        {"session_id": "s", "context_pct": 1, "phase": "normal", "checkpoint_due": "yes", "written_at": NOW},
        {
            "session_id": "s",
            "context_pct": 1,
            "phase": "normal",
            "checkpoint_due": True,
            "written_at": "today",
        },
        {"session_id": "", "context_pct": 1, "phase": "normal", "checkpoint_due": True, "written_at": NOW},
        "not a state",
    ],
    ids=["empty", "unknown-phase", "text-due", "bad-time", "no-session", "not-an-object"],
)
def test_should_answer_no_state_when_the_document_is_not_one(document):
    # Arrange
    target = CompactionState.from_document

    # Act
    result = target(document)

    # Assert
    assert result is None
