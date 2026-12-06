from celestia.shared.common.utils.dispatch_refusals import DispatchRefusals


def test_should_count_a_refused_dispatch_for_its_story():
    # Arrange
    target = DispatchRefusals()

    # Act
    target.refused("9-20")
    target.refused("9-20")
    count = target.count("9-20")

    # Assert
    assert count == 2


def test_should_clear_the_refusal_count_when_a_dispatch_is_not_refused():
    # Arrange
    target = DispatchRefusals()
    target.refused("9-20")
    target.refused("9-20")

    # Act
    target.dispatched("9-20")

    # Assert
    assert target.count("9-20") == 0


def test_should_answer_zero_for_a_story_the_new_counter_never_saw():
    # Arrange
    target = DispatchRefusals()

    # Act
    count = target.count("9-20")

    # Assert
    assert count == 0
