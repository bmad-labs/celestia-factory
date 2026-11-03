import pytest

from celestia.shared.domain.rules.shutdown_notice import CAUSES, notice_for, shutdown_notice

CAUSE_NAMES = tuple(CAUSES)
SAVE = "Write your Diary, Agent Memory and a Wiki Proposal, then run `celestia final-save`."


@pytest.mark.parametrize("cause", CAUSE_NAMES)
def test_should_name_the_three_writes_after_the_reason_when_a_notice_is_built(cause):
    # Arrange
    limit = 200

    # Act
    result = shutdown_notice(cause)

    # Assert
    assert result.startswith(CAUSES[cause])
    assert result.endswith(SAVE)
    assert len(result) <= limit


def test_should_use_the_stop_line_when_the_factory_stops():
    # Arrange
    cause = "stop"

    # Act
    result = shutdown_notice(cause)

    # Assert
    assert result == (
        "The Factory is stopping. Write your Diary, Agent Memory and a Wiki Proposal, then run "
        "`celestia final-save`."
    )


def test_should_keep_the_runtime_line_when_the_runtime_update_restarts_a_session():
    # Arrange
    cause = "runtime-update"

    # Act
    result = shutdown_notice(cause)

    # Assert
    assert result.startswith("The Factory moves this session to the runtime merged on main.")


def test_should_give_each_reason_its_own_line_when_every_notice_is_read():
    # Arrange
    causes = CAUSE_NAMES

    # Act
    notices = {shutdown_notice(cause) for cause in causes}

    # Assert
    assert len(notices) == len(causes)


def test_should_leave_pause_out_when_the_shutdown_causes_are_listed():
    # Arrange
    causes = set(CAUSE_NAMES)

    # Act
    result = causes & {"pause", "crash", "window-closed", "lab-destroyed"}

    # Assert
    assert result == set()


@pytest.mark.parametrize("cause", CAUSE_NAMES)
def test_should_answer_the_line_of_a_cause_when_a_sender_asks_for_it(cause):
    # Arrange
    expected = CAUSES[cause]

    # Act
    result = notice_for(cause)

    # Assert
    assert result == expected


@pytest.mark.parametrize("reason", ["lab-destroyed", "crash", "window-closed"])
def test_should_answer_no_line_when_the_end_leaves_time_for_no_notice(reason):
    # Arrange
    given = reason

    # Act
    result = notice_for(given)

    # Assert
    assert result is None
