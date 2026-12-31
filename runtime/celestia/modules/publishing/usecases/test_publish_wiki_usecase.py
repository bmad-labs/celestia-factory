from datetime import UTC, datetime

import pytest

from celestia.modules.publishing.commands.publish_wiki_command import PublishWikiCommand
from celestia.modules.publishing.usecases.publish_wiki_usecase import PublishWikiUseCase
from celestia.modules.publishing.usecases.wiki_pages import factory_wiki_pages
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.rules.wiki_publish import wiki_digest
from celestia.shared.domain.types.wiki_publish import WikiPublishPending, WikiPublishState
from celestia.shared.files.repositories.wiki_file_repository import WikiFileRepository

NOON = datetime(2026, 11, 8, 12, tzinfo=UTC)
TODAY = NOON.astimezone().date().isoformat()


class FakeJournal:
    def note(self, path):
        pass


class FakeStates:
    def __init__(self, state=None):
        self.state = state or WikiPublishState()
        self.saved = []

    def read(self):
        return self.state

    def save(self, state):
        self.saved.append(state)
        self.state = state


class CommandSink:
    def __init__(self):
        self.sent = []

    def __call__(self, command):
        self.sent.append(command)


def _wiki(tmp_path, pages):
    wiki = WikiFileRepository(tmp_path / ".factory", FakeJournal())
    for name, text in pages.items():
        wiki.write_file(f"wiki/{name}", text)
    return wiki


def _target(tmp_path, pages, state=None):
    wiki = _wiki(tmp_path, pages)
    states = FakeStates(state)
    bus = CommandBus()
    sink = CommandSink()
    bus.register(PublishWikiCommand, sink)
    return PublishWikiUseCase(wiki, states, bus, lambda: NOON), wiki, states, sink


def test_should_send_nothing_when_the_factory_wiki_digest_is_the_published_one(tmp_path):
    # Arrange
    target, wiki, states, sink = _target(tmp_path, {"index.md": "# Index\n"})
    states.save(WikiPublishState(digest=wiki_digest(factory_wiki_pages(wiki))))

    # Act
    result = target.execute()

    # Assert
    assert (sink.sent, result.action) == ([], "wiki-current")


def test_should_send_one_publish_when_the_factory_wiki_changed_since_the_last_publish(tmp_path):
    # Arrange
    target, _, _states, sink = _target(
        tmp_path, {"index.md": "# Index\n"}, WikiPublishState(digest="the last published digest")
    )

    # Act
    result = target.execute()

    # Assert
    assert [command.reason for command in sink.sent] == ["changed"]
    assert result.action == "wiki-published"


def test_should_send_the_publish_again_when_a_cut_publish_was_left_pending(tmp_path):
    # Arrange
    pending = WikiPublishPending("2026-11-08", "digest", "wiki:2026-11-08:c1")
    target, _, _, sink = _target(tmp_path, {"index.md": "# Index\n"}, WikiPublishState(pending=pending))

    # Act
    result = target.execute()

    # Assert
    assert [command.reason for command in sink.sent] == ["pending"]
    assert result.action == "wiki-published"


def test_should_send_nothing_when_a_second_trigger_finds_the_same_pages(tmp_path):
    # Arrange
    target, wiki, states, sink = _target(tmp_path, {"index.md": "# Index\n"})
    states.save(WikiPublishState(digest=wiki_digest(factory_wiki_pages(wiki))))

    # Act
    target.execute()
    result = target.execute()

    # Assert
    assert (sink.sent, result.action) == ([], "wiki-current")


def test_should_send_nothing_when_the_wiki_changed_after_a_publish_merged_today(tmp_path):
    # Arrange
    state = WikiPublishState(digest="the last published digest", day=TODAY)
    target, _, _, sink = _target(tmp_path, {"index.md": "# Index\n"}, state)

    # Act
    result = target.execute()

    # Assert
    assert (sink.sent, result.action) == ([], "wiki-current")


@pytest.mark.parametrize("day", ["2026-11-07", None])
def test_should_send_one_publish_when_the_last_publish_did_not_merge_today(tmp_path, day):
    # Arrange
    state = WikiPublishState(digest="the last published digest", day=day)
    target, _, _, sink = _target(tmp_path, {"index.md": "# Index\n"}, state)

    # Act
    result = target.execute()

    # Assert
    assert [command.reason for command in sink.sent] == ["changed"]
    assert result.action == "wiki-published"


def test_should_finish_the_cut_publish_when_another_merged_today(tmp_path):
    # Arrange
    pending = WikiPublishPending("2026-11-07", "digest", "wiki:2026-11-07:c1")
    state = WikiPublishState(pending=pending, day=TODAY)
    target, _, _, sink = _target(tmp_path, {"index.md": "# Index\n"}, state)

    # Act
    target.execute()

    # Assert
    assert [command.reason for command in sink.sent] == ["pending"]
