import asyncio
import stat
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.apps.runner_app import OutsideCalls, build_runner, real_outside_calls
from celestia.modules.control.usecases.fakes import FakeClaude
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.config.fakes import install_config
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.file_change import FileChange
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository

REPO = GitHubRepo("acme", "shop")


class FakeProcessTree:
    def ancestors(self, pid):
        return [pid, 1]


def _outside(git=None):
    return OutsideCalls(git or FakeGit(), FakeProcessTree(), lambda config: FakeAppToken(), FakeClaude())


async def _call_while_serving(runner, home, method="control.status", params=None):
    stop = asyncio.Event()
    serving = asyncio.create_task(runner.serve(stop))
    deadline = asyncio.get_running_loop().time() + 5
    while not home.socket.exists() and asyncio.get_running_loop().time() < deadline:
        await asyncio.sleep(0.01)
    assert home.socket.exists(), "the runner did not open its socket within 5 s"
    result = await asyncio.to_thread(RunnerRpcApi(home.socket).call, method, params or {})
    mode = stat.S_IMODE(home.socket.stat().st_mode)
    stop.set()
    await serving
    return result, mode


def test_should_serve_status_naming_config_problem_and_publish_nothing_when_config_is_missing(
    tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.chdir(tmp_path)  # a relative home keeps the socket path under macOS's 104 bytes
    home = FactoryHome(Path("h"))
    git = FakeGit()
    target = build_runner(home, REPO, tmp_path / "no-config", _outside(git))

    # Act
    result, mode = asyncio.run(_call_while_serving(target, home))

    # Assert
    assert result["status"] == "ok"
    assert "Health problems: factory.toml is missing." in result["data"]["summary"]
    assert mode == 0o600
    assert not home.socket.exists()
    assert [len(timer.entries) for timer in target.timers.values()] == [0, 0, 0]
    assert git.calls == []


def test_should_commit_journaled_write_and_reject_stray_inside_state_worktree_when_loop_runs(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    home.factory_root.mkdir(parents=True)
    (home.factory_root / "stray.json").write_text("{}")
    FileWriteJournal(home.write_journal).note("control.json")
    git = FakeGit(
        changes=[
            FileChange(".factory/control.json", tracked=True, deleted=False),
            FileChange(".factory/stray.json", tracked=False, deleted=False),
        ]
    )
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(git))

    # Act
    target.timers["loop"].fire()
    target.executor.shutdown()

    # Assert
    assert git.calls[0] == ("clone", REPO.url, home.gate, "token1")
    assert ("worktree_add", home.gate, home.state_worktree, "factory/state", None) in git.calls
    assert len(git.commits) == 1
    assert not (home.factory_root / "stray.json").exists()
    assert len(list((home.factory_root / "archive" / "rejected").rglob("stray.json"))) == 1
    assert home.write_journal.read_text() == ""


@pytest.mark.parametrize(
    ("timer", "expected"), [("loop", ["publishing.loop"]), ("token", ["publishing.token"])]
)
def test_should_register_publishing_entries_when_config_is_valid(tmp_path, timer, expected):
    # Arrange
    home = FactoryHome(tmp_path / "h")

    # Act
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())
    target.executor.shutdown()

    # Assert
    assert [entry.name for entry in target.timers[timer].entries] == expected


def test_should_close_config_problem_and_problems_of_unregistered_entries_when_config_is_valid(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    health = JsonHealthProblemRepository(home.health_file)
    since = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    health.add("config", "factory.toml is missing", since)
    health.add("timer:publishing.loop", "publishing.loop failed 3 times in a row: CF503", since)
    health.add("timer:sessions.gone", "sessions.gone failed 3 times in a row: CF999", since)

    # Act
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())
    target.executor.shutdown()

    # Assert
    assert [problem.key for problem in health.problems()] == ["timer:publishing.loop"]


def test_should_close_timer_problems_when_config_is_invalid_and_no_entry_runs(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    health = JsonHealthProblemRepository(home.health_file)
    health.add("timer:publishing.loop", "publishing.loop failed 3 times in a row: CF503", datetime.now(UTC))

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    target.executor.shutdown()

    # Assert
    assert [problem.key for problem in health.problems()] == ["config"]


def test_should_close_the_config_problem_and_add_publishing_entries_when_a_start_finds_the_config_fixed(
    tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    blueprint = tmp_path / "blueprint"
    for part in ["intent/i.md", "prds/p.md", "architecture/a.md", "design/d.md", "SPEC.md", "holdouts/h.md"]:
        (blueprint / part).parent.mkdir(parents=True, exist_ok=True)
        (blueprint / part).write_text("text\n")
    git = FakeGit(refs={"refs/remotes/origin/main": "m1"})
    built_for = []

    def app_token(config):
        built_for.append(config.factory.github_app_id)
        return FakeAppToken()

    outside = OutsideCalls(git, FakeProcessTree(), app_token, FakeClaude())
    target = build_runner(home, REPO, tmp_path / "config", outside)
    install_config(tmp_path / "config", "node")

    # Act
    result, _ = asyncio.run(
        _call_while_serving(target, home, "control.start", {"blueprint_path": str(blueprint)})
    )

    # Assert
    assert result["status"] == "ok"
    assert result["data"]["summary"] == f"Started on {blueprint}. No Agent runs yet. No health problem."
    assert built_for == [123456]
    assert git.calls[0] == ("clone", REPO.url, home.gate, "token1")
    assert ("clone_local", home.gate, home.work, REPO.url) in git.calls
    assert [entry.name for timer in target.timers.values() for entry in timer.entries] == [
        "publishing.loop",
        "publishing.token",
    ]


def test_should_point_claude_at_the_shared_tools_folder_when_real_outside_calls_are_built():
    # Arrange
    home = FactoryHome(Path("/Users/u/.celestia/acme-shop"))

    # Act
    target = real_outside_calls(home, REPO)

    # Assert
    assert target.claude.binary("2.1.308") == str(home.root.parent / "tools/claude/2.1.308/claude")
