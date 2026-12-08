import inspect
import io
import json
import os
import socket
import threading
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from celestia.apps import hook_app
from celestia.apps.hook_app import EXIT_USAGE, USAGE, main
from celestia.shared.api.impl.spool_file_api import SpoolFileApi
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.doorbell import line
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.utils.error_codes import ErrorCode

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
CWD = "/Users/u/.celestia/acme-shop/work/review-lead"
WRITE = {
    "session_id": SESSION,
    "cwd": CWD,
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": f"{CWD}/.github/workflows/ci.yml"},
}
SESSION_START = {
    "session_id": SESSION,
    "cwd": CWD,
    "hook_event_name": "SessionStart",
    "source": "startup",
}
ENVIRONMENT = {
    "FACTORY_AGENT_ID": "review-lead",
    "FACTORY_ROLE": "review-lead",
    "FACTORY_WORKTREE": CWD,
}
CONFIG = (
    'budget_usd_per_day = 25\nuser_priorities_path = "docs/priorities.md"\nfactory_wiki_path = "docs/wiki/"\n'
)
OK = {"status": "ok", "code": "CF000", "message": "Done", "data": {"recorded": 1}}


@contextmanager
def stub_runner(socket_path: Path, answer=None, answers=None):
    """Accepts calls on the home's socket and answers by method; records every call."""
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(socket_path))
    listener.listen(1)
    listener.settimeout(0.1)
    calls: list[dict] = []
    done = threading.Event()

    def serve():
        while not done.is_set():
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            with connection:
                data = b""
                while b"\n" not in data:
                    chunk = connection.recv(65536)
                    if not chunk:
                        break
                    data += chunk
                if not data:
                    continue
                request = json.loads(data.split(b"\n")[0])
                calls.append(request)
                reply = (answers or {}).get(request["method"], answer if answer is not None else OK)
                connection.sendall((json.dumps({"jsonrpc": "2.0", "id": 1, "result": reply}) + "\n").encode())

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield calls
    finally:
        done.set()
        thread.join(5)
        listener.close()


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """A Factory home with this Role's registry entry, and a config folder that names the two guard paths.

    The home is relative to the test's folder: macOS caps a socket path at 104 bytes.
    """
    monkeypatch.chdir(tmp_path)
    root = Path("h")
    (root / "registry").mkdir(parents=True)
    Path("config").mkdir()
    Path("config/factory.toml").write_text(CONFIG, encoding="utf-8")
    JsonRegistryRepository(root / "registry" / "sessions.json").save(
        make_session("review-lead", Role.REVIEW_LEAD, SESSION, os.getpid(), marker="n-1")
    )
    return root


@contextmanager
def _runner(socket_path: Path, answer, enabled: bool):
    if not enabled:
        yield []
        return
    with stub_runner(socket_path, answer) as calls:
        yield calls


def _main(event, hook_input, home, environment=None, answer=None, with_runner=True):
    """One hook process with a fake runner on its socket; returns the exit code, the stdout, the calls."""
    sink = io.StringIO()
    with _runner(home / "registry" / "runner.sock", answer, with_runner) as calls:
        exit_code = main(
            [event],
            {"FACTORY_HOME": str(home), **ENVIRONMENT, **(environment or {})},
            io.StringIO(json.dumps(hook_input)),
            sink,
            config_directory=home.parent / "config",
        )
    return exit_code, sink.getvalue(), calls


def _worktree(tmp_path, branch):
    worktree = tmp_path / "worktree"
    (worktree / ".git").mkdir(parents=True)
    (worktree / ".git" / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    return worktree


def test_should_allow_a_config_write_when_the_worktree_is_on_a_setup_branch(home, tmp_path):
    # Arrange
    worktree = _worktree(tmp_path, "setup/3-4-first-setup")
    hook_input = {
        **WRITE,
        "cwd": str(worktree),
        "tool_input": {"file_path": str(worktree / ".factory-runtime" / "config" / "factory.toml")},
    }
    environment = {"FACTORY_AGENT_ID": "dev-1", "FACTORY_ROLE": "dev", "FACTORY_WORKTREE": str(worktree)}

    # Act
    exit_code, stdout, calls = _main("pre-tool-use", hook_input, home, environment, with_runner=False)

    # Assert
    assert (exit_code, stdout, calls) == (0, "", [])


def test_should_deny_a_config_write_and_report_it_when_the_worktree_is_on_a_story_branch(home, tmp_path):
    # Arrange
    worktree = _worktree(tmp_path, "story/3-4-first-setup")
    hook_input = {
        **WRITE,
        "cwd": str(worktree),
        "tool_input": {"file_path": str(worktree / ".factory-runtime" / "config" / "factory.toml")},
    }
    environment = {"FACTORY_AGENT_ID": "dev-1", "FACTORY_ROLE": "dev", "FACTORY_WORKTREE": str(worktree)}

    # Act
    exit_code, stdout, _ = _main("pre-tool-use", hook_input, home, environment, with_runner=False)

    # Assert
    answer = json.loads(stdout)
    assert exit_code == 0
    assert answer["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert answer["hookSpecificOutput"]["permissionDecisionReason"].startswith("CF202 ")


def test_should_deny_a_protected_write_and_report_it_when_the_role_may_not_write_it(home):
    # Arrange
    event = "pre-tool-use"

    # Act
    exit_code, stdout, calls = _main(event, WRITE, home)

    # Assert
    answer = json.loads(stdout)
    assert exit_code == 0
    assert answer["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert answer["hookSpecificOutput"]["permissionDecisionReason"].startswith("CF202 ")
    [(call)] = calls
    assert (call["method"], call["params"]["rule"]) == ("hook.alert", "protected-path")


def test_should_write_nothing_and_report_nothing_when_the_write_stays_out_of_protected_paths(home):
    # Arrange
    hook_input = {**WRITE, "tool_input": {"file_path": f"{CWD}/src/auth/lock.py"}}

    # Act
    exit_code, stdout, calls = _main("pre-tool-use", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout, calls) == (0, "", [])


def test_should_keep_the_deny_answer_and_spool_the_alert_when_the_runner_is_down(home):
    # Arrange
    sink = io.StringIO()

    # Act
    exit_code = main(
        ["pre-tool-use"],
        {"FACTORY_HOME": str(home), **ENVIRONMENT},
        io.StringIO(json.dumps(WRITE)),
        sink,
        config_directory=home.parent / "config",
    )
    reports = SpoolFileApi(home / "spool" / "hooks.jsonl").drain()

    # Assert
    assert exit_code == 0
    assert json.loads(sink.getvalue())["hookSpecificOutput"]["permissionDecision"] == "deny"
    [(report)] = reports
    assert (report["method"], report["params"]["rule"]) == ("hook.alert", "protected-path")
    assert not FactoryHome(home).factory_root.exists()


def test_should_end_a_session_without_a_marker_when_session_start_runs(home):
    # Arrange
    environment = {"FACTORY_SETTINGS_MARKER": ""}

    # Act
    exit_code, stdout, _ = _main("session-start", SESSION_START, home, environment, with_runner=False)

    # Assert
    assert exit_code == 0
    assert json.loads(stdout) == {
        "continue": False,
        "stopReason": "CF207 This process is not inside a session the Factory runner started",
    }


def test_should_answer_the_bell_watch_path_when_the_marker_matches_the_registry(home):
    # Arrange
    environment = {"FACTORY_SETTINGS_MARKER": "n-1"}

    # Act
    exit_code, stdout, _ = _main("session-start", SESSION_START, home, environment, with_runner=False)

    # Assert
    assert exit_code == 0
    assert json.loads(stdout) == {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "watchPaths": ["h/registry/doorbell/review-lead.bell"],
        }
    }


def test_should_report_the_socket_and_the_marker_when_the_runner_answers_session_start(home):
    # Arrange
    environment = {
        "FACTORY_SETTINGS_MARKER": "n-1",
        "CLAUDE_CODE_MESSAGING_SOCKET": "/private/tmp/claude-501/msg-48211.sock",
    }

    # Act
    exit_code, stdout, calls = _main("session-start", SESSION_START, home, environment)

    # Assert
    assert exit_code == 0
    [(method, params)] = [(call["method"], call["params"]) for call in calls]
    assert method == "hook.session-start"
    assert params == {
        "session_id": SESSION,
        "pid": os.getpid(),
        "source": "startup",
        "marker": "n-1",
        "messaging_socket": "/private/tmp/claude-501/msg-48211.sock",
        "cwd": CWD,
    }
    assert json.loads(stdout)["hookSpecificOutput"]["hookEventName"] == "SessionStart"


def test_should_end_the_session_when_the_runner_refuses_the_session_start(home):
    # Arrange
    environment = {"FACTORY_SETTINGS_MARKER": "n-1"}
    refused = {"status": "refused", "code": "CF207", "message": "not a Factory session"}

    # Act
    exit_code, stdout, _ = _main("session-start", SESSION_START, home, environment, answer=refused)

    # Assert
    assert exit_code == 0
    assert json.loads(stdout)["continue"] is False


def test_should_answer_the_bell_watch_path_when_the_cwd_changes(home):
    # Arrange
    hook_input = {**SESSION_START, "cwd": f"{CWD}/src", "hook_event_name": "CwdChanged"}

    # Act
    exit_code, stdout, _ = _main("cwd-changed", hook_input, home, with_runner=False)

    # Assert
    assert exit_code == 0
    assert json.loads(stdout) == {
        "hookSpecificOutput": {
            "hookEventName": "CwdChanged",
            "watchPaths": ["h/registry/doorbell/review-lead.bell"],
        }
    }


def test_should_write_nothing_when_the_cwd_change_names_an_unknown_session(home):
    # Arrange
    hook_input = {"session_id": "unknown", "cwd": CWD, "hook_event_name": "CwdChanged"}

    # Act
    exit_code, stdout, _ = _main("cwd-changed", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout) == (0, "")


def test_should_write_nothing_when_a_report_hook_cannot_build_its_home(home):
    # Arrange
    hook_input = {"session_id": SESSION, "cwd": CWD, "hook_event_name": "CwdChanged"}

    # Act
    exit_code, stdout, _ = _main("cwd-changed", hook_input, home, {"FACTORY_HOME": ""}, with_runner=False)

    # Assert
    assert (exit_code, stdout) == (0, "")


def test_should_ring_the_doorbell_when_the_bell_holds_a_doorbell_line(home, capsys):
    # Arrange
    bell = home / "registry" / "doorbell" / "review-lead.bell"
    bell.parent.mkdir(parents=True)
    bell.write_text(line("w-1") + "\n")
    hook_input = {**SESSION_START, "hook_event_name": "FileChanged", "file_path": str(bell)}

    # Act
    exit_code, stdout, _ = _main("file-changed", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout) == (2, "")
    assert capsys.readouterr().err == line("w-1") + "\n"


def test_should_stay_silent_when_the_bell_holds_other_text(home, capsys):
    # Arrange
    bell = home / "registry" / "doorbell" / "review-lead.bell"
    bell.parent.mkdir(parents=True)
    bell.write_text("not a doorbell\n")
    hook_input = {**SESSION_START, "hook_event_name": "FileChanged", "file_path": str(bell)}

    # Act
    exit_code, stdout, _ = _main("file-changed", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout, capsys.readouterr().err) == (0, "", "")


def test_should_deny_when_the_launch_environment_has_no_factory_home(home):
    # Arrange
    environment = {"FACTORY_HOME": ""}

    # Act
    exit_code, stdout, calls = _main("pre-tool-use", WRITE, home, environment, with_runner=False)

    # Assert
    assert exit_code == 0
    assert json.loads(stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert calls == []


def test_should_allow_a_session_outside_a_factory_worktree_when_the_project_guard_runs(home, tmp_path):
    # Arrange
    hook_input = {**SESSION_START, "cwd": str(tmp_path)}
    sink = io.StringIO()

    # Act
    exit_code = main(
        ["guard-session-start"],
        {"FACTORY_HOME": "", **ENVIRONMENT, "FACTORY_SETTINGS_MARKER": ""},
        io.StringIO(json.dumps(hook_input)),
        sink,
    )

    # Assert
    assert (exit_code, sink.getvalue()) == (0, "")


def test_should_end_a_factory_worktree_session_without_a_marker_when_the_project_guard_runs(
    home, tmp_path, monkeypatch
):
    # Arrange
    celestia_root = tmp_path / ".celestia"
    cwd = str(celestia_root / "acme-shop" / "work" / "po")
    assert hook_app.CELESTIA_ROOT == Path.home() / ".celestia"
    monkeypatch.setattr(hook_app, "CELESTIA_ROOT", celestia_root)
    sink = io.StringIO()

    # Act
    exit_code = main(
        ["guard-session-start"],
        {},
        io.StringIO(json.dumps({**SESSION_START, "cwd": cwd})),
        sink,
    )

    # Assert
    assert exit_code == 0
    assert json.loads(sink.getvalue())["continue"] is False


def test_should_print_the_usage_and_exit_1_when_the_event_is_unknown(capsys):
    # Arrange
    target = main

    # Act
    exit_code = target(["explode"], {}, io.StringIO("{}"), io.StringIO())

    # Assert
    assert exit_code == EXIT_USAGE
    assert capsys.readouterr().err.strip() == USAGE


def test_should_read_the_config_from_the_folder_the_runner_loads_when_no_folder_is_passed():
    # Arrange
    target = main

    # Act
    default = inspect.signature(target).parameters["config_directory"].default

    # Assert
    assert default == hook_app.RUNTIME / "config"


def test_should_wait_two_seconds_for_the_runner_when_a_hook_reports_an_alert(home, monkeypatch):
    # Arrange
    recorded = {}

    class RecordingRunner:
        def __init__(self, socket_path, answer_timeout=None):
            recorded["socket"] = socket_path
            recorded["answer_timeout"] = answer_timeout

        def call(self, method, params):
            recorded["method"] = method
            return {"status": "ok", "code": "CF000"}

    monkeypatch.setattr(hook_app, "RunnerRpcApi", RecordingRunner)

    # Act
    exit_code, stdout, _ = _main("pre-tool-use", WRITE, home, with_runner=False)

    # Assert
    assert exit_code == 0
    assert json.loads(stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert recorded["answer_timeout"] == timedelta(seconds=2)
    assert recorded["socket"] == home / "registry" / "runner.sock"
    assert recorded["method"] == "hook.alert"


def test_should_answer_the_session_refusal_when_the_input_has_no_session_id(home):
    # Arrange
    sink = io.StringIO()

    # Act
    exit_code = main(
        ["session-start"],
        {"FACTORY_HOME": str(home), **ENVIRONMENT, "FACTORY_SETTINGS_MARKER": "n-1"},
        io.StringIO("{}"),
        sink,
        config_directory=home.parent / "config",
    )

    # Assert
    assert exit_code == 0
    assert json.loads(sink.getvalue()) == {
        "continue": False,
        "stopReason": "CF207 This process is not inside a session the Factory runner started",
    }


def test_should_ask_the_runner_to_read_the_build_result_when_the_dev_agent_pane_stops(home):
    # Arrange
    hook_input = {"session_id": SESSION, "hook_event_name": "Stop"}
    environment = {"FACTORY_AGENT_ID": "lab-1-dev", "FACTORY_ROLE": "dev"}

    # Act
    exit_code, stdout, calls = _main("stop", hook_input, home, environment)

    # Assert
    methods = [call["method"] for call in calls]
    assert (exit_code, stdout) == (0, "")
    assert methods == ["hook.turn-check", "hook.stop"]
    assert calls[1]["params"] == {"session_id": SESSION}


def test_should_check_the_turn_with_the_four_fields_when_a_shared_agents_pane_stops(home):
    # Arrange
    hook_input = {
        "session_id": SESSION,
        "hook_event_name": "Stop",
        "stop_hook_active": False,
        "last_assistant_message": "I moved the run on.",
        "background_tasks": [{"id": "task-1"}],
    }

    # Act
    exit_code, stdout, calls = _main("stop", hook_input, home, environment=ENVIRONMENT)

    # Assert
    assert (exit_code, stdout) == (0, "")
    assert [call["method"] for call in calls] == ["hook.turn-check"]
    assert calls[0]["params"] == {
        "session_id": SESSION,
        "stop_hook_active": False,
        "last_assistant_message": "I moved the run on.",
        "background_tasks": 1,
    }


def test_should_stay_silent_and_report_nothing_when_a_shared_agents_pane_stops(home):
    # Arrange
    hook_input = {"session_id": SESSION, "hook_event_name": "Stop"}

    # Act
    exit_code, stdout, calls = _main("stop", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout, calls) == (0, "", [])


def test_should_stay_silent_when_the_runner_is_down_for_a_stop(home):
    # Arrange
    hook_input = {"session_id": SESSION, "hook_event_name": "Stop"}
    environment = {"FACTORY_AGENT_ID": "lab-1-dev", "FACTORY_ROLE": "dev"}

    # Act
    exit_code, stdout, _ = _main("stop", hook_input, home, environment, with_runner=False)

    # Assert
    assert (exit_code, stdout) == (0, "")


def test_should_report_the_compaction_and_stay_silent_when_the_pre_compact_fires(home):
    # Arrange
    hook_input = {"session_id": SESSION, "hook_event_name": "PreCompact", "trigger": "manual"}

    # Act
    exit_code, stdout, calls = _main("pre-compact", hook_input, home)

    # Assert
    assert (exit_code, stdout) == (0, "")
    [(method, params)] = [(call["method"], call["params"]) for call in calls]
    assert (method, params) == ("hook.pre-compact", {"session_id": SESSION, "trigger": "manual"})


def test_should_stay_silent_when_the_runner_is_down_for_a_compaction(home):
    # Arrange
    hook_input = {"session_id": SESSION, "hook_event_name": "PreCompact", "trigger": "auto"}

    # Act
    exit_code, stdout, _ = _main("pre-compact", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout) == (0, "")


def test_should_report_a_delivered_send_message_and_stay_silent_when_the_post_tool_use_fires(home):
    # Arrange
    hook_input = {
        "session_id": SESSION,
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": "Neuvillette", "message": "PR 42 is ready"},
    }

    # Act
    exit_code, stdout, calls = _main("post-tool-use", hook_input, home)

    # Assert
    assert (exit_code, stdout) == (0, "")
    [(method, params)] = [(call["method"], call["params"]) for call in calls]
    assert (method, params) == (
        "hook.message-sent",
        {"session_id": SESSION, "to": "Neuvillette", "text": "PR 42 is ready"},
    )


def test_should_report_nothing_when_another_tool_finishes(home):
    # Arrange
    hook_input = {
        "session_id": SESSION,
        "hook_event_name": "PostToolUse",
        "tool_name": "Read",
        "tool_input": {"file_path": "README.md"},
    }

    # Act
    exit_code, stdout, calls = _main("post-tool-use", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout) == (0, "")
    assert calls == []


def _due_state(home):
    """The runner's compaction state for this session, one checkpoint short (D23)."""
    JsonCompactionStateRepository(home / "meter").save(
        CompactionState(
            session_id=SESSION,
            phase=CompactionPhase.NORMAL,
            checkpoint_due=True,
            written_at=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
            context_pct=91.4,
        )
    )


def test_should_add_the_checkpoint_note_when_the_state_says_one_is_due(home):
    # Arrange
    _due_state(home)
    hook_input = {
        "session_id": SESSION,
        "hook_event_name": "PostToolUse",
        "tool_name": "Read",
        "tool_input": {"file_path": "README.md"},
    }

    # Act
    exit_code, stdout, calls = _main("post-tool-use", hook_input, home, with_runner=False)

    # Assert
    assert exit_code == 0
    assert json.loads(stdout) == {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": (
                "Context is at 91 % of its compaction point and no state checkpoint exists yet. "
                "The checkpoint command is celestia handover write --scope checkpoint."
            ),
        }
    }
    assert calls == []


def test_should_report_the_message_and_add_the_note_when_both_belong_to_one_tool_call(home):
    # Arrange
    _due_state(home)
    hook_input = {
        "session_id": SESSION,
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": "Neuvillette", "message": "PR 42 is ready"},
    }

    # Act
    exit_code, stdout, calls = _main("post-tool-use", hook_input, home)

    # Assert
    assert exit_code == 0
    assert "additionalContext" in json.loads(stdout)["hookSpecificOutput"]
    assert [call["method"] for call in calls] == ["hook.message-sent"]


def test_should_answer_nothing_when_no_checkpoint_is_due(home):
    # Arrange
    hook_input = {
        "session_id": SESSION,
        "hook_event_name": "PostToolUse",
        "tool_name": "Read",
        "tool_input": {"file_path": "README.md"},
    }

    # Act
    exit_code, stdout, _ = _main("post-tool-use", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, stdout) == (0, "")


def test_should_route_permission_request_to_the_guarding_controller(home):
    # Arrange
    hook_input = {
        "session_id": SESSION,
        "cwd": CWD,
        "hook_event_name": "PermissionRequest",
        "tool_name": "Write",
        "tool_input": {"file_path": f"{CWD}/src/auth/lock.py"},
    }

    # Act
    exit_code, stdout, calls = _main("permission-request", hook_input, home, with_runner=False)

    # Assert
    assert (exit_code, calls) == (0, [])
    assert json.loads(stdout) == {
        "hookSpecificOutput": {
            "hookEventName": "PermissionRequest",
            "decision": {"behavior": "allow"},
        }
    }


def test_should_deny_with_cf209_when_a_permission_request_input_is_unparsable(home):
    # Arrange
    sink = io.StringIO()
    target = main

    # Act
    exit_code = target(
        ["permission-request"],
        {"FACTORY_HOME": str(home), **ENVIRONMENT},
        io.StringIO("{"),
        sink,
        config_directory=home.parent / "config",
    )

    # Assert
    assert exit_code == 0
    answer = json.loads(sink.getvalue())
    assert answer["hookSpecificOutput"]["decision"] == {
        "behavior": "deny",
        "message": f"CF209 {ErrorCode.GUARD_UNPARSEABLE.message}",
    }
    assert "continue" not in answer
