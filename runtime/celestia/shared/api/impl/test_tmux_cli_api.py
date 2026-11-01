import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.domain.types.tmux_window import TmuxWindow
from celestia.shared.domain.types.tmux_window_state import TmuxWindowState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@pytest.fixture
def tmux_folder(tmp_path):
    """A login PATH folder with an executable named tmux, so the lookup finds it; it never runs."""
    binary = tmp_path / "tmux"
    binary.write_text("#!/bin/sh\nexit 99\n")
    binary.chmod(0o755)
    return tmp_path


def test_should_start_server_and_session_when_has_session_fails(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (1, "", "no server running") if "has-session" in argv else (0, "", ""))
    target = TmuxCliApi(lambda: f"/nowhere:{tmux_folder}", mock_run)

    # Act
    target.ensure_session()

    # Assert
    tmux = str(tmux_folder / "tmux")
    assert mock_run.argvs == [
        [tmux, "-L", "celestia", "has-session", "-t", "factory"],
        [tmux, "-L", "celestia", "new-session", "-d", "-s", "factory", "-n", "runner-log"],
    ]
    assert mock_run.calls[0][1]["timeout"] == 10


def test_should_start_nothing_when_the_session_runs(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    target.ensure_session()

    # Assert
    assert len(mock_run.calls) == 1


def test_should_open_a_window_running_the_argv_and_return_its_ids_when_tmux_answers(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "@7 48211\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.new_window(
        "Nahida", Path("/w/po"), ["/py", "factory_exec.py", "s-1", "/e", "--", "claude"]
    )

    # Assert
    assert result == TmuxWindow("@7", 48211)
    assert mock_run.argvs == [
        [
            str(tmux_folder / "tmux"),
            "-L",
            "celestia",
            "new-window",
            "-d",
            "-P",
            "-F",
            "#{window_id} #{pane_pid}",
            "-t",
            "factory:",
            "-n",
            "Nahida",
            "-c",
            "/w/po",
            "/py",
            "factory_exec.py",
            "s-1",
            "/e",
            "--",
            "claude",
        ]
    ]


def test_should_call_plain_tmux_when_the_login_path_has_none(tmp_path):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmp_path), mock_run)

    # Act
    target.ensure_session()

    # Assert
    assert mock_run.argvs[0][0] == "tmux"


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        ((1, "", "duplicate session\n"), "tmux new-window failed: duplicate session"),
        (subprocess.TimeoutExpired("tmux", 10), "tmux new-window did not run"),
        (FileNotFoundError("tmux"), "tmux new-window did not run"),
        ((0, "@7\n", ""), "tmux new-window printed '@7\\n'"),
        ((0, "@7 pid\n", ""), "tmux new-window printed '@7 pid\\n'"),
    ],
    ids=["exit-1", "timeout", "missing", "one-field", "pid-not-a-number"],
)
def test_should_raise_cf999_when_tmux_fails(tmux_folder, answer, message):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: answer))

    # Act
    act = lambda: target.new_window("Nahida", Path("/w/po"), ["claude"])

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code == ErrorCode.UNKNOWN
    assert raised.value.message.startswith(message)


def test_should_kill_the_window_by_id_and_answer_true_when_asked(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.kill_window("@7")

    # Assert
    assert result is True
    assert mock_run.argvs == [[str(tmux_folder / "tmux"), "-L", "celestia", "kill-window", "-t", "@7"]]


@pytest.mark.parametrize(
    "answer",
    ["can't find window: @7", "no server running on /tmp/tmux-501/celestia", "no such window: @7"],
)
def test_should_answer_false_when_the_window_is_already_gone(tmux_folder, answer):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", answer)))

    # Act
    result = target.kill_window("@7")

    # Assert
    assert result is False


def test_should_raise_cf999_when_tmux_refuses_the_kill(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", "server is busy")))

    # Act
    act = lambda: target.kill_window("@7")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert raised.value.message == "tmux kill-window failed: server is busy"


def test_should_list_every_window_with_its_pane_and_dead_flag_when_the_session_runs(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "@3 48211 0\n@4 48212 1\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.windows()

    # Assert
    assert result == [
        TmuxWindowState("@3", 48211, False),
        TmuxWindowState("@4", 48212, True),
    ]
    assert mock_run.argvs == [
        [
            str(tmux_folder / "tmux"),
            "-L",
            "celestia",
            "list-windows",
            "-t",
            "factory",
            "-F",
            "#{window_id} #{pane_pid} #{pane_dead}",
        ],
    ]


@pytest.mark.parametrize(
    "reason",
    [
        "no server running on /tmp/tmux-501/celestia\n",
        "can't find session: factory\n",
        "no such session: factory\n",
    ],
    ids=["no-server", "cannot-find-session", "no-such-session"],
)
def test_should_answer_no_window_when_the_factory_session_does_not_run(tmux_folder, reason):
    # Arrange
    mock_run = FakeRun(lambda argv: (1, "", reason))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.windows()

    # Assert
    assert result == []
    assert [argv[3] for argv in mock_run.argvs] == ["list-windows"]


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        ((0, "@3 pid 0\n", ""), "tmux list-windows printed '@3 pid 0'"),
        ((0, "@3 48211\n", ""), "tmux list-windows printed '@3 48211'"),
        ((0, "@5 48213 2\n", ""), "tmux list-windows printed '@5 48213 2'"),
        ((1, "", "permission denied\n"), "tmux list-windows failed: permission denied"),
        (
            (1, "", "error connecting to /tmp/tmux-501/celestia (Connection refused)\n"),
            "tmux list-windows failed",
        ),
        (subprocess.TimeoutExpired("tmux", 10), "tmux list-windows did not run"),
    ],
    ids=["pid-not-a-number", "one-field", "dead-not-a-flag", "exit-1", "connect-failed", "timeout"],
)
def test_should_raise_cf999_when_the_window_list_breaks(tmux_folder, answer, message):
    # Arrange
    mock_run = FakeRun(lambda argv: answer)
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    act = lambda: target.windows()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code == ErrorCode.UNKNOWN
    assert raised.value.message.startswith(message)


def test_should_tell_the_latest_client_activity_when_a_human_uses_the_view(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "1730000000 1\n1730000300 0\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.last_client_activity()

    # Assert
    assert result == datetime.fromtimestamp(1730000300, UTC)
    assert mock_run.argvs == [
        [
            str(tmux_folder / "tmux"),
            "-L",
            "celestia",
            "list-clients",
            "-F",
            "#{client_activity} #{client_control_mode}",
        ]
    ]


@pytest.mark.parametrize(
    "answer",
    [
        (0, "", ""),
        (1, "", "no server running on /tmp/tmux-501/celestia\n"),
        (1, "", "can't find session: factory\n"),
    ],
    ids=["no-client", "no-server", "no-session"],
)
def test_should_answer_no_activity_when_nobody_watches_the_view(tmux_folder, answer):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: answer))

    # Act
    result = target.last_client_activity()

    # Assert
    assert result is None


@pytest.mark.parametrize(
    "reason",
    [
        "permission denied\n",
        "error connecting to /tmp/tmux-501/celestia (Connection refused)\n",
    ],
    ids=["permission-denied", "connect-failed"],
)
def test_should_raise_cf999_when_the_client_list_fails_for_another_reason(tmux_folder, reason):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", reason)))

    # Act
    act = lambda: target.last_client_activity()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert raised.value.message.startswith("tmux list-clients failed")


def test_should_raise_cf999_when_the_client_list_breaks(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (0, "1730000000\n", "")))

    # Act
    act = lambda: target.last_client_activity()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "tmux list-clients printed '1730000000'" in raised.value.message


@pytest.mark.parametrize(("printed", "expected"), [("1", True), ("0", False)], ids=["scrolling", "prompt"])
def test_should_read_the_pane_mode_when_the_gate_asks(tmux_folder, printed, expected):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, f"{printed}\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.pane_in_mode("@7")

    # Assert
    assert result is expected
    assert mock_run.argvs == [
        [str(tmux_folder / "tmux"), "-L", "celestia", "display", "-p", "-t", "@7", "#{pane_in_mode}"]
    ]


def test_should_raise_cf999_when_the_pane_mode_is_not_a_flag(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (0, "2\n", "")))

    # Act
    act = lambda: target.pane_in_mode("@7")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert "tmux display printed '2'" in raised.value.message


def test_should_capture_the_last_lines_with_their_colours_when_the_prompt_is_read(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "\x1b[2m> a hint\x1b[0m\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.prompt_text("@7")

    # Assert
    assert result == "\x1b[2m> a hint\x1b[0m\n"
    assert mock_run.argvs == [
        [str(tmux_folder / "tmux"), "-L", "celestia", "capture-pane", "-p", "-e", "-t", "@7", "-S", "-3"]
    ]


def test_should_read_twenty_lines_of_plain_text_when_a_crashed_pane_is_captured(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "Error: no API key\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.pane_tail("@7")

    # Assert
    assert result == "Error: no API key\n"
    assert mock_run.argvs == [
        [str(tmux_folder / "tmux"), "-L", "celestia", "capture-pane", "-p", "-t", "@7", "-S", "-20"]
    ]


def test_should_type_the_line_and_press_enter_in_one_call_when_keys_are_sent(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    target.send_keys("@7", "[factory-wake id=w-1] New work is waiting.")

    # Assert
    assert mock_run.argvs == [
        [
            str(tmux_folder / "tmux"),
            "-L",
            "celestia",
            "send-keys",
            "-t",
            "@7",
            "-l",
            "[factory-wake id=w-1] New work is waiting.",
            ";",
            "send-keys",
            "-t",
            "@7",
            "Enter",
        ]
    ]


def test_should_raise_cf999_when_the_keys_cannot_be_sent(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", "no such window\n")))

    # Act
    act = lambda: target.send_keys("@7", "line")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.message == "tmux send-keys failed: no such window"


def test_should_look_the_binary_up_once_when_tmux_is_called_again(tmux_folder):
    # Arrange
    lookups = []

    def search_path():
        lookups.append(1)
        return str(tmux_folder)

    target = TmuxCliApi(search_path, FakeRun(lambda argv: (0, "", "")))

    # Act
    target.ensure_session()
    target.kill_window("@7")

    # Assert
    assert len(lookups) == 1


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ((0, "", ""), True),
        ((1, "", "can't find session: factory\n"), False),
        (FileNotFoundError("tmux"), False),
        (subprocess.TimeoutExpired("tmux", 10), False),
    ],
    ids=["runs", "no-session", "missing", "timeout"],
)
def test_should_tell_whether_the_factory_session_runs_when_has_session_is_asked(
    tmux_folder, answer, expected
):
    # Arrange
    mock_run = FakeRun(lambda argv: answer)
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.has_session()

    # Assert
    assert result is expected
    assert mock_run.argvs == [[str(tmux_folder / "tmux"), "-L", "celestia", "has-session", "-t", "factory"]]
