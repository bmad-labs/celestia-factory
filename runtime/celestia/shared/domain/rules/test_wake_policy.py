import pytest

from celestia.shared.domain.rules.wake_policy import may_wake


@pytest.mark.parametrize(
    ("paused", "kinds", "expected"),
    [
        (False, [], True),
        (False, ["work"], True),
        (False, ["notice"], True),
        (True, [], False),
        (True, ["work", "help"], False),
        (True, ["work", "notice"], True),
    ],
    ids=[
        "running-nothing",
        "running-work",
        "running-notice",
        "paused-nothing",
        "paused-work",
        "paused-with-notice",
    ],
)
def test_should_wake_only_for_a_notice_while_paused_when_the_gate_is_asked(paused, kinds, expected):
    # Arrange
    target = may_wake

    # Act
    result = target(paused, kinds)

    # Assert
    assert result is expected
