import logging

from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.commands.handlers.dispatch_story_handler import DispatchStoryHandler
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.shared.common.utils.dispatch_refusals import DispatchRefusals
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

COMMAND = DispatchStoryCommand("4-3", "lab-1")


class StubDispatch:
    """The use case as the handler sees it: one answer, or one error the test chooses."""

    def __init__(self, presenter=None, error: Exception | None = None) -> None:
        self.presenter = presenter or DispatchPresenter(
            "4-3", True, "/home/work/lab-1/story-4-3", "story/4-3-x"
        )
        self.error = error

    def execute(self, command):
        if self.error is not None:
            raise self.error
        return self.presenter


def test_should_answer_the_dispatch_when_the_use_case_dispatched():
    # Arrange
    presenter = DispatchPresenter("4-3", True, "/home/work/lab-1/story-4-3", "story/4-3-x")
    target = DispatchStoryHandler(StubDispatch(presenter), DispatchRefusals())

    # Act
    answer = target.execute(COMMAND)

    # Assert
    assert answer is presenter


def test_should_log_and_answer_none_when_the_dispatch_is_refused(caplog):
    # Arrange
    target = DispatchStoryHandler(
        StubDispatch(error=FactoryError(ErrorCode.CONFIG_INVALID, "settings/dev.json is missing")),
        DispatchRefusals(),
    )

    # Act
    with caplog.at_level(logging.WARNING):
        answer = target.execute(COMMAND)

    # Assert
    assert answer is None
    assert "settings/dev.json is missing" in caplog.text


def test_should_log_and_answer_none_when_a_folder_cannot_move(caplog):
    # Arrange
    target = DispatchStoryHandler(StubDispatch(error=OSError("the disk is full")), DispatchRefusals())

    # Act
    with caplog.at_level(logging.WARNING):
        answer = target.execute(COMMAND)

    # Assert
    assert (answer, "the disk is full" in caplog.text) == (None, True)


def test_should_count_the_refusal_when_a_dispatch_is_refused(caplog):
    # Arrange
    refusals = DispatchRefusals()
    target = DispatchStoryHandler(
        StubDispatch(error=FactoryError(ErrorCode.CONFIG_INVALID, "settings/dev.json is missing")), refusals
    )

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(COMMAND)

    # Assert
    assert refusals.count("4-3") == 1


def test_should_clear_the_count_when_the_next_dispatch_succeeds():
    # Arrange
    refusals = DispatchRefusals()
    refusals.refused("4-3")
    refusals.refused("4-3")
    target = DispatchStoryHandler(StubDispatch(), refusals)

    # Act
    target.execute(COMMAND)

    # Assert
    assert refusals.count("4-3") == 0


def test_should_count_the_refusal_when_the_dispatch_reports_not_dispatched():
    # Arrange
    refusals = DispatchRefusals()
    target = DispatchStoryHandler(StubDispatch(DispatchPresenter("4-3", False)), refusals)

    # Act
    target.execute(COMMAND)

    # Assert
    assert refusals.count("4-3") == 1
