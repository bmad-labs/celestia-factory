import logging

from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.commands.handlers.dispatch_story_handler import DispatchStoryHandler
from celestia.modules.delivery.models.dispatch_held import DispatchHeld
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

COMMAND = DispatchStoryCommand("4-3", "lab-1")
HELD = (
    "Lab lab-1 holds a live Dev Agent session sid-2 on Story 4-2; wait for it to end before dispatching 4-3"
)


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
    target = DispatchStoryHandler(StubDispatch(presenter))

    # Act
    answer = target.execute(COMMAND)

    # Assert
    assert answer is presenter


def test_should_log_and_answer_none_when_the_dispatch_is_refused(caplog):
    # Arrange
    target = DispatchStoryHandler(
        StubDispatch(error=FactoryError(ErrorCode.CONFIG_INVALID, "settings/dev.json is missing"))
    )

    # Act
    with caplog.at_level(logging.WARNING):
        answer = target.execute(COMMAND)

    # Assert
    assert answer is None
    assert "settings/dev.json is missing" in caplog.text


def test_should_log_and_answer_none_when_a_folder_cannot_move(caplog):
    # Arrange
    target = DispatchStoryHandler(StubDispatch(error=OSError("the disk is full")))

    # Act
    with caplog.at_level(logging.WARNING):
        answer = target.execute(COMMAND)

    # Assert
    assert (answer, "the disk is full" in caplog.text) == (None, True)


def test_should_return_the_refusal_naming_the_holder_when_the_dispatch_answers_cf602():
    # Arrange
    target = DispatchStoryHandler(StubDispatch(error=DispatchHeld(ErrorCode.SESSION_RUNNING, HELD)))

    # Act
    answer = target.execute(COMMAND)

    # Assert
    assert (answer.dispatched, answer.refused) == (False, HELD)


def test_should_answer_the_done_spec_with_no_refusal_when_the_use_case_answers_not_dispatched():
    # Arrange: a `done` spec is not a refusal, so the claim must not park on it.
    presenter = DispatchPresenter("4-3", False)
    target = DispatchStoryHandler(StubDispatch(presenter))

    # Act
    answer = target.execute(COMMAND)

    # Assert
    assert (answer.dispatched, answer.refused) == (False, None)
