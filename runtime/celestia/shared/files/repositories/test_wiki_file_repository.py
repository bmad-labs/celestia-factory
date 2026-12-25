from datetime import UTC, datetime

import pytest

from celestia.shared.files.repositories.wiki_file_repository import WikiFileRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
FOLDER = "labs/lab-1/wiki"


class FakeJournal:
    def __init__(self):
        self.paths = []

    def note(self, path):
        self.paths.append(path)


def _target(factory_root, journal=None):
    return WikiFileRepository(factory_root, journal or FakeJournal(), lambda: NOW)


def test_should_create_the_folders_and_write_the_page_when_the_wiki_is_new(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    path = target.replace_page(FOLDER, "testing/seed-user.md", "# Seed user\n")

    # Assert
    assert path == f"{FOLDER}/testing/seed-user.md"
    assert (tmp_path / FOLDER / "testing/seed-user.md").read_text() == "# Seed user\n"


def test_should_keep_the_old_version_in_archive_when_the_page_is_replaced(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.replace_page(FOLDER, "notes.md", "# Old\n")

    # Act
    target.replace_page(FOLDER, "notes.md", "# New\n")

    # Assert
    [archived] = list((tmp_path / FOLDER / "archive").glob("notes.*.md"))
    assert archived.read_text() == "# Old\n"
    assert (tmp_path / FOLDER / "notes.md").read_text() == "# New\n"
    assert not (tmp_path / FOLDER / "notes.md.tmp").exists()


def test_should_never_replace_an_archived_version_when_two_writes_share_a_moment(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.replace_page(FOLDER, "notes.md", "# One\n")

    # Act
    target.replace_page(FOLDER, "notes.md", "# Two\n")
    target.replace_page(FOLDER, "notes.md", "# Three\n")

    # Assert
    archived = sorted((tmp_path / FOLDER / "archive").glob("notes.*.md"))
    assert len(archived) == 2


def test_should_append_one_line_and_create_the_file_when_the_log_is_new(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    target.append_line(FOLDER, "log.md", "- one")
    target.append_line(FOLDER, "log.md", "- two")

    # Assert
    assert (tmp_path / FOLDER / "log.md").read_text() == "- one\n- two\n"


def test_should_list_the_pages_without_the_index_the_log_and_the_archive_when_the_folder_is_read(
    tmp_path,
):
    # Arrange
    target = _target(tmp_path)
    target.replace_page(FOLDER, "b.md", "b\n")
    target.replace_page(FOLDER, "testing/a.md", "a\n")
    target.replace_page(FOLDER, "b.md", "b again\n")
    target.write_file(f"{FOLDER}/index.md", "# Index\n")
    target.append_line(FOLDER, "log.md", "- one")

    # Act
    names = target.page_names(FOLDER)

    # Assert
    assert names == ("b.md", "testing/a.md")


def test_should_answer_no_page_when_the_wiki_folder_does_not_exist(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    names = target.page_names(FOLDER)

    # Assert
    assert names == ()


def test_should_journal_every_path_when_the_page_the_log_and_the_index_are_written(tmp_path):
    # Arrange
    journal = FakeJournal()
    target = _target(tmp_path, journal)

    # Act
    target.replace_page(FOLDER, "notes.md", "# Notes\n")
    target.append_line(FOLDER, "log.md", "- one")
    target.write_file(f"{FOLDER}/index.md", "# Index\n")

    # Assert
    assert journal.paths == [f"{FOLDER}/notes.md", f"{FOLDER}/log.md", f"{FOLDER}/index.md"]


def test_should_journal_the_archived_version_when_a_page_is_replaced(tmp_path):
    # Arrange
    journal = FakeJournal()
    target = _target(tmp_path, journal)
    target.replace_page(FOLDER, "notes.md", "# Old\n")

    # Act
    target.replace_page(FOLDER, "notes.md", "# New\n")

    # Assert
    [archived] = (tmp_path / FOLDER / "archive").glob("notes.*.md")
    assert archived.relative_to(tmp_path).as_posix() in journal.paths


@pytest.mark.parametrize("page", ["../outside.md", "notes.txt"])
def test_should_refuse_a_path_that_leaves_the_factory_folder_when_a_page_is_written(tmp_path, page):
    # Arrange
    target = _target(tmp_path)

    # Act
    act = lambda: target.replace_page(FOLDER, page, "# X\n")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert not (tmp_path / "outside.md").exists()


def test_should_answer_the_text_of_a_page_when_the_page_is_read(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.replace_page(FOLDER, "testing/seed-user.md", "# Seed user\n")

    # Act
    text = target.page_text(FOLDER, "testing/seed-user.md")

    # Assert
    assert text == "# Seed user\n"


@pytest.mark.parametrize(("folder", "name"), [(FOLDER, "notes.md"), ("labs/lab-1/wiki", "index.md")])
def test_should_answer_no_page_when_the_page_is_not_there(tmp_path, folder, name):
    # Arrange
    target = _target(tmp_path)
    target.replace_page(FOLDER, "testing/seed-user.md", "# Seed user\n")

    # Act
    text = target.page_text(folder, name)

    # Assert
    assert text is None


def test_should_list_the_factory_wiki_then_each_lab_wiki_when_the_folders_are_read(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.replace_page("labs/lab-2/wiki", "b.md", "# B\n")
    target.replace_page("wiki", "factory.md", "# Factory\n")
    target.replace_page("labs/lab-1/wiki", "a.md", "# A\n")
    (tmp_path / "labs/lab-3").mkdir()

    # Act
    folders = target.folders()

    # Assert
    assert folders == ("wiki", "labs/lab-1/wiki", "labs/lab-2/wiki")


def test_should_list_no_folder_when_no_wiki_exists(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    folders = target.folders()

    # Assert
    assert folders == ()
