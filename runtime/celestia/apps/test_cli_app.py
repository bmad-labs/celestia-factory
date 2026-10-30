import json
import subprocess
import sys
from pathlib import Path

from celestia.apps.cli_app import main

CLI_SCRIPT = Path(__file__).resolve().parent / "cli_app.py"
ALL_PRESENT = {
    "uv": "uv 0.11.21",
    "tmux": "tmux 3.6b",
    "git": "git version 2.54.0",
    "gh": "gh version 2.103.0",
    "claude": "2.1.308 (Claude Code)",
}


def test_should_print_response_object_only_when_json_is_asked(capsys):
    # Arrange
    probe = ALL_PRESENT.get
    target = main

    # Act
    exit_code = target(["install-check", "--json"], probe)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert printed["status"] == "ok"
    assert [tool["name"] for tool in printed["data"]["tools"]] == ["uv", "tmux", "git", "gh", "claude"]


def test_should_exit_three_with_cf607_when_json_is_asked_and_a_tool_is_missing(capsys):
    # Arrange
    probe = (ALL_PRESENT | {"gh": None}).get
    target = main

    # Act
    exit_code = target(["install-check", "--json"], probe)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 3
    assert printed["code"] == "CF607"


def test_should_print_plain_summary_when_json_is_not_asked(capsys):
    # Arrange
    probe = (ALL_PRESENT | {"uv": "uv 0.10.9"}).get
    target = main

    # Act
    exit_code = target(["install-check"], probe)

    # Assert
    printed = capsys.readouterr().out
    assert exit_code == 3
    assert "uv: found 0.10.9, minimum 0.11, too old. Install: brew install uv" in printed


def test_should_exit_two_with_cf101_when_argument_is_unknown(capsys):
    # Arrange
    probe = ALL_PRESENT.get
    target = main

    # Act
    exit_code = target(["install-check", "--bogus", "--json"], probe)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 2
    assert printed == {"status": "invalid", "code": "CF101", "message": "unrecognized arguments: --bogus"}


def test_should_print_message_only_when_argument_is_unknown_without_json(capsys):
    # Arrange
    probe = ALL_PRESENT.get
    target = main

    # Act
    exit_code = target(["install-check", "--bogus"], probe)

    # Assert
    assert exit_code == 2
    assert capsys.readouterr().out == "unrecognized arguments: --bogus\n"


def test_should_exit_one_with_cf999_when_check_raises(capsys):
    # Arrange
    def probe(name):
        raise RuntimeError("probe broke")

    target = main

    # Act
    exit_code = target(["install-check", "--json"], probe)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert printed["code"] == "CF999"


def test_should_exit_three_with_cf607_when_script_runs_with_no_tools_on_path(tmp_path):
    # Arrange
    target = [sys.executable, str(CLI_SCRIPT), "install-check", "--json"]

    # Act
    completed = subprocess.run(
        target, capture_output=True, text=True, env={"PATH": str(tmp_path)}, check=False
    )

    # Assert
    assert completed.returncode == 3
    assert json.loads(completed.stdout)["code"] == "CF607"
