from celestia.shared.files.repositories.file_write_journal import FileWriteJournal


def test_should_keep_noted_paths_when_the_runner_restarts(tmp_path):
    # Arrange
    journal_path = tmp_path / "registry/write-journal.txt"
    FileWriteJournal(journal_path).note("control.json")
    FileWriteJournal(journal_path).note("runs/1-5/state.jsonl")
    target = FileWriteJournal(journal_path)

    # Act
    result = target.paths()

    # Assert
    assert result == {"control.json", "runs/1-5/state.jsonl"}


def test_should_write_a_path_once_when_it_is_noted_twice(tmp_path):
    # Arrange
    journal_path = tmp_path / "write-journal.txt"
    target = FileWriteJournal(journal_path)
    target.note("control.json")

    # Act
    target.note("control.json")

    # Assert
    assert journal_path.read_text(encoding="utf-8") == "control.json\n"


def test_should_forget_every_path_when_cleared(tmp_path):
    # Arrange
    journal_path = tmp_path / "write-journal.txt"
    target = FileWriteJournal(journal_path)
    target.note("control.json")

    # Act
    target.clear()

    # Assert
    assert target.paths() == frozenset()
    assert FileWriteJournal(journal_path).paths() == frozenset()
