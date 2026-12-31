import json

from celestia.shared.domain.types.wiki_publish import WikiPublishPending, WikiPublishState
from celestia.shared.files.repositories.json_wiki_publish_repository import (
    JsonWikiPublishRepository,
)


def _target(tmp_path):
    return JsonWikiPublishRepository(tmp_path / "registry" / "wiki-publish.json")


def test_should_answer_an_empty_state_when_the_file_was_never_written(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    result = target.read()

    # Assert
    assert result == WikiPublishState()


def test_should_answer_the_saved_digest_when_a_publish_finished(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.save(WikiPublishState(digest="abc"))

    # Act
    result = target.read()

    # Assert
    assert result == WikiPublishState(digest="abc")


def test_should_answer_the_pending_cut_when_a_publish_did_not_finish(tmp_path):
    # Arrange
    target = _target(tmp_path)
    pending = WikiPublishPending("2026-11-08", "abc", "wiki:2026-11-08:sha")
    target.save(WikiPublishState(digest="old", pending=pending))

    # Act
    result = target.read()

    # Assert
    assert result == WikiPublishState(digest="old", pending=pending)


def test_should_answer_an_empty_state_when_the_file_does_not_read(tmp_path):
    # Arrange
    path = tmp_path / "registry" / "wiki-publish.json"
    path.parent.mkdir()
    path.write_text("not json")
    target = JsonWikiPublishRepository(path)

    # Act
    result = target.read()

    # Assert
    assert result == WikiPublishState()


def test_should_answer_no_pending_when_the_pending_entry_is_half_written(tmp_path):
    # Arrange
    path = tmp_path / "registry" / "wiki-publish.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"digest": "abc", "pending": {"day": "2026-11-08"}}))
    target = JsonWikiPublishRepository(path)

    # Act
    result = target.read()

    # Assert
    assert result == WikiPublishState(digest="abc")


def test_should_write_the_digest_and_the_pending_key_when_the_state_is_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    target.save(
        WikiPublishState(digest="new", pending=WikiPublishPending("2026-11-08", "new", "wiki:2026-11-08:sha"))
    )

    # Assert
    assert json.loads((tmp_path / "registry" / "wiki-publish.json").read_text()) == {
        "digest": "new",
        "pending": {"day": "2026-11-08", "digest": "new", "key": "wiki:2026-11-08:sha"},
    }


def test_should_answer_the_day_of_the_last_merge_when_it_is_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.save(WikiPublishState(digest="abc", day="2026-11-08"))

    # Act
    result = target.read()

    # Assert
    assert result == WikiPublishState(digest="abc", day="2026-11-08")


def test_should_answer_no_day_when_the_file_of_an_older_release_has_none(tmp_path):
    # Arrange
    path = tmp_path / "registry" / "wiki-publish.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"digest": "abc"}))
    target = JsonWikiPublishRepository(path)

    # Act
    result = target.read()

    # Assert
    assert result.day is None
