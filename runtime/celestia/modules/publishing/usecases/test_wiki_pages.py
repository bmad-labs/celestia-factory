from celestia.modules.publishing.usecases.wiki_pages import factory_wiki_pages
from celestia.shared.files.repositories.wiki_file_repository import WikiFileRepository


class FakeJournal:
    def note(self, path):
        pass


def _wiki(tmp_path):
    return WikiFileRepository(tmp_path / ".factory", FakeJournal())


def test_should_read_the_index_the_log_and_every_topic_page_when_the_factory_wiki_is_read(tmp_path):
    # Arrange
    wiki = _wiki(tmp_path)
    wiki.write_file("wiki/index.md", "# Index\n")
    wiki.write_file("wiki/log.md", "- one line\n")
    wiki.write_file("wiki/testing/seed-user.md", "# Seed user\n")

    # Act
    result = factory_wiki_pages(wiki)

    # Assert
    assert result == {
        "index.md": "# Index\n",
        "log.md": "- one line\n",
        "testing/seed-user.md": "# Seed user\n",
    }


def test_should_read_no_lab_wiki_page_when_a_lab_wiki_has_pages(tmp_path):
    # Arrange
    wiki = _wiki(tmp_path)
    wiki.write_file("wiki/index.md", "# Index\n")
    wiki.write_file("labs/lab-1/wiki/notes.md", "# Lab notes\n")

    # Act
    result = factory_wiki_pages(wiki)

    # Assert
    assert result == {"index.md": "# Index\n"}


def test_should_read_no_archived_page_when_the_factory_wiki_kept_old_versions(tmp_path):
    # Arrange
    wiki = _wiki(tmp_path)
    wiki.write_file("wiki/index.md", "# Index\n")
    wiki.write_file("wiki/archive/testing/seed-user.20261108T090000Z.md", "# Old version\n")

    # Act
    result = factory_wiki_pages(wiki)

    # Assert
    assert result == {"index.md": "# Index\n"}


def test_should_answer_no_page_when_the_factory_wiki_was_never_written(tmp_path):
    # Arrange
    wiki = _wiki(tmp_path)

    # Act
    result = factory_wiki_pages(wiki)

    # Assert
    assert result == {}
