import pytest

from celestia.shared.transports.cli.install_check import run_install_check

ALL_PRESENT = {
    "uv": "uv 0.11.21 (Homebrew 2026-06-11 aarch64-apple-darwin)",
    "tmux": "tmux 3.6b",
    "git": "git version 2.54.0",
    "gh": "gh version 2.103.0 (2026-10-21)",
    "claude": "2.1.308 (Claude Code)",
}


def _fake_probe(outputs):
    return lambda name: outputs.get(name)


def test_should_print_one_line_per_tool_and_exit_zero_when_all_tools_pass():
    # Arrange
    probe = _fake_probe(ALL_PRESENT)
    target = run_install_check

    # Act
    response, summary = target(probe)

    # Assert
    assert response.exit_code == 0
    assert response.to_dict()["code"] == "CF000"
    assert response.to_dict()["data"]["tools"][1] == {
        "name": "tmux",
        "found_version": "3.6b",
        "minimum_version": "3.6b",
    }
    assert summary.splitlines() == [
        "uv: found 0.11.21, minimum 0.11, ok",
        "tmux: found 3.6b, minimum 3.6b, ok",
        "git: found 2.54.0, minimum any, ok",
        "gh: found 2.103.0, minimum 2.103, ok",
        "claude: found 2.1.308, minimum any, ok",
        "All 5 tools pass.",
    ]


@pytest.mark.parametrize(
    ("name", "output", "expected_line", "expected_message_part"),
    [
        (
            "tmux",
            None,
            "tmux: missing, minimum 3.6b. Install: brew install tmux",
            "tmux missing (minimum 3.6b); run `brew install tmux`",
        ),
        (
            "uv",
            "uv 0.10.9",
            "uv: found 0.10.9, minimum 0.11, too old. Install: brew install uv",
            "uv found 0.10.9 (minimum 0.11); run `brew install uv`",
        ),
        (
            "tmux",
            "tmux 3.6a",
            "tmux: found 3.6a, minimum 3.6b, too old. Install: brew install tmux",
            "tmux found 3.6a (minimum 3.6b); run `brew install tmux`",
        ),
        (
            "uv",
            "",
            "uv: found, version unreadable, minimum 0.11. Install: brew install uv",
            "uv found, version unreadable (minimum 0.11); run `brew install uv`",
        ),
        (
            "claude",
            None,
            "claude: missing, minimum any. Install: brew install --cask claude-code",
            "claude missing (minimum any); run `brew install --cask claude-code`",
        ),
    ],
)
def test_should_name_tool_and_fail_with_cf607_when_tool_is_missing_or_too_old(
    name, output, expected_line, expected_message_part
):
    # Arrange
    probe = _fake_probe(ALL_PRESENT | {name: output})
    target = run_install_check

    # Act
    response, summary = target(probe)

    # Assert
    result = response.to_dict()
    assert response.exit_code == 3
    assert result["status"] == "refused"
    assert result["code"] == "CF607"
    assert "data" not in result
    assert expected_message_part in result["message"]
    assert expected_line in summary.splitlines()
