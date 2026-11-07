import json

from celestia.shared.files.repositories.json_wiki_lint_day_repository import (
    JsonWikiLintDayRepository,
)


def test_should_answer_the_day_when_the_file_holds_one(tmp_path):
    # Arrange
    path = tmp_path / "wiki-lint.json"
    path.write_text(json.dumps({"day": "2026-11-07"}) + "\n")
    target = JsonWikiLintDayRepository(path)

    # Act
    day = target.day()

    # Assert
    assert day == "2026-11-07"


def test_should_answer_no_day_when_the_file_was_never_written(tmp_path):
    # Arrange
    target = JsonWikiLintDayRepository(tmp_path / "wiki-lint.json")

    # Act
    day = target.day()

    # Assert
    assert day is None


def test_should_answer_no_day_when_the_file_does_not_read(tmp_path):
    # Arrange
    path = tmp_path / "wiki-lint.json"
    path.write_text("not json\n")
    target = JsonWikiLintDayRepository(path)

    # Act
    day = target.day()

    # Assert
    assert day is None


def test_should_replace_the_file_with_the_day_when_the_lint_is_recorded(tmp_path):
    # Arrange
    path = tmp_path / "wiki-lint.json"
    target = JsonWikiLintDayRepository(path)

    # Act
    target.save("2026-11-07")

    # Assert
    assert json.loads(path.read_text()) == {"day": "2026-11-07"}
