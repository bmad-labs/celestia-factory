from celestia.shared.domain.constants.tools import REQUIRED_TOOLS


def test_should_hold_stack_minimums_and_brew_lines_when_tools_are_listed():
    # Arrange
    expected = [
        ("uv", "0.11", "brew install uv"),
        ("tmux", "3.6b", "brew install tmux"),
        ("git", None, "brew install git"),
        ("gh", "2.103", "brew install gh"),
        ("claude", None, "brew install --cask claude-code"),
    ]
    target = REQUIRED_TOOLS

    # Act
    listed = [(tool.name, tool.minimum_version, tool.brew_install_line) for tool in target]

    # Assert
    assert listed == expected
