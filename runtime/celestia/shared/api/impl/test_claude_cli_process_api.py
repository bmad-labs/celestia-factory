import subprocess
from pathlib import Path

import pytest

from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi
from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.session_launch import SessionLaunch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

TOOLS = Path("/Users/u/.celestia/tools/claude")
CONFIG = Path("/Users/u/.celestia/acme-shop/claude")
PROFILE = Profile(
    model="claude-opus-5-5",
    effort="high",
    autocompact_window=1000000,
    active_compact_at=0.7,
    active_compact_idle_min=40,
    active_compact_idle_min_tokens=100000,
    late_checkpoint_at=0.9,
    checkpoint_wait_min=10,
    max_compactions=2,
    max_rss_mb=6144,
    max_age_hours=168,
)


class FakeRun:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def __call__(self, argv, **options):
        self.calls.append((argv, options))
        if isinstance(self.answer, BaseException):
            raise self.answer
        return subprocess.CompletedProcess(argv, *self.answer)


def test_should_run_the_pinned_install_and_return_its_version_when_it_answers():
    # Arrange
    mock_run = FakeRun((0, "2.1.308 (Claude Code)\n", ""))
    target = ClaudeCliProcessApi(TOOLS, CONFIG, mock_run)

    # Act
    result = target.version("2.1.308")

    # Assert
    assert result == "2.1.308"
    [(argv, options)] = mock_run.calls
    assert argv == ["/Users/u/.celestia/tools/claude/2.1.308/claude", "--version"]
    assert options["timeout"] == 10


@pytest.mark.parametrize(
    "answer",
    [
        FileNotFoundError("no claude"),
        PermissionError("not executable"),
        subprocess.TimeoutExpired("claude", 10),
        (1, "", "error"),
        (0, "", ""),
    ],
    ids=["missing", "not-executable", "timeout", "exit-1", "no-output"],
)
def test_should_return_none_when_the_install_does_not_report_a_version(answer):
    # Arrange
    target = ClaudeCliProcessApi(TOOLS, CONFIG, FakeRun(answer))

    # Act
    result = target.version("2.1.308")

    # Assert
    assert result is None


def test_should_list_sessions_of_the_factory_config_when_claude_agents_answers():
    # Arrange
    listing = (
        '[{"cwd": "/w/po", "kind": "interactive", "startedAt": 1, "pid": 41, "status": "idle",'
        ' "sessionId": "s-1", "name": "Nahida"},'
        ' {"cwd": "/w/x", "kind": "background", "startedAt": 2, "state": "done"}, 7]'
    )
    mock_run = FakeRun((0, listing, ""))
    target = ClaudeCliProcessApi(TOOLS, CONFIG, mock_run, own_environment={"HOME": "/Users/u"})

    # Act
    result = target.agents("2.1.308")

    # Assert
    assert result == [
        AgentStatus(session_id="s-1", name="Nahida", pid=41, status="idle"),
        AgentStatus(session_id=None, name=None, pid=None, status=None),
    ]
    [(argv, options)] = mock_run.calls
    assert argv == ["/Users/u/.celestia/tools/claude/2.1.308/claude", "agents", "--json"]
    assert options["timeout"] == 2
    assert options["env"] == {"HOME": "/Users/u", "CLAUDE_CONFIG_DIR": str(CONFIG)}


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (subprocess.TimeoutExpired("claude", 2), "claude agents --json did not answer"),
        (FileNotFoundError("no claude"), "claude agents --json did not answer"),
        ((1, "", "boom"), "claude agents --json failed: boom"),
        ((0, "not json", ""), "claude agents --json printed no JSON"),
        ((0, "{}", ""), "claude agents --json printed no list"),
    ],
    ids=["timeout", "missing", "exit-1", "not-json", "not-list"],
)
def test_should_raise_cf999_when_claude_agents_gives_no_list(answer, message):
    # Arrange
    target = ClaudeCliProcessApi(TOOLS, CONFIG, FakeRun(answer))

    # Act
    act = lambda: target.agents("2.1.308")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code == ErrorCode.UNKNOWN
    assert raised.value.message.startswith(message)


@pytest.mark.parametrize(("resumed", "flag"), [(False, "--session-id"), (True, "--resume")])
def test_should_build_the_same_flags_on_start_and_resume_when_the_launch_argv_is_built(resumed, flag):
    # Arrange
    target = ClaudeCliProcessApi(TOOLS, CONFIG, FakeRun((0, "", "")))
    launch = SessionLaunch(
        session_id="s-1",
        resumed=resumed,
        display_name="Nahida",
        settings=Path("/h/settings/po.json"),
        permission_mode="acceptEdits",
        profile=PROFILE,
        first_prompt="Load the factory-po skill and follow its boot read order.",
    )

    # Act
    result = target.launch_argv("2.1.308", launch)

    # Assert
    assert result == [
        "/Users/u/.celestia/tools/claude/2.1.308/claude",
        flag,
        "s-1",
        "--name",
        "Nahida",
        "--settings",
        "/h/settings/po.json",
        "--setting-sources",
        "project",
        "--strict-mcp-config",
        "--disallowedTools",
        "AskUserQuestion",
        "--permission-mode",
        "acceptEdits",
        "--model",
        "claude-opus-5-5",
        "--effort",
        "high",
        "--autocompact",
        "1000000",
        "Load the factory-po skill and follow its boot read order.",
    ]


def test_should_hold_no_add_dir_when_a_shared_agent_launches():
    # Arrange
    target = ClaudeCliProcessApi(TOOLS, CONFIG, FakeRun((0, "", "")))
    launch = SessionLaunch(
        session_id="s-1",
        resumed=False,
        display_name="Nahida",
        settings=Path("/h/settings/po.json"),
        permission_mode="acceptEdits",
        profile=PROFILE,
        first_prompt="Load the factory-po skill and follow its boot read order.",
    )

    # Act
    result = target.launch_argv("2.1.308", launch)

    # Assert
    assert "--add-dir" not in result


def test_should_disallow_ask_user_question_when_the_launch_argv_is_built():
    # Arrange
    target = ClaudeCliProcessApi(TOOLS, CONFIG, FakeRun((0, "", "")))
    launch = SessionLaunch(
        session_id="s-1",
        resumed=False,
        display_name="Nahida",
        settings=Path("/h/settings/po.json"),
        permission_mode="acceptEdits",
        profile=PROFILE,
        first_prompt="Load the factory-po skill and follow its boot read order.",
    )

    # Act
    result = target.launch_argv("2.1.308", launch)

    # Assert
    assert result[result.index("--disallowedTools") + 1] == "AskUserQuestion"
