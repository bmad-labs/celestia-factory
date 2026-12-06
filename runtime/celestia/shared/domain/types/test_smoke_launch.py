"""Story 9.19: the smoke launch builds the same argv shape a real Agent launch uses (AC 5)."""

from pathlib import Path

from celestia.shared.domain.types.smoke_launch import SmokeLaunch


def _launch() -> SmokeLaunch:
    return SmokeLaunch(
        binary="/tools/claude",
        session_id="s-1",
        cwd=Path("/tmp/scratch"),
        settings=Path("/h/settings/dev.json"),
        config_folder=Path("/h/claude"),
        permission_mode="acceptEdits",
        model="claude-opus-5-5",
        first_prompt="Load the factory-dev skill.",
        environment={},
    )


def test_should_disallow_ask_user_question_when_the_smoke_launch_is_built():
    # Arrange
    target = _launch()

    # Act
    result = target.argv()

    # Assert
    assert result[result.index("--strict-mcp-config") + 1 :][:2] == [
        "--disallowedTools",
        "AskUserQuestion",
    ]
