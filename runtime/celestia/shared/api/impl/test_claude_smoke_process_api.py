import subprocess
from pathlib import Path

from celestia.shared.api.impl.claude_smoke_process_api import ClaudeSmokeProcessApi
from celestia.shared.domain.types.smoke_launch import SmokeLaunch

SERVER = "celestia-smoke-abc12345"
CLAUDE = "/tools/claude/2.1.308/claude"
SETTINGS = Path("/scratch/home/claude/smoke.settings.json")
CWD = Path("/scratch/home/work/smoke")
CONFIG = Path("/scratch/home/claude")


class FakeRun:
    def __init__(self, stdout="", code=0):
        self.stdout = stdout
        self.code = code
        self.argvs: list[list[str]] = []
        self.envs: list[dict | None] = []

    def __call__(self, argv, **kwargs):
        self.argvs.append(list(argv))
        self.envs.append(kwargs.get("env"))
        return subprocess.CompletedProcess(argv, self.code, self.stdout, "")


def _launch(prompt: str = "Reply with exactly: ready") -> SmokeLaunch:
    return SmokeLaunch(
        binary=CLAUDE,
        session_id="s-1",
        cwd=CWD,
        settings=SETTINGS,
        config_folder=CONFIG,
        permission_mode="acceptEdits",
        model="copilot-haiku",
        first_prompt=prompt,
        environment={"CLAUDE_CONFIG_DIR": str(CONFIG), "DISABLE_UPDATES": "1"},
    )


def test_should_start_the_session_as_a_tmux_windows_command_with_the_launch_argv_when_start_is_called():
    # Arrange
    run = FakeRun()
    target = ClaudeSmokeProcessApi(SERVER, run)

    # Act
    target.start(_launch())

    # Assert
    argv = run.argvs[0]
    assert argv[:6] == ["tmux", "-L", SERVER, "new-session", "-d", "-s"]
    assert argv[argv.index("--") + 1 :] == [
        CLAUDE,
        "--session-id",
        "s-1",
        "--settings",
        str(SETTINGS),
        "--setting-sources",
        "project",
        "--strict-mcp-config",
        "--disallowedTools",
        "AskUserQuestion",
        "--permission-mode",
        "acceptEdits",
        "--model",
        "copilot-haiku",
        "Reply with exactly: ready",
    ]
    assert f"CLAUDE_CONFIG_DIR={CONFIG}" in argv


def test_should_run_one_headless_turn_with_the_same_flags_and_p_when_print_turn_is_called():
    # Arrange
    run = FakeRun()
    target = ClaudeSmokeProcessApi(SERVER, run)

    # Act
    target.print_turn(_launch("say hi"), {"ANTHROPIC_BASE_URL": "http://127.0.0.1:1"})

    # Assert
    argv = run.argvs[0]
    assert argv[0] == CLAUDE
    assert argv[-2:] == ["-p", "say hi"]
    assert run.envs[0]["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:1"


def test_should_kill_the_private_server_when_stop_is_called():
    # Arrange
    run = FakeRun()
    target = ClaudeSmokeProcessApi(SERVER, run)

    # Act
    target.stop()

    # Assert
    assert run.argvs[0] == ["tmux", "-L", SERVER, "kill-server"]


def test_should_answer_no_error_when_the_server_was_never_started_and_stop_runs():
    # Arrange
    run = FakeRun(code=1)
    target = ClaudeSmokeProcessApi(SERVER, run)

    # Act
    target.stop()

    # Assert
    assert run.argvs == [["tmux", "-L", SERVER, "kill-server"]]


def test_should_read_the_agents_of_the_run_config_folder_when_agents_is_called():
    # Arrange
    run = FakeRun(stdout='[{"sessionId": "s-1", "name": "n", "pid": 7, "status": "idle"}]')
    target = ClaudeSmokeProcessApi(SERVER, run)

    # Act
    result = target.agents(_launch())

    # Assert
    assert [(entry.session_id, entry.status) for entry in result] == [("s-1", "idle")]
    assert run.argvs[0] == [CLAUDE, "agents", "--json"]
    assert run.envs[0]["CLAUDE_CONFIG_DIR"] == str(CONFIG)


def test_should_read_the_transcript_of_the_session_when_it_has_written_one(tmp_path):
    # Arrange
    from celestia.shared.domain.rules.transcript_path import transcript_path

    path = transcript_path(tmp_path, CWD, "s-1")
    path.parent.mkdir(parents=True)
    path.write_text('{"type": "user"}\n', encoding="utf-8")
    target = ClaudeSmokeProcessApi(SERVER, FakeRun())

    # Act
    result = target.transcript(tmp_path, CWD, "s-1")

    # Assert
    assert result == ['{"type": "user"}']


def test_should_answer_no_line_when_the_transcript_never_appeared(tmp_path):
    # Arrange
    target = ClaudeSmokeProcessApi(SERVER, FakeRun())

    # Act
    result = target.transcript(tmp_path, CWD, "s-missing")

    # Assert
    assert result == []


def test_should_answer_no_window_when_the_private_server_does_not_run():
    # Arrange
    target = ClaudeSmokeProcessApi(SERVER, FakeRun(code=1))

    # Act
    result = target.window()

    # Assert
    assert result is None
