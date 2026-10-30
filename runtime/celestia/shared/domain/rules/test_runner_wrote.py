import pytest

from celestia.shared.domain.rules.runner_wrote import runner_wrote

JOURNAL = frozenset({"runs/1-5/state.jsonl", "control.json"})


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (".factory/runs/1-5/state.jsonl", True),
        (".factory/control.json", True),
        (".factory/control.json.tmp", True),
        (".factory/archive/runs/1-5/state/20261102T090000000000Z.jsonl", True),
        (".factory/archive/control/20261102T090000000000Z.json", True),
        (".factory/budget.json", False),
        (".factory/runs/1-6/state.jsonl", False),
        (".factory/archive/budget/20261102T090000000000Z.json", False),
        (".factory/archive/rejected/20261102T090000000000Z/.factory/x.json", True),
        (".factory/archive/control/20261102T090000000000Z.yaml", False),
        (".factory/archive/control/x", False),
        (".factory/archive/control/sub/20261102T090000000000Z.json", False),
        ("control.json", False),
        ("README.md", False),
        (".factory", False),
    ],
)
def test_should_tell_runner_writes_from_strays_when_a_changed_path_is_checked(path, expected):
    # Arrange
    journal = JOURNAL

    # Act
    result = runner_wrote(path, journal)

    # Assert
    assert result is expected
