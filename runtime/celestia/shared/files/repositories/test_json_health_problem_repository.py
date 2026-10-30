from datetime import UTC, datetime

from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository

FIRST = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LATER = datetime(2026, 11, 2, 9, 5, tzinfo=UTC)


def test_should_return_no_problem_when_health_file_is_missing(tmp_path):
    # Arrange
    target = JsonHealthProblemRepository(tmp_path / "health.json")

    # Act
    result = target.problems()

    # Assert
    assert result == []


def test_should_keep_first_since_and_new_message_when_same_key_is_added_again(tmp_path):
    # Arrange
    health_file = tmp_path / "health.json"
    target = JsonHealthProblemRepository(health_file)
    target.add("timer:publishing.loop", "push rejected", FIRST)

    # Act
    target.add("timer:publishing.loop", "rebase stopped", LATER)

    # Assert
    assert JsonHealthProblemRepository(health_file).problems() == [
        HealthProblem("timer:publishing.loop", "rebase stopped", FIRST)
    ]
    assert health_file.stat().st_mode & 0o777 == 0o600


def test_should_close_only_that_problem_when_key_is_removed(tmp_path):
    # Arrange
    target = JsonHealthProblemRepository(tmp_path / "health.json")
    target.add("config", "factory.toml is missing", FIRST)
    target.add("timer:publishing.loop", "push rejected", LATER)

    # Act
    target.remove("config")

    # Assert
    assert [problem.key for problem in target.problems()] == ["timer:publishing.loop"]


def test_should_start_empty_and_rewrite_file_when_health_file_is_corrupt(tmp_path):
    # Arrange
    health_file = tmp_path / "health.json"
    health_file.write_text('{"problems": [{"key": ')
    target = JsonHealthProblemRepository(health_file)

    # Act
    result = target.problems()

    # Assert
    assert result == []
    assert JsonHealthProblemRepository(health_file).problems() == []
    assert '"problems": []' in health_file.read_text()
