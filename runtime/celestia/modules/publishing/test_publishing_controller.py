import logging

import pytest

from celestia.modules.publishing.publishing_controller import PublishingController


class FakeUseCase:
    def __init__(self, name, calls, error=None):
        self._name = name
        self._calls = calls
        self._error = error

    def execute(self):
        self._calls.append(self._name)
        if self._error is not None:
            raise self._error


def _controller(calls, publish_error=None, sync_error=None):
    return PublishingController(
        FakeUseCase("prepare", calls),
        FakeUseCase("publish-wiki", calls, publish_error),
        FakeUseCase("sync-board", calls, sync_error),
        FakeUseCase("commit", calls),
        FakeUseCase("renew", calls),
    )


def test_should_prepare_then_publish_the_wiki_then_sync_the_board_then_commit_state_when_loop_runs():
    # Arrange
    calls = []
    target = _controller(calls)

    # Act
    target.loop()

    # Assert
    assert calls == ["prepare", "publish-wiki", "sync-board", "commit"]


def test_should_renew_app_token_when_token_timer_runs():
    # Arrange
    calls = []
    target = _controller(calls)

    # Act
    target.token()

    # Assert
    assert calls == ["renew"]


@pytest.mark.parametrize("failing", ["publish_error", "sync_error"])
def test_should_commit_state_and_raise_the_failure_when_a_loop_step_fails(failing, caplog):
    # Arrange
    calls = []
    failure = RuntimeError("GitHub did not merge")
    target = _controller(calls, **{failing: failure})
    caplog.set_level(logging.ERROR)

    # Act
    act = target.loop

    # Assert
    with pytest.raises(RuntimeError) as raised:
        act()
    assert raised.value is failure
    assert calls == ["prepare", "publish-wiki", "sync-board", "commit"]
    assert "GitHub did not merge" in caplog.text


def test_should_log_both_and_raise_the_first_when_publish_and_board_sync_fail(caplog):
    # Arrange
    calls = []
    first, second = RuntimeError("the publish"), RuntimeError("the board")
    target = _controller(calls, publish_error=first, sync_error=second)
    caplog.set_level(logging.ERROR)

    # Act
    act = target.loop

    # Assert
    with pytest.raises(RuntimeError) as raised:
        act()
    assert raised.value is first
    assert calls[-1] == "commit"
    assert "the publish" in caplog.text and "the board" in caplog.text
