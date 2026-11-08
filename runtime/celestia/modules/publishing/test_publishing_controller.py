from celestia.modules.publishing.publishing_controller import PublishingController


class FakeUseCase:
    def __init__(self, name, calls):
        self._name = name
        self._calls = calls

    def execute(self):
        self._calls.append(self._name)


def _controller(calls):
    return PublishingController(
        FakeUseCase("prepare", calls),
        FakeUseCase("publish-wiki", calls),
        FakeUseCase("sync-board", calls),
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
