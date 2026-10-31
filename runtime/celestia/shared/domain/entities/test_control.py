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
        ({"paused": "true", "holds": ["review-lead", 7]}, False, True),
        ([], False, False),
        ("paused", False, False),
        (5, False, False),
    ],
    ids=["running", "paused", "held", "wrong-types", "list", "text", "number"],
)
def test_should_read_the_switches_when_the_document_is_loaded(document, paused, held):
    # Arrange
    target = ControlState

    # Act
    result = target.from_document(document)

    # Assert
    assert (result.paused, result.is_held("review-lead")) == (paused, held)
