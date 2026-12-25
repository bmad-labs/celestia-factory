import errno
from pathlib import Path

import pytest

from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.usecases.check_tool_use_usecase import CheckToolUseUseCase
from celestia.modules.guarding.usecases.fakes import RUNNER_DOWN, FakeRunner, FakeSpool
from celestia.modules.guarding.write_guard import WriteGuard
from celestia.shared.domain.rules.render_settings import render_settings
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

WORKTREE = "/Users/u/.celestia/acme-shop/work/review-lead"
HOME = "/Users/u/.celestia/acme-shop"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
ENVIRONMENT = {
    "FACTORY_AGENT_ID": "review-lead",
    "FACTORY_ROLE": "review-lead",
    "FACTORY_HOME": HOME,
    "FACTORY_WORKTREE": WORKTREE,
}
PATHS = GuardPaths("docs/priorities.md", "docs/wiki/")
WIKI = WORKTREE + "/docs/wiki/index.md"
SCRATCHPAD_ROOT = Path("/private/tmp/claude-501")
SCRATCHPAD_SLUG = "-Users-u--celestia-acme-shop-work-review-lead"
SCRATCHPAD = SCRATCHPAD_ROOT / SCRATCHPAD_SLUG / SESSION / "scratchpad" / "report.md"


def _input(tool_name, tool_input, cwd=WORKTREE):
    return {
        "session_id": SESSION,
        "cwd": cwd,
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": tool_input,
    }


def _use_case(runner=None, spool=None, paths=PATHS, branch="", scratchpad_root=SCRATCHPAD_ROOT):
    guard = WriteGuard(
        runner or FakeRunner(),
        spool or FakeSpool(),
        paths,
        new_request_id=lambda: "a" * 32,
        branch_of=lambda _worktree: branch,
        scratchpad_root=scratchpad_root,
    )
    return CheckToolUseUseCase(guard)


def test_should_deny_cf208_and_report_nothing_when_the_agent_asks_the_user_a_question():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    question = _input(
        "AskUserQuestion",
        {"questions": [{"question": "Which unit first?", "header": "Split", "multiSelect": False}]},
    )

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(question, ENVIRONMENT))

    # Assert
    assert decision.exit_code == 0
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF208 {ErrorCode.PANE_QUESTION_DENIED.message}",
        }
    }
    assert (runner.calls, spool.reports) == ([], [])


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Write", {"file_path": WORKTREE + "/src/auth/lock.py"}),
        ("Edit", {"file_path": WORKTREE + "/docs/README.md"}),
        ("Read", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}),
        ("Bash", {"command": "gh pr view 42"}),
        ("Bash", {"command": "git status"}),
        ("Bash", {"command": ""}),
    ],
)
def test_should_allow_the_call_when_it_writes_no_protected_path_and_no_github(tool_name, tool_input):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT))

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)
    assert runner.calls == []


@pytest.mark.parametrize(
    ("tool_name", "tool_input", "path"),
    [
        (
            "Write",
            {"file_path": WORKTREE + "/.github/workflows/ci.yml"},
            WORKTREE + "/.github/workflows/ci.yml",
        ),
        (
            "Edit",
            {"file_path": WORKTREE + "/.ai-aftifacts/planning-artifacts/intent/i.md"},
            WORKTREE + "/.ai-aftifacts/planning-artifacts/intent/i.md",
        ),
        (
            "MultiEdit",
            {"file_path": WORKTREE + "/.claude/settings.json"},
            WORKTREE + "/.claude/settings.json",
        ),
        (
            "NotebookEdit",
            {"notebook_path": WORKTREE + "/.factory-runtime/x.ipynb"},
            WORKTREE + "/.factory-runtime/x.ipynb",
        ),
        (
            "Write",
            {"path": WORKTREE + "/_bmad/custom/bmad-build-auto.toml"},
            WORKTREE + "/_bmad/custom/bmad-build-auto.toml",
        ),
        ("Write", {"file_path": WIKI}, WIKI),
        ("Write", {"file_path": WORKTREE + "/docs/priorities.md"}, WORKTREE + "/docs/priorities.md"),
    ],
)
def test_should_deny_the_call_and_report_it_when_the_write_is_outside_the_role_row(
    tool_name, tool_input, path
):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT))

    # Assert
    assert decision.exit_code == 0
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF202 {ErrorCode.PROTECTED_PATH.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"]) == ("hook.alert", "protected-path")
    assert (params["agent_id"], params["session_id"], params["tool"], params["target"]) == (
        "review-lead",
        SESSION,
        tool_name,
        path,
    )


@pytest.mark.parametrize(
    ("role", "path"),
    [
        ("po", ".ai-aftifacts/planning-artifacts/epics.md"),
        ("po", ".ai-aftifacts/planning-artifacts/intent/i.md"),
        ("architect", ".ai-aftifacts/planning-artifacts/architecture/a.md"),
        ("operations-director", ".github/workflows/ci.yml"),
        ("dev", "src/auth/lock.py"),
    ],
)
def test_should_allow_a_protected_path_inside_the_role_row_when_it_is_written(role, path):
    # Arrange
    worktree = f"/Users/u/.celestia/acme-shop/work/{role}"
    environment = {
        **ENVIRONMENT,
        "FACTORY_ROLE": role,
        "FACTORY_AGENT_ID": role,
        "FACTORY_WORKTREE": worktree,
    }
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/{path}"}, worktree), environment
        )
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


HOLDOUT = "/Users/u/.celestia/acme-shop/work/review-lead/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"


@pytest.mark.parametrize(
    ("tool_name", "tool_input", "target"),
    [
        ("Read", {"file_path": HOLDOUT}, HOLDOUT),
        ("Grep", {"pattern": "login lockout", "path": HOLDOUT}, HOLDOUT),
        ("Glob", {"pattern": "holdouts/*.md"}, "holdouts/*.md"),
        ("Bash", {"command": f"cat {HOLDOUT}"}, "cat"),
        ("Bash", {"command": "grep -rn lockout holdouts/"}, "grep"),
    ],
)
def test_should_deny_the_call_and_report_the_target_when_a_holdout_is_named(tool_name, tool_input, target):
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT)
    )

    # Assert
    assert decision.exit_code == 0
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF203 {ErrorCode.HOLDOUT_READ_DENIED.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["tool"], params["target"]) == (
        "hook.alert",
        "holdout-read",
        tool_name,
        target,
    )


def test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_when_the_pathspec_is_a_negation():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)
    command = "git diff -- ':!.ai-aftifacts/planning-artifacts/holdouts/**'"

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_when_the_pathspec_is_the_exclude_magic():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)
    command = "git status -- ':(exclude).ai-aftifacts/planning-artifacts/holdouts/**'"

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_when_the_magic_is_combined():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)
    command = "git diff -- ':(exclude,glob).ai-aftifacts/planning-artifacts/holdouts/**'"

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_with_the_caret_magic():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)
    command = "git diff -- ':^.ai-aftifacts/planning-artifacts/holdouts/**'"

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_inside_a_nested_shell():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)
    command = "bash -c \"git diff -- ':!.ai-aftifacts/planning-artifacts/holdouts/**'\""

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_deny_a_bash_command_that_names_an_exclude_attribute():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)
    command = "git diff -- ':(attr:exclude).ai-aftifacts/planning-artifacts/holdouts/**'"

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecision"] == "deny"
    [(method, params)] = runner.calls
    assert (method, params["rule"]) == ("hook.alert", "holdout-read")


def test_should_still_deny_a_bash_command_that_reads_the_holdouts_beside_an_exclude_pathspec():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)
    command = "cat .ai-aftifacts/planning-artifacts/holdouts/HS-07.md ':!holdouts/HS-07.md'"

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecision"] == "deny"
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["target"]) == ("hook.alert", "holdout-read", "cat")


@pytest.mark.parametrize(
    ("tool_name", "tool_input", "target"),
    [
        ("Grep", {"pattern": "login"}, "."),
        ("Grep", {"pattern": "login", "path": "."}, "."),
        ("Grep", {"pattern": "login", "path": WORKTREE}, WORKTREE),
        ("Glob", {"pattern": "holdouts/*.md", "path": f"{WORKTREE}/src"}, "holdouts/*.md"),
    ],
)
def test_should_deny_a_scan_that_can_reach_the_holdouts(tool_name, tool_input, target):
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT)
    )

    # Assert
    assert decision.exit_code == 0
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF203 {ErrorCode.HOLDOUT_READ_DENIED.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["tool"], params["target"]) == (
        "hook.alert",
        "holdout-read",
        tool_name,
        target,
    )


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Grep", {"pattern": "login", "path": f"{WORKTREE}/src"}),
        ("Glob", {"pattern": "**/holdouts/*", "path": f"{WORKTREE}/src"}),
    ],
)
def test_should_allow_a_scan_below_the_worktree_root_when_it_names_no_real_holdout(tool_name, tool_input):
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Grep", {"pattern": "login", "path": "."}),
        ("Grep", {"pattern": "login"}),
        ("Glob", {"pattern": "*.py", "path": f"{WORKTREE}/src"}),
    ],
)
def test_should_allow_a_scan_of_the_subdirectory_when_the_hook_cwd_is_that_subdirectory(
    tool_name, tool_input
):
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input, f"{WORKTREE}/src"), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_deny_cf203_when_a_scan_below_the_launch_worktree_can_reach_the_holdouts():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    # The cwd is above the worktree; the launch env names the worktree the scan points into.
    hook_input = _input("Grep", {"pattern": "login", "path": "review-lead"}, f"{HOME}/work")

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(hook_input, ENVIRONMENT))

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF203 {ErrorCode.HOLDOUT_READ_DENIED.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["target"]) == ("hook.alert", "holdout-read", "review-lead")


@pytest.mark.parametrize(
    ("tool_name", "tool_input", "target"),
    [
        ("Grep", {"pattern": "login", "path": ".."}, ".."),
        ("Glob", {"pattern": "*.md", "path": WORKTREE}, WORKTREE),
        ("Grep", {"pattern": "login", "path": f"{WORKTREE}/.ai-aftifacts"}, f"{WORKTREE}/.ai-aftifacts"),
        ("Grep", {"pattern": "login", "path": f"{WORKTREE}/src/.."}, f"{WORKTREE}/src/.."),
    ],
)
def test_should_deny_a_scan_from_a_subdirectory_when_it_reaches_the_worktree_root(
    tool_name, tool_input, target
):
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input, f"{WORKTREE}/src"), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF203 {ErrorCode.HOLDOUT_READ_DENIED.message}",
        }
    }
    [(_, params)] = runner.calls
    assert (params["rule"], params["target"]) == ("holdout-read", target)


def test_should_deny_a_scan_when_its_path_resolve_hits_a_symlink_loop(tmp_path, monkeypatch):
    # Arrange
    home = tmp_path / "home"
    worktree = home / "work" / "review-lead"
    worktree.mkdir(parents=True)
    loop = worktree / "loop"
    loop.symlink_to(loop)
    original = Path.resolve

    def resolve(path, strict=False):
        if path == loop:
            raise OSError(errno.ELOOP, "Too many levels of symbolic links", str(path))
        return original(path, strict=strict)

    monkeypatch.setattr(Path, "resolve", resolve)
    environment = {**ENVIRONMENT, "FACTORY_HOME": str(home), "FACTORY_WORKTREE": str(worktree)}
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Grep", {"pattern": "login", "path": str(loop)}, str(worktree)), environment
        )
    )

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF203 {ErrorCode.HOLDOUT_READ_DENIED.message}",
        }
    }
    [(_, params)] = runner.calls
    assert (params["rule"], params["target"]) == ("holdout-read", str(loop))


def test_should_allow_the_call_when_only_the_description_names_a_holdout():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Bash", {"command": "ls", "description": f"read {HOLDOUT}"}), ENVIRONMENT
        )
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Read", {"file_path": HOLDOUT}),
        ("Grep", {"pattern": "holdouts/"}),
        ("Bash", {"command": f"cat {HOLDOUT}"}),
    ],
)
def test_should_allow_the_same_calls_when_the_app_validator_makes_them(tool_name, tool_input):
    # Arrange
    environment = {
        "FACTORY_AGENT_ID": "lab-1-validator",
        "FACTORY_ROLE": "validator",
        "FACTORY_HOME": HOME,
        "FACTORY_WORKTREE": WORKTREE,
    }
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), environment)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_answer_cf202_not_cf203_when_a_write_tool_names_a_holdout():
    # Arrange
    runner = FakeRunner()
    target_use_case = _use_case(runner)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": HOLDOUT}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"] == (
        f"CF202 {ErrorCode.PROTECTED_PATH.message}"
    )
    assert [params["rule"] for _, params in runner.calls] == ["protected-path"]


@pytest.mark.parametrize("command", ["gh pr merge 42 --squash", "gh api -X POST repos/o/r/issues"])
def test_should_deny_the_bash_call_and_report_it_when_it_writes_to_github(command):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF204 {ErrorCode.GH_WRITE_DENIED.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["tool"], params["target"]) == (
        "hook.alert",
        "gh-write",
        "Bash",
        "gh",
    )


def test_should_allow_the_write_when_its_heredoc_body_holds_an_apostrophe():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    command = "celestia wiki write <<'MD'\nThe User's board is missing.\nMD"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls, spool.reports) == (0, None, [], [])


def test_should_refuse_cf209_and_write_no_alert_when_the_guard_cannot_parse_the_command():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    command = 'echo "unclosed'

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert decision.exit_code == 0
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF209 {ErrorCode.GUARD_UNPARSEABLE.message}",
        }
    }
    assert (runner.calls, spool.reports) == ([], [])


@pytest.mark.parametrize("command", ["gh run list", "gh run view 12"])
def test_should_allow_gh_run_reads_when_the_command_names_them(command):
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls, spool.reports) == (0, None, [], [])


def test_should_deny_a_gh_run_cancel_when_the_command_writes():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": "gh run cancel 12"}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"] == (
        f"CF204 {ErrorCode.GH_WRITE_DENIED.message}"
    )
    assert [params["rule"] for _, params in runner.calls] == ["gh-write"]


def test_should_name_the_worktree_when_a_write_falls_outside_it():
    # Arrange
    worktree = "/Users/u/.celestia/acme-shop/work/po"
    environment = {
        **ENVIRONMENT,
        "FACTORY_AGENT_ID": "po",
        "FACTORY_ROLE": "po",
        "FACTORY_WORKTREE": worktree,
    }
    runner = FakeRunner()
    target = _use_case(runner)
    written = "/Users/u/.celestia/acme-shop/work/review-lead/epics.md"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": written}, worktree), environment)
    )

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF210 {ErrorCode.OUTSIDE_WORKTREE.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["target"]) == ("hook.alert", "protected-path", written)


def test_should_keep_the_protected_message_when_the_path_is_inside():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}), ENVIRONMENT
        )
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"] == (
        f"CF202 {ErrorCode.PROTECTED_PATH.message}"
    )


def test_should_allow_a_bash_command_when_its_c_quoted_word_holds_the_heredoc_opener():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    command = 'grep -n "<<EOF" design.md'

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls, spool.reports) == (0, None, [], [])


def test_should_allow_a_bash_command_when_only_a_quoted_heredoc_marker_is_named():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    command = "grep -n '<<' design.md"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls, spool.reports) == (0, None, [], [])


def test_should_deny_a_gh_write_when_it_runs_on_a_later_line():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    command = "git status\ngh pr merge 42"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"] == (
        f"CF204 {ErrorCode.GH_WRITE_DENIED.message}"
    )
    assert [params["rule"] for _, params in runner.calls] == ["gh-write"]


def test_should_refuse_cf210_when_a_relative_path_walks_out_of_the_worktree():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": "../po/epics.md"}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"] == (
        f"CF210 {ErrorCode.OUTSIDE_WORKTREE.message}"
    )


def test_should_allow_a_relative_path_when_it_stays_inside_the_worktree():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": "src/a.py"}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_allow_a_write_when_the_cwd_is_a_subdirectory_of_the_worktree():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    subdirectory = f"{WORKTREE}/src"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": "../docs/README.md"}, subdirectory), ENVIRONMENT
        )
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_raise_no_alert_when_a_session_writes_its_scratchpad():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner, scratchpad_root=SCRATCHPAD_ROOT)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": str(SCRATCHPAD)}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


def test_should_refuse_cf210_when_a_path_only_looks_like_a_scratchpad():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner, scratchpad_root=SCRATCHPAD_ROOT)
    lookalike = str(SCRATCHPAD).replace("/scratchpad/", "/scratchpadoops/")

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": lookalike}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"] == (
        f"CF210 {ErrorCode.OUTSIDE_WORKTREE.message}"
    )
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["target"]) == ("hook.alert", "protected-path", lookalike)


def test_should_keep_the_deny_and_spool_the_alert_when_a_holdout_read_meets_a_down_runner():
    # Arrange
    spool = FakeSpool()
    target_use_case = _use_case(FakeRunner(error=RUNNER_DOWN), spool)

    # Act
    decision = target_use_case.execute(
        CheckToolUseRequest.from_hook_input(_input("Read", {"file_path": HOLDOUT}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert [report["params"]["rule"] for report in spool.reports] == ["holdout-read"]


def test_should_spool_the_alert_when_the_runner_does_not_answer():
    # Arrange
    spool = FakeSpool()
    target = _use_case(FakeRunner(error=RUNNER_DOWN), spool)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}), ENVIRONMENT
        )
    )

    # Assert
    assert decision.stdout is not None
    assert decision.stdout["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert [report["method"] for report in spool.reports] == ["hook.alert"]
    assert spool.reports[0]["params"]["rule"] == "protected-path"
    assert spool.reports[0]["params"]["request_id"] == "a" * 32


def test_should_spool_the_alert_when_the_runner_answers_without_a_record():
    # Arrange
    spool = FakeSpool()
    target = _use_case(FakeRunner({"status": "failed", "code": "CF301"}), spool)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}), ENVIRONMENT
        )
    )

    # Assert
    assert decision.stdout is not None
    assert len(spool.reports) == 1


def test_should_keep_the_deny_answer_when_the_spool_also_fails():
    # Arrange
    target = _use_case(FakeRunner(error=RUNNER_DOWN), FakeSpool(error=OSError("no disk")))

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}), ENVIRONMENT
        )
    )

    # Assert
    assert decision.stdout is not None
    assert decision.stdout["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_should_cut_a_long_target_when_the_alert_is_reported():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    long_path = WORKTREE + "/.github/workflows/" + "x" * 400 + ".yml"

    # Act
    target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": long_path}), ENVIRONMENT)
    )

    # Assert
    assert len(runner.calls[0][1]["target"]) == 300


@pytest.mark.parametrize(
    "tool_input",
    [{}, {"file_path": ""}, {"file_path": "   "}],
    ids=["no-path", "empty-path", "blank-path"],
)
def test_should_deny_cf209_when_a_write_tool_names_no_usable_path(tool_input):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input("Write", tool_input), ENVIRONMENT))

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF209 {ErrorCode.GUARD_UNPARSEABLE.message}",
        }
    }
    assert runner.calls == []


@pytest.mark.parametrize(
    ("environment", "reason"),
    [
        ({}, "FACTORY_AGENT_ID"),
        ({"FACTORY_AGENT_ID": "review-lead"}, "FACTORY_ROLE"),
        ({"FACTORY_AGENT_ID": "x", "FACTORY_ROLE": "wizard"}, "not a Factory Role"),
    ],
)
def test_should_refuse_the_call_when_the_launch_environment_lacks_an_identity(environment, reason):
    # Arrange
    request_input = _input("Bash", {"command": "git status"})

    # Act
    act = lambda: CheckToolUseRequest.from_hook_input(request_input, environment)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert reason in str(raised.value)


def test_should_keep_the_worktree_of_a_lab_agent_when_its_role_is_dev():
    # Arrange
    worktree = "/Users/u/.celestia/acme-shop/work/lab-1/story-1-2"
    environment = {
        "FACTORY_AGENT_ID": "lab-1-dev",
        "FACTORY_ROLE": "dev",
        "FACTORY_HOME": HOME,
        "FACTORY_WORKTREE": worktree,
    }
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    allowed = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/src/a.py"}, worktree), environment
        )
    )
    denied = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/.github/workflows/ci.yml"}, worktree), environment
        )
    )

    # Assert
    assert (allowed.stdout, denied.stdout is not None) == (None, True)


@pytest.mark.parametrize(
    ("worktree", "path"),
    [
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            ".ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-password-reset.1",
            ".ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md",
        ),
        ("/Users/u/.celestia/acme-shop/work/lab-1/story-4-4", "src/auth/lock.py"),
    ],
)
def test_should_allow_the_write_when_a_lab_dev_writes_its_own_storys_spec(worktree, path):
    # Arrange
    environment = {
        "FACTORY_AGENT_ID": "lab-1-dev",
        "FACTORY_ROLE": "dev",
        "FACTORY_HOME": HOME,
        "FACTORY_WORKTREE": worktree,
    }
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/{path}"}, worktree), environment
        )
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


@pytest.mark.parametrize(
    ("worktree", "role", "path"),
    [
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/implementation-artifacts/epic-4-context.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/implementation-artifacts/spec-4-3-claim-the-next-ready-story.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/validator",
            "validator",
            ".ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/planning-artifacts/epics.md",
        ),
    ],
)
def test_should_deny_the_write_and_report_it_when_a_lab_role_writes_another_storys_file(worktree, role, path):
    # Arrange
    environment = {
        "FACTORY_AGENT_ID": f"lab-1-{role}",
        "FACTORY_ROLE": role,
        "FACTORY_HOME": HOME,
        "FACTORY_WORKTREE": worktree,
    }
    runner = FakeRunner()
    target = _use_case(runner)
    written = f"{worktree}/{path}"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": written}, worktree), environment)
    )

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF202 {ErrorCode.PROTECTED_PATH.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["target"]) == ("hook.alert", "protected-path", written)


@pytest.mark.parametrize(
    ("branch", "expected"),
    [
        ("setup/ci-workflow", None),
        ("story/3-4-setup-stories-first", f"CF202 {ErrorCode.PROTECTED_PATH.message}"),
        ("", f"CF202 {ErrorCode.PROTECTED_PATH.message}"),
    ],
)
def test_should_read_the_ad23_row_of_the_branch_when_a_setup_path_is_written(branch, expected):
    # Arrange
    worktree = "/Users/u/.celestia/acme-shop/work/lab-1/story-3-4"
    environment = {
        "FACTORY_AGENT_ID": "lab-1-dev",
        "FACTORY_ROLE": "dev",
        "FACTORY_HOME": HOME,
        "FACTORY_WORKTREE": worktree,
    }
    target = _use_case(branch=branch)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/.factory-runtime/config/factory.toml"}, worktree),
            environment,
        )
    )

    # Assert
    reason = (
        None if decision.stdout is None else decision.stdout["hookSpecificOutput"]["permissionDecisionReason"]
    )
    assert reason == expected


def test_should_allow_the_storys_own_spec_when_a_setup_branch_write_names_it():
    # Arrange: `bmad-build-auto` flips the spec in the setup worktree and never commits it.
    worktree = "/Users/u/.celestia/acme-shop/work/lab-1/story-3-4"
    environment = {
        "FACTORY_AGENT_ID": "lab-1-dev",
        "FACTORY_ROLE": "dev",
        "FACTORY_HOME": HOME,
        "FACTORY_WORKTREE": worktree,
    }
    target = _use_case(branch="setup/ci-workflow")
    spec = f"{worktree}/.ai-aftifacts/implementation-artifacts/spec-3-4-a-build.md"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": spec}, worktree), environment)
    )

    # Assert
    assert decision.stdout is None


TEMPLATES = Path(__file__).resolve().parents[4] / "settings"
ROLES = sorted(path.stem for path in TEMPLATES.glob("*.json"))


@pytest.mark.parametrize("role", ROLES)
def test_should_deny_cf208_in_every_rendered_settings_template_when_the_agent_asks(role):
    # Arrange
    template = (TEMPLATES / f"{role}.json").read_text()
    settings = render_settings(
        template, Path(HOME), "n-1", f"lab-1-{role}", role, DEFAULT_LAYOUT.holdouts_folder
    )
    [pretool] = settings["hooks"]["PreToolUse"]
    target = _use_case()

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("AskUserQuestion", {"questions": [{"question": "Which unit first?"}]}),
            settings["env"],
        )
    )

    # Assert
    assert "AskUserQuestion" in pretool["matcher"].split("|")
    reason = decision.stdout["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason == f"CF208 {ErrorCode.PANE_QUESTION_DENIED.message}"


LOGIN_FILE = f"{HOME}/registry/login.json"


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Read", {"file_path": LOGIN_FILE}),
        ("Grep", {"pattern": "url", "path": LOGIN_FILE}),
        ("Bash", {"command": f"cat {LOGIN_FILE}"}),
        ("Bash", {"command": f"head -c 200 {HOME}/registry/login.json"}),
        ("Bash", {"command": f"grep url < {LOGIN_FILE}"}),
        ("Bash", {"command": f"python3 -c \"print(open('{LOGIN_FILE}').read())\""}),
        ("Bash", {"command": f"less {HOME}/registry/../registry/login.json"}),
        ("Bash", {"command": 'cat "$FACTORY_HOME/registry/login.json"'}),
        ("Bash", {"command": f"cat {HOME.upper()}/Registry/LOGIN.json"}),
        ("Bash", {"command": f"type {HOME.replace('/', chr(92))}{chr(92)}registry{chr(92)}login.json"}),
    ],
    ids=["read", "grep", "cat", "head", "redirect", "python", "less", "env-var", "case", "backslash"],
)
def test_should_deny_cf211_and_report_it_when_a_tool_names_the_login_file(tool_name, tool_input):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT))

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF211 {ErrorCode.LOGIN_FILE_DENIED.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["tool"], params["target"]) == (
        "hook.alert",
        "protected-path",
        tool_name,
        "registry/login.json",
    )


def test_should_allow_a_bash_command_when_it_names_another_login_file():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    command = f"cat {WORKTREE}/docs/login.json"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Read", {"file_path": f"{WORKTREE}/src/registry/login.json"}),
        ("Bash", {"command": "cat src/registry/login.json"}),
        ("Grep", {"pattern": "registry/login.json", "path": f"{WORKTREE}/src"}),
    ],
    ids=["product-read", "product-cat", "pattern-only"],
)
def test_should_allow_the_tool_when_it_names_a_product_file_called_registry_login_json(tool_name, tool_input):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT))

    # Assert
    assert decision.stdout is None
    assert all(params.get("rule") != "protected-path" for _method, params in runner.calls)


# A product with `.ai-artifacts/` folders, its holdouts in `qa/scenarios` and its design in `docs/designs/`.
CONFIGURED_PATHS = GuardPaths(
    "docs/priorities.md",
    "docs/wiki/",
    ProductLayout(
        planning_artifacts=".ai-artifacts/planning-artifacts",
        holdouts="qa/scenarios",
        blueprint=BlueprintGlobs(design=("docs/designs/**",)),
    ),
)


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Read", {"file_path": f"{WORKTREE}/qa/scenarios/a.md"}),
        ("Grep", {"pattern": "lockout", "path": "qa/scenarios"}),
        ("Bash", {"command": "cat qa/scenarios/a.md"}),
    ],
)
def test_should_deny_cf203_and_alert_when_a_read_names_the_configured_holdouts(tool_name, tool_input):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner, paths=CONFIGURED_PATHS)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT))

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"].startswith("CF203")
    assert [params["rule"] for _, params in runner.calls] == ["holdout-read"]


def test_should_deny_cf202_when_a_dev_edit_targets_the_configured_design_folder_on_a_setup_branch():
    # Arrange
    worktree = "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4"
    environment = {
        **ENVIRONMENT,
        "FACTORY_AGENT_ID": "lab-1-dev",
        "FACTORY_ROLE": "dev",
        "FACTORY_WORKTREE": worktree,
    }
    target = _use_case(paths=CONFIGURED_PATHS, branch="setup/4-4-build")
    edit = _input("Edit", {"file_path": f"{worktree}/docs/designs/x.md"}, cwd=worktree)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(edit, environment))

    # Assert
    assert decision.stdout["hookSpecificOutput"]["permissionDecisionReason"].startswith("CF202")


@pytest.mark.parametrize("role", ["review-lead", "validator"])
def test_should_deny_cf213_and_write_no_alert_when_a_bash_call_searches_the_whole_mac(role):
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    environment = ENVIRONMENT | {"HOME": "/Users/u", "FACTORY_ROLE": role}
    call = _input("Bash", {"command": "find / -type d -name rp2040js 2>/dev/null | head"})

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(call, environment))

    # Assert
    answer = decision.stdout["hookSpecificOutput"]
    assert answer["permissionDecision"] == "deny"
    assert answer["permissionDecisionReason"] == f"CF213 {ErrorCode.WHOLE_DISK_SEARCH_DENIED.message}"
    assert runner.calls == []
    assert spool.reports == []


@pytest.mark.parametrize(
    ("tool_name", "tool_input", "cwd"),
    [
        ("Grep", {"pattern": "x", "path": "/Users/u"}, WORKTREE),
        ("Grep", {"pattern": "x"}, "/Users/u"),
        ("Glob", {"pattern": "**/*.md", "path": "~"}, WORKTREE),
        ("Glob", {"pattern": "/Users/u/**/*.md"}, WORKTREE),
        ("Glob", {"pattern": "/**/x"}, WORKTREE),
    ],
)
def test_should_deny_cf213_when_the_validator_scans_the_home_folder_with_a_search_tool(
    tool_name, tool_input, cwd
):
    # Arrange
    target = _use_case()
    environment = ENVIRONMENT | {"HOME": "/Users/u", "FACTORY_ROLE": "validator"}
    call = _input(tool_name, tool_input, cwd)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(call, environment))

    # Assert
    reason = decision.stdout["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason.startswith("CF213 ")


def test_should_deny_cf213_when_the_environment_names_no_home():
    # Arrange
    target = _use_case()
    call = _input("Bash", {"command": "find /Users/u -name x"})

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(call, ENVIRONMENT))

    # Assert
    reason = decision.stdout["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason.startswith("CF213 ")


def test_should_allow_the_search_when_it_names_a_folder_of_the_home():
    # Arrange
    target = _use_case()
    environment = ENVIRONMENT | {"HOME": "/Users/u"}
    call = _input("Bash", {"command": "find ~/.platformio -name '*.bin'"})

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(call, environment))

    # Assert
    assert decision.stdout is None


@pytest.mark.parametrize("role", ["review-lead", "validator"])
def test_should_deny_cf212_and_write_no_alert_when_a_bash_call_stops_programs_by_name(role):
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    environment = ENVIRONMENT | {"FACTORY_ROLE": role}
    call = _input("Bash", {"command": "pkill -f 'npm test' -u \"$USER\""})

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(call, environment))

    # Assert
    answer = decision.stdout["hookSpecificOutput"]
    assert answer["permissionDecision"] == "deny"
    assert answer["permissionDecisionReason"] == f"CF212 {ErrorCode.KILL_BY_NAME_DENIED.message}"
    assert runner.calls == []
    assert spool.reports == []


def test_should_allow_the_stop_when_it_names_one_pid():
    # Arrange
    target = _use_case()
    call = _input("Bash", {"command": "kill 4321"})

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(call, ENVIRONMENT))

    # Assert
    assert decision.stdout is None
