import pytest

from celestia.shared.domain.rules.tool_check import check_tool
from celestia.shared.domain.types.tool_requirement import ToolRequirement

TMUX = ToolRequirement("tmux", "3.6b", "brew install tmux")
UV = ToolRequirement("uv", "0.11", "brew install uv")
GIT = ToolRequirement("git", None, "brew install git")


@pytest.mark.parametrize(
    ("requirement", "version_output", "expected_found", "expected_passed"),
    [
        (TMUX, "tmux 3.6b", True, True),
        (TMUX, "tmux 3.8", True, True),
        (TMUX, "tmux 3.6a", True, False),
        (TMUX, None, False, False),
        (UV, "uv 0.10.9", True, False),
        (UV, "uv 0.11.0", True, True),
        (UV, "uv: unexpected output", True, False),
        (GIT, "git version 2.39.5 (Apple Git-154)", True, True),
        (GIT, "git: odd output", True, True),
        (GIT, None, False, False),
    ],
)
def test_should_judge_tool_when_version_output_is_given(
    requirement, version_output, expected_found, expected_passed
):
    # Arrange
    target = check_tool

    # Act
    result = target(requirement, version_output)

    # Assert
    assert result.requirement == requirement
    assert result.found is expected_found
    assert result.passed is expected_passed
