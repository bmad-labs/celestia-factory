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

PANE = "#{pane_id} #{pane_pid}"
ARGV = ["/py", "factory_exec.py", "s-1", "/e", "--", "claude"]


@pytest.fixture
def tmux_folder(tmp_path):
    """A login PATH folder with an executable named tmux, so the lookup finds it; it never runs."""
    binary = tmp_path / "tmux"
    binary.write_text("#!/bin/sh\nexit 99\n")
    binary.chmod(0o755)
    return tmp_path


def _tmux(tmux_folder: Path, *arguments: str) -> list[str]:
    return [str(tmux_folder / "tmux"), "-L", "celestia", *arguments]


def test_should_create_the_session_and_its_first_tab_when_no_session_runs(tmux_folder):
    # Arrange
    mock_run = FakeRun(
        lambda argv: (1, "", "no server running") if "has-session" in argv else (0, "%7 48211\n", "")
    )
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.new_window("Factory", Path("/w/po"), ARGV, "s-1")

    # Assert
    assert result == TmuxWindow("%7", 48211)
    assert mock_run.argvs[:2] == [
        _tmux(tmux_folder, "has-session", "-t", "factory"),
        _tmux(
            tmux_folder,
            "new-session",
            "-d",
            "-s",
            "factory",
            "-n",
            "Factory",
            "-c",
            "/w/po",
            "-P",
            "-F",
            PANE,
            *ARGV,
        ),
    ]
    assert mock_run.argvs[2:] == [
        _tmux(tmux_folder, "set-option", "-w", "-t", "factory:Factory", "automatic-rename", "off"),
        _tmux(tmux_folder, "set-option", "-w", "-t", "factory:Factory", "remain-on-exit", "on"),
        _tmux(tmux_folder, "set-option", "-p", "-t", "%7", "@celestia-session", "s-1"),
        _tmux(tmux_folder, "select-layout", "-t", "factory:Factory", "tiled"),
    ]


def test_should_open_a_new_tab_when_the_session_runs_without_that_tab(tmux_folder):
    # Arrange
    answers = {
        "has-session": (0, "", ""),
        "list-windows": (0, "Factory\n", ""),
        "new-window": (0, "%8 48212\n", ""),
    }
    mock_run = FakeRun(lambda argv: next((v for k, v in answers.items() if k in argv), (0, "", "")))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.new_window("Labs", Path("/w/lab-1"), ARGV, "s-1")

    # Assert
    assert result == TmuxWindow("%8", 48212)
    assert (
        _tmux(
            tmux_folder,
            "new-window",
            "-d",
            "-P",
            "-F",
            PANE,
            "-t",
            "factory:",
            "-n",
            "Labs",
            "-c",
            "/w/lab-1",
            *ARGV,
        )
        in mock_run.argvs
    )


def test_should_split_an_existing_tab_when_it_holds_another_agent(tmux_folder):
    # Arrange
    def answer(argv):
        if "has-session" in argv:
            return (0, "", "")
        if "list-windows" in argv:
            return (0, "Factory Labs\n", "")
        if "split-window" in argv:
            return (0, "%9 48213\n", "")
        return (0, "", "")

    mock_run = FakeRun(answer)
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.new_window("Factory", Path("/w/zhongli"), ARGV, "s-1")

    # Assert
    assert result == TmuxWindow("%9", 48213)
    assert (
        _tmux(
            tmux_folder,
            "split-window",
            "-d",
            "-P",
            "-F",
            PANE,
            "-t",
            "factory:Factory",
            "-c",
            "/w/zhongli",
            *ARGV,
        )
        in mock_run.argvs
    )


def test_should_mark_the_empty_tabs_pane_with_its_option_when_the_placeholder_opens(tmux_folder):
    # Arrange
    answers = {
        "has-session": (0, "", ""),
        "list-windows": (0, "Factory\n", ""),
        "new-window": (0, "%5 48211\n", ""),
    }
    mock_run = FakeRun(lambda argv: next((v for k, v in answers.items() if k in argv), (0, "", "")))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    target.open_placeholder("Labs", "No Lab runs yet.")

    # Assert
    assert _tmux(tmux_folder, "set-option", "-p", "-t", "%5", "@celestia-placeholder", "1") in (
        mock_run.argvs
    )
    assert _tmux(tmux_folder, "set-option", "-w", "-t", "%5", "remain-on-exit", "on") in mock_run.argvs


def test_should_kill_the_placeholder_pane_opened_by_another_instance_when_the_first_lab_agent_opens(
    tmux_folder,
):
    # Arrange: the option lives on the server, so a second process finds it with no shared memory.
    answers = {
        "has-session": (0, "", ""),
        "list-windows": (0, "Factory\n", ""),
        "new-window": (0, "%5 48211\n", ""),
        "list-panes": (0, "%5 1 0 sleep\n%6 - 1 claude\n%7 - 1 sleep\n", ""),
    }
    mock_run = FakeRun(lambda argv: next((v for k, v in answers.items() if k in argv), (0, "", "")))
    opener = TmuxCliApi(lambda: str(tmux_folder), mock_run)
    opener.open_placeholder("Labs", "No Lab runs yet.")
    runner = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    placeholders = runner.placeholders()
    for pane_id in placeholders:
        runner.kill_window(pane_id)

    # Assert
    assert placeholders == ("%5",)
    assert (
        _tmux(
            tmux_folder,
            "list-panes",
            "-s",
            "-t",
            "factory",
            "-F",
            "#{pane_id} #{?@celestia-placeholder,#{@celestia-placeholder},-} "
            "#{?@celestia-session,1,0} #{pane_current_command}",
        )
        in mock_run.argvs
    )
    assert mock_run.argvs[-1] == _tmux(tmux_folder, "kill-pane", "-t", "%5")


def test_should_kill_an_untagged_placeholder_a_runtime_before_the_option_left(tmux_folder):
    # Arrange: the Labs pane runs `sleep` and carries no option, as an older CLI left it; the Lab Agent
    # panes carry their session option. The find runs in the runner, a second process with no memory.
    answers = {
        "has-session": (0, "", ""),
        "list-windows": (0, "Factory\n", ""),
        "new-window": (0, "%5 48211\n", ""),
        "list-panes": (0, "%5 - 0 sleep\n%6 0 1 claude\n%7 0 1 claude\n", ""),
    }
    mock_run = FakeRun(lambda argv: next((v for k, v in answers.items() if k in argv), (0, "", "")))
    opener = TmuxCliApi(lambda: str(tmux_folder), mock_run)
    opener.open_placeholder("Labs", "No Lab runs yet.")
    runner = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    placeholders = runner.placeholders()
    for pane_id in placeholders:
        runner.kill_window(pane_id)

    # Assert
    assert placeholders == ("%5",)
    assert mock_run.argvs[-1] == _tmux(tmux_folder, "kill-pane", "-t", "%5")


def test_should_answer_no_placeholder_when_the_factory_session_does_not_run(tmux_folder):
    # Arrange
    target = TmuxCliApi(
        lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", "no server running on /tmp/x"))
    )

    # Act
    placeholders = target.placeholders()

    # Assert
    assert placeholders == ()


def test_should_respawn_the_pane_with_the_end_line_when_the_session_ends(tmux_folder):
    # Arrange
    def answer(argv):
        if "display" in argv:
            return (0, "s-1 48211\n", "")
        return (0, "", "")

    mock_run = FakeRun(answer)
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    kept = target.print_pane_end("%7", "s-1", "session ended stop at 2026-11-02T09:12:30Z")

    # Assert
    assert kept is True
    assert mock_run.argvs == [
        _tmux(
            tmux_folder,
            "display",
            "-p",
            "-t",
            "%7",
            "#{?@celestia-session,#{@celestia-session},-} #{pane_pid}",
        ),
        _tmux(tmux_folder, "set-option", "-w", "-t", "%7", "remain-on-exit", "on"),
        _tmux(
            tmux_folder,
            "respawn-pane",
            "-k",
            "-t",
            "%7",
            "--",
            "sh",
            "-c",
            "printf '%s\\n' 'session ended stop at 2026-11-02T09:12:30Z'; exec sleep 86400",
        ),
    ]


def test_should_answer_false_when_the_ended_panes_window_is_already_gone(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", "can't find pane: %7")))

    # Act
    kept = target.print_pane_end("%7", "s-1", "session ended stop at 2026-11-02T09:12:30Z")

    # Assert
    assert kept is False


def test_should_not_respawn_a_stale_pane_id_that_now_names_another_session(tmux_folder):
    # Arrange: tmux pane ids restart at `%0`, so a recorded id can name a new pane after a restart.
    mock_run = FakeRun(lambda argv: (0, "s-other 48211\n", ""))

    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    kept = target.print_pane_end("%7", "s-1", "session ended stop at 2026-11-02T09:12:30Z")

    # Assert
    assert kept is False
    assert [argv[3] for argv in mock_run.argvs] == ["display"]


@pytest.mark.parametrize(
    ("owner", "closed"),
    [("s-1 48211", True), ("- 48211", True), ("- 999", False), ("s-other 48211", False)],
    ids=["its own option", "untagged with its pid", "untagged with another pid", "another session"],
)
def test_should_close_only_the_pane_of_the_finished_session(tmux_folder, owner, closed):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, f"{owner}\n" if "display" in argv else "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.close_session_pane("%7", "s-1", 48211)

    # Assert
    assert result is closed
    assert (_tmux(tmux_folder, "kill-pane", "-t", "%7") in mock_run.argvs) is closed


def test_should_list_each_pane_with_its_session_option_and_pid_when_the_session_runs(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "%3 s-1 48211\n%4 s-2 48212\n%5 - 48213\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    panes = target.panes_with_sessions()

    # Assert
    assert panes == (("%3", "s-1", 48211), ("%4", "s-2", 48212), ("%5", "", 48213))
    assert mock_run.argvs == [
        _tmux(
            tmux_folder,
            "list-panes",
            "-s",
            "-t",
            "factory",
            "-F",
            "#{pane_id} #{?@celestia-session,#{@celestia-session},-} #{pane_pid}",
        )
    ]


def test_should_respawn_an_untagged_pane_when_its_pid_is_the_sessions_pid(tmux_folder):
    # Arrange: a pane from the previous runtime has no option but its pid is the registry's.
    def answer(argv):
        if "display" in argv:
            return (0, "- 48211\n", "")
        return (0, "", "")

    mock_run = FakeRun(answer)
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    kept = target.print_pane_end("%7", "s-1", "session ended stop at 2026-11-02T09:12:30Z", 48211)

    # Assert
    assert kept is True
    assert _tmux(tmux_folder, "set-option", "-p", "-t", "%7", "@celestia-session", "s-1") in (mock_run.argvs)
    assert any("respawn-pane" in argv for argv in mock_run.argvs)


def test_should_not_respawn_an_untagged_pane_when_its_pid_is_another_sessions(tmux_folder):
    # Arrange
    target = TmuxCliApi(
        lambda: str(tmux_folder), FakeRun(lambda argv: (0, "- 48299\n" if "display" in argv else "", ""))
    )

    # Act
    kept = target.print_pane_end("%7", "s-1", "session ended stop at 2026-11-02T09:12:30Z", 48211)

    # Assert
    assert kept is False


def test_should_raise_cf999_when_tmux_refuses_the_session_option(tmux_folder):
    # Arrange: a tmux without user pane options leaves the pane untaggable, so the launch must refuse.
    def answer(argv):
        if "set-option" in argv and "@celestia-session" in argv:
            return (1, "", "unknown option: @celestia-session")
        if "has-session" in argv:
            return (1, "", "no server running")
        if "new-session" in argv:
            return (0, "%7 48211\n", "")
        return (0, "", "")

    mock_run = FakeRun(answer)
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    act = lambda: target.new_window("Factory", Path("/w/po"), ["claude"], "s-1")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert raised.value.message.startswith("tmux set-option failed")
    assert _tmux(tmux_folder, "kill-pane", "-t", "%7") in mock_run.argvs


def test_should_call_plain_tmux_when_the_login_path_has_none(tmp_path):
    # Arrange
    mock_run = FakeRun(
        lambda argv: (1, "", "no server running") if "has-session" in argv else (0, "%1 48211\n", "")
    )
    target = TmuxCliApi(lambda: str(tmp_path), mock_run)

    # Act
    target.new_window("Factory", Path("/w/po"), ["claude"], "s-1")

    # Assert
    assert mock_run.argvs[0][0] == "tmux"


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        ((1, "", "duplicate session\n"), "tmux new-session failed: duplicate session"),
        (subprocess.TimeoutExpired("tmux", 10), "tmux new-session did not run"),
        (FileNotFoundError("tmux"), "tmux new-session did not run"),
        ((0, "%7\n", ""), "tmux printed '%7\\n'"),
        ((0, "%7 pid\n", ""), "tmux printed '%7 pid\\n'"),
    ],
    ids=["exit-1", "timeout", "missing", "one-field", "pid-not-a-number"],
)
def test_should_raise_cf999_when_tmux_fails(tmux_folder, answer, message):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: answer))

    # Act
    act = lambda: target.new_window("Factory", Path("/w/po"), ["claude"], "s-1")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code == ErrorCode.UNKNOWN
    assert raised.value.message.startswith(message)


def test_should_kill_the_pane_by_id_and_answer_true_when_asked(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.kill_window("%7")

    # Assert
    assert result is True
    assert mock_run.argvs == [_tmux(tmux_folder, "kill-pane", "-t", "%7")]


@pytest.mark.parametrize(
    "answer",
    [
        "can't find pane: %7",
        "can't find window: Factory",
        "no server running on /tmp/tmux-501/celestia",
        "no such pane: %7",
    ],
)
def test_should_answer_false_when_the_pane_is_already_gone(tmux_folder, answer):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", answer)))

    # Act
    result = target.kill_window("%7")

    # Assert
    assert result is False


def test_should_raise_cf999_when_tmux_refuses_the_kill(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", "server is busy")))

    # Act
    act = lambda: target.kill_window("%7")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert raised.value.message == "tmux kill-pane failed: server is busy"


def test_should_list_every_pane_with_its_pid_and_dead_flag_when_the_session_runs(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "%3 48211 0\n%4 48212 1\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.windows()

    # Assert
    assert result == [
        TmuxWindowState("%3", 48211, False),
        TmuxWindowState("%4", 48212, True),
    ]
    assert mock_run.argvs == [
        _tmux(tmux_folder, "list-panes", "-s", "-t", "factory", "-F", "#{pane_id} #{pane_pid} #{pane_dead}")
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
def test_should_answer_no_pane_when_the_factory_session_does_not_run(tmux_folder, reason):
    # Arrange
    mock_run = FakeRun(lambda argv: (1, "", reason))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.windows()

    # Assert
    assert result == []
    assert [argv[3] for argv in mock_run.argvs] == ["list-panes"]


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        ((0, "%3 pid 0\n", ""), "tmux list-panes printed '%3 pid 0'"),
        ((0, "%3 48211\n", ""), "tmux list-panes printed '%3 48211'"),
        ((0, "%5 48213 2\n", ""), "tmux list-panes printed '%5 48213 2'"),
        ((1, "", "permission denied\n"), "tmux list-panes failed: permission denied"),
        (
            (1, "", "error connecting to /tmp/tmux-501/celestia (Connection refused)\n"),
            "tmux list-panes failed",
        ),
        (subprocess.TimeoutExpired("tmux", 10), "tmux list-panes did not run"),
    ],
    ids=["pid-not-a-number", "one-field", "dead-not-a-flag", "exit-1", "connect-failed", "timeout"],
)
def test_should_raise_cf999_when_the_pane_list_breaks(tmux_folder, answer, message):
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
        _tmux(tmux_folder, "list-clients", "-F", "#{client_activity} #{client_control_mode}")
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


def test_should_answer_the_view_is_attached_when_a_control_client_watches_the_factory_session(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "1\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.view_attached()

    # Assert
    assert result is True
    assert mock_run.argvs == [
        _tmux(tmux_folder, "list-clients", "-t", "factory", "-F", "#{client_control_mode}")
    ]


def test_should_answer_no_view_when_nobody_watches_the_session(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.view_attached()

    # Assert
    assert result is False


def test_should_answer_no_view_when_the_client_is_not_a_control_client(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "0\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.view_attached()

    # Assert
    assert result is False


def test_should_set_both_tab_title_options_on_the_private_server(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    target.name_tabs_after_windows()

    # Assert
    assert mock_run.argvs == [
        _tmux(tmux_folder, "set-option", "-g", "set-titles", "on"),
        _tmux(tmux_folder, "set-option", "-g", "set-titles-string", "#{window_name}"),
    ]


def test_should_answer_nothing_when_tmux_refuses_a_tab_title_option(tmux_folder):
    # Arrange: the server may refuse either option; a lost tab title must not raise.
    mock_run = FakeRun(lambda argv: (1, "", "invalid option: set-titles"))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.name_tabs_after_windows()

    # Assert
    assert result is None
    assert len(mock_run.argvs) == 2


@pytest.mark.parametrize(("printed", "expected"), [("1", True), ("0", False)], ids=["scrolling", "prompt"])
def test_should_read_the_pane_mode_when_the_gate_asks(tmux_folder, printed, expected):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, f"{printed}\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.pane_in_mode("%7")

    # Assert
    assert result is expected
    assert mock_run.argvs == [_tmux(tmux_folder, "display", "-p", "-t", "%7", "#{pane_in_mode}")]


def test_should_raise_cf999_when_the_pane_mode_is_not_a_flag(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (0, "2\n", "")))

    # Act
    act = lambda: target.pane_in_mode("%7")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert "tmux display printed '2'" in raised.value.message


def test_should_capture_the_last_lines_with_their_colours_when_the_prompt_is_read(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "\x1b[2m> a hint\x1b[0m\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.prompt_text("%7")

    # Assert
    assert result == "\x1b[2m> a hint\x1b[0m\n"
    assert mock_run.argvs == [_tmux(tmux_folder, "capture-pane", "-p", "-e", "-t", "%7", "-S", "-3")]


def test_should_read_twenty_lines_of_plain_text_when_a_crashed_pane_is_captured(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "Error: no API key\n", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    result = target.pane_tail("%7")

    # Assert
    assert result == "Error: no API key\n"
    assert mock_run.argvs == [_tmux(tmux_folder, "capture-pane", "-p", "-t", "%7", "-S", "-20")]


def test_should_remove_the_text_before_and_behind_the_cursor_when_a_row_is_cleared(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    target.clear_line("%7")

    # Assert
    assert mock_run.argvs == [_tmux(tmux_folder, "send-keys", "-t", "%7", "C-u", "C-k")]


def test_should_type_the_line_and_press_enter_as_two_events_when_a_wake_is_typed(tmux_folder):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = TmuxCliApi(lambda: str(tmux_folder), mock_run)

    # Act
    target.type_text("%7", "[factory-wake id=w-1] New work is waiting.")
    target.press_enter("%7")

    # Assert
    assert mock_run.argvs == [
        _tmux(tmux_folder, "send-keys", "-t", "%7", "-l", "[factory-wake id=w-1] New work is waiting."),
        _tmux(tmux_folder, "send-keys", "-t", "%7", "Enter"),
    ]


def test_should_raise_cf999_when_the_keys_cannot_be_sent(tmux_folder):
    # Arrange
    target = TmuxCliApi(lambda: str(tmux_folder), FakeRun(lambda argv: (1, "", "no such pane\n")))

    # Act
    act = lambda: target.type_text("%7", "line")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert raised.value.message.startswith("tmux send-keys failed")
