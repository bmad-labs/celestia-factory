from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.control import ControlState


def test_should_read_a_running_factory_with_no_hold_when_there_is_no_document():
    # Arrange
    document = None

    # Act
    result = ControlState.from_document(document)

    # Assert
    assert (result.paused, result.holds, result.is_held("review-lead")) == (False, frozenset(), False)


@pytest.mark.parametrize(
    ("document", "paused", "held"),
    [
        ({"paused": False, "holds": [], "updated_at": "2026-11-02T09:00:00Z"}, False, False),
        ({"paused": True, "holds": [], "updated_at": "2026-11-02T09:00:00Z"}, True, False),
        ({"paused": True, "holds": ["review-lead"], "updated_at": "2026-11-02T09:00:00Z"}, True, True),
        ({"paused": False, "holds": ["review-lead", 7]}, False, True),
    ],
    ids=["running", "paused", "held", "hold-entries"],
)
def test_should_read_the_switches_when_the_document_is_loaded(document, paused, held):
    # Arrange
    target = ControlState

    # Act
    result = target.from_document(document)

    # Assert
    assert (result.paused, result.is_held("review-lead")) == (paused, held)


@pytest.mark.parametrize(
    "document",
    [[], "paused", 5, {"paused": "true", "holds": ["review-lead"]}, {"holds": []}],
    ids=["list", "text", "number", "text-paused", "no-paused"],
)
def test_should_refuse_the_document_when_it_is_not_a_control_document(document):
    # Arrange
    target = ControlState

    # Act
    act = lambda: target.from_document(document)

    # Assert
    with pytest.raises(ValueError) as refused:
        act()
    assert "control.json" in str(refused.value)


def test_should_write_the_pause_time_and_reason_when_the_factory_is_paused():
    # Arrange
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    target = ControlState(paused=True, holds=frozenset({"review-lead"}))

    # Act
    document = target.to_document(now)

    # Assert
    assert document == {
        "paused": True,
        "holds": ["review-lead"],
        "updated_at": "2026-11-02T09:00:00Z",
        "paused_at": "2026-11-02T09:00:00Z",
        "pause_reason": "User asked",
    }


def test_should_write_no_pause_time_when_the_factory_runs():
    # Arrange
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    target = ControlState(paused=False, holds=frozenset())

    # Act
    document = target.to_document(now)

    # Assert
    assert document == {"paused": False, "holds": [], "updated_at": "2026-11-02T09:00:00Z"}


def test_should_read_the_pause_time_and_reason_back_when_the_document_is_loaded():
    # Arrange
    document = {
        "paused": True,
        "holds": [],
        "updated_at": "2026-11-02T09:00:00Z",
        "paused_at": "2026-11-02T08:59:00Z",
        "pause_reason": "User asked",
    }

    # Act
    result = ControlState.from_document(document)

    # Assert
    assert (result.paused, result.paused_at, result.pause_reason) == (
        True,
        datetime(2026, 11, 2, 8, 59, tzinfo=UTC),
        "User asked",
    )
