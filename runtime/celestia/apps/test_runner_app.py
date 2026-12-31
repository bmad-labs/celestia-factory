import asyncio
import json
import os
import re
import stat
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from celestia.apps import runner_app
from celestia.apps.runner_app import OutsideCalls, build_runner, real_outside_calls
from celestia.modules.auth.commands import COMMAND_HANDLERS as AUTH_COMMAND_HANDLERS
from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.control import control_module
from celestia.modules.control.commands import COMMAND_HANDLERS as CONTROL_COMMAND_HANDLERS
from celestia.modules.control.usecases.fakes import (
    FakeClaudeInstall,
    FakeKeychain,
    FakePower,
    FakeSmokeTest,
)
from celestia.modules.delivery.commands import COMMAND_HANDLERS as DELIVERY_COMMAND_HANDLERS
from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.commands.park_story_command import ParkStoryCommand
from celestia.modules.delivery.usecases import execute_request_usecase
from celestia.modules.github_writes.usecases.fakes import FakeGitHub
from celestia.modules.help.commands import COMMAND_HANDLERS as HELP_COMMAND_HANDLERS
from celestia.modules.metering.commands import COMMAND_HANDLERS as METERING_COMMAND_HANDLERS
from celestia.modules.metering.usecases.handle_rate_limit_usecase import (
    LOGIN_QUESTION,
    REASON,
    REASON_LOGIN,
)
from celestia.modules.publishing.commands import COMMAND_HANDLERS as PUBLISHING_COMMAND_HANDLERS
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.commands import COMMAND_HANDLERS as SESSIONS_COMMAND_HANDLERS
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.sessions_controller import SessionsController
from celestia.modules.sessions.usecases.fakes import FakeProcess
from celestia.modules.talk.commands import COMMAND_HANDLERS as TALK_COMMAND_HANDLERS
from celestia.modules.talk.commands.ensure_lab_channel_command import EnsureLabChannelCommand
from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.api.impl.spool_file_api import SpoolFileApi
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.config.fakes import install_config, set_key
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.shared.domain.constants.branches import MERGE_WORKTREE, READINESS_WORKTREE
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.control import LOGIN_RESUMED
from celestia.shared.domain.entities.fakes import SHA, make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.budget_guard import PLAN_LIMIT, claim_refusal
from celestia.shared.domain.rules.doorbell import line as doorbell_line
from celestia.shared.domain.rules.record_files import agent_dir
from celestia.shared.domain.rules.session_end import session_end_fields, session_end_request_id
from celestia.shared.domain.rules.transcript_path import transcript_path
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.file_change import FileChange
from celestia.shared.domain.types.github_objects import CheckRun, PullRequestState
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.file_runtime_repository import tree_digest
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.json_stop_repository import JsonStopRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.transports.rpc.rpc_server import RunnerAlreadyRunningError
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPO = GitHubRepo("acme", "shop")
# The tmux calls that open a pane: the first starts its tab's window, the rest split it.
PANE_CALLS = frozenset({"new-session", "new-window", "split-window"})
GUARD_SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
DEAD_SESSION = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
ALERT = {
    "rule": "protected-path",
    "agent_id": "review-lead",
    "session_id": GUARD_SESSION,
    "tool": "Write",
    "target": ".github/workflows/ci.yml",
    "request_id": "alert-0001",
}


class FakeRunnerLaunchd:
    """Never touches launchd: it records the plist and the reload a loop asks for."""

    def __init__(self):
        self.jobs = []
        self.reloads = []

    def write_plist(self, job):
        self.jobs.append(job)
        return Path(f"/plist/{job.label}.plist")

    def reload_after_exit(self, label, plist):
        self.reloads.append((label, plist))

    def restart(self, label, plist):
        raise AssertionError("a loop must not call the inline restart")

    def bootout(self, label):
        raise AssertionError("a loop must not boot the job out")


LAUNCHD_CALLS: list[tuple[tuple, dict]] = []


@pytest.fixture(autouse=True)
def _no_real_launchd(monkeypatch):
    """A runner built by a test must never spawn the real reload child, which signals this process."""

    def build(*arguments, **options):
        LAUNCHD_CALLS.append((arguments, options))
        return FakeRunnerLaunchd()

    LAUNCHD_CALLS.clear()
    monkeypatch.setattr(runner_app, "MacosLaunchdApi", build)


class FakeProcessTree:
    def ancestors(self, pid):
        return [pid, 1]


class FakeIdleClaude:
    """`claude agents --json` with one idle session at `pid`: the wake gate lets it through."""

    def __init__(self, pid):
        self.pid = pid

    def agents(self, pin):
        return [AgentStatus(None, "Nahida", self.pid, "idle")]


class FakeLoginEnv:
    def environment(self):
        return {"PATH": "/usr/bin"}


class FakeClock:
    """The two clocks of the tick; the test moves them, so a sleep needs no suspend."""

    def __init__(self, wall: datetime = datetime(2026, 11, 2, 9, 0, tzinfo=UTC), monotonic: float = 1000.0):
        self._wall = wall
        self._monotonic = monotonic

    def now(self):
        return self._wall

    def monotonic(self):
        return self._monotonic

    def awake_since(self, moment):
        return AwakeDuration.between(moment, self._wall, [])

    def move(self, wall_by: timedelta, monotonic_by: timedelta) -> None:
        self._wall += wall_by
        self._monotonic += monotonic_by.total_seconds()


class ToolsAnswer:
    """`claude` and tmux of a Mac with no Factory session yet; pane n runs pid 1000 + n."""

    def __init__(self):
        self.session = False
        self.tabs: list[str] = []
        self.panes = 0
        # The session each pane's `@celestia-session` option names, and the panes whose process ended.
        self.session_of: dict[str, str] = {}
        self.pane_pids: dict[str, int] = {}
        self.dead: set[int] = set()

    def __call__(self, argv):
        if argv[1:] == ["--version"]:
            return (0, "2.1.308 (Claude Code)\n", "")
        if argv[1:] == ["agents", "--json"]:
            return (0, "[]", "")
        if "has-session" in argv:
            return (0, "", "") if self.session else (1, "", "no server running")
        if "new-session" in argv:
            self.session = True
            self.tabs.append(argv[argv.index("-n") + 1])
        if "new-window" in argv:
            self.tabs.append(argv[argv.index("-n") + 1])
        if "new-session" in argv or "new-window" in argv or "split-window" in argv:
            self.panes += 1
            return (0, f"%{self.panes} {1000 + self.panes}\n", "")
        if "list-windows" in argv:
            return (0, "".join(f"{tab}\n" for tab in self.tabs), "")
        if "list-panes" in argv:
            fmt = argv[argv.index("-F") + 1]
            if "celestia-placeholder" in fmt:
                return (0, "", "")
            if "celestia-session" in fmt:
                return (
                    0,
                    "".join(
                        f"{pane} {session} {1000 + int(pane.lstrip('%'))}\n"
                        for pane, session in self.session_of.items()
                    ),
                    "",
                )
            # A launched pane lives: the launch proves it once, right after the pane call.
            return (
                0,
                "".join(
                    f"%{number} {1000 + number} {1 if number in self.dead else 0}\n"
                    for number in range(1, self.panes + 1)
                ),
                "",
            )
        if "set-option" in argv and "@celestia-session" in argv:
            self.session_of[argv[argv.index("-t") + 1]] = argv[-1]
        if "display" in argv and "celestia-session" in argv[-1]:
            pane = argv[argv.index("-t") + 1]
            pid = self.pane_pids.get(pane, 1000 + int(pane.lstrip("%")))
            return (0, f"{self.session_of.get(pane, '-')} {pid}\n", "")
        if "kill-pane" in argv:
            self.session_of.pop(argv[argv.index("-t") + 1], None)
        return (0, "", "")


RUNTIME = Path(runner_app.RUNTIME)
RUNTIME_SPEC = "refs/remotes/origin/main:.factory-runtime"
BLUEPRINT_PARTS = ["intent/i.md", "prds/p.md", "architecture/a.md", "design/d.md"]
BLUEPRINT_RELATIVE = ".ai-aftifacts/planning-artifacts"
ROLES = ("po", "architect", "delivery-manager", "review-lead", "operations-director")


def _stage_blueprint(home: FactoryHome) -> None:
    """The parts the Agents read: the fake git makes no checkout, so the test writes `work/staging`."""
    for part in BLUEPRINT_PARTS:
        path = home.work / "staging" / BLUEPRINT_RELATIVE / part
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("text\n")


def _deploy(home: FactoryHome) -> None:
    """A deploy record whose tree is the repository's `runtime/` with an installed config folder.

    A launch reads its Profile and its settings from that tree.
    """
    home.runtime.mkdir(parents=True, exist_ok=True)
    root = home.runtime / SHA
    if not root.exists():
        root.mkdir()
        for part in RUNTIME.iterdir():
            if part.name != "config":
                (root / part.name).symlink_to(part)
        install_config(root / "config", "node")
    record = {"sha": SHA, "digest": tree_digest(root), "deployed_at": "2026-11-02T09:00:00Z"}
    home.registry.mkdir(parents=True, exist_ok=True)
    home.runtime_record.write_text(json.dumps(record))


@pytest.fixture
def tools_run():
    return FakeRun(ToolsAnswer())


def _blueprint(root: Path) -> Path:
    for part in ["intent/i.md", "prds/p.md", "architecture/a.md", "design/d.md"]:
        (root / part).parent.mkdir(parents=True, exist_ok=True)
        (root / part).write_text("text\n")
    return root


def _skills(home: FactoryHome) -> None:
    """One Role skill and the skill it names in staging and every Role worktree the start reads."""
    folders = [home.work / "staging", *[home.work / role for role in ROLES]]
    for folder in folders:
        role = folder / ".claude" / "skills" / "factory-po"
        role.mkdir(parents=True, exist_ok=True)
        (role / "SKILL.md").write_text("---\nname: factory-po\nrequires-skills: bmad-spec\n---\n")
        skill = folder / ".claude" / "skills" / "bmad-spec"
        skill.mkdir(parents=True, exist_ok=True)
        (skill / "SKILL.md").write_text("---\nname: bmad-spec\ndescription: a BMAD skill\n---\n")


def _outside(git=None, run=None, tools=Path("/tools"), clock=None, power=None, process=None, github=None):
    """Fake git, power, clocks and keychain; `claude` and tmux are the real APIs on a fake `run`."""
    run = run or FakeRun(ToolsAnswer())
    return OutsideCalls(
        git or FakeGit(),
        FakeProcessTree(),
        lambda config: FakeAppToken(),
        lambda token, renew, board_token: github or FakeGitHub(),
        ClaudeCliProcessApi(tools, Path("/claude"), run),
        FakeAuth(),
        TmuxCliApi(lambda: "", run),
        FakeLoginEnv(),
        power or FakePower(),
        clock or (lambda records: FakeClock()),
        process or FakeProcess(),
        FakeClaudeInstall(),
        FakeSmokeTest(),
        FakeKeychain(),
    )


async def _call_while_serving(runner, home, method="control.status", params=None):
    results, mode = await _calls_while_serving(runner, home, [(method, params)])
    return results[0], mode


async def _calls_while_serving(runner, home, calls):
    """Serve once and make every call in order: the turn state of one call is what the next one reads."""
    stop = asyncio.Event()
    serving = asyncio.create_task(runner.serve(stop))
    deadline = asyncio.get_running_loop().time() + 5
    while not home.socket.exists() and asyncio.get_running_loop().time() < deadline:
        await asyncio.sleep(0.01)
    assert home.socket.exists(), "the runner did not open its socket within 5 s"
    results = [
        await asyncio.to_thread(RunnerRpcApi(home.socket).call, method, params or {})
        for method, params in calls
    ]
    mode = stat.S_IMODE(home.socket.stat().st_mode)
    stop.set()
    await serving
    return results, mode


def test_should_answer_the_lab_commands_on_the_bus_it_builds_when_the_runner_is_built(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    buses: list[CommandBus] = []

    class RecordingBus(CommandBus):
        def __init__(self):
            super().__init__()
            buses.append(self)

    monkeypatch.setattr(runner_app, "CommandBus", RecordingBus)
    home = FactoryHome(Path("h"))
    JsonRegistryRepository(home.sessions_file).save(
        make_session("lab-1-validator", Role.VALIDATOR, "s-val", 48211)
    )

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    target.executor.shutdown()
    [bus] = buses
    bus.execute(StopSessionCommand("lab-1-validator", "lab-destroyed"))
    bus.execute(EnsureLabChannelCommand("lab-1"))

    # Assert
    assert len(buses) == 1
    [step] = JsonStopRepository(home.stop_file).read().sessions
    assert (step.agent_id, step.end_reason) == ("lab-1-validator", "lab-destroyed")
    [header] = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    ).records("labs/lab-1/channels/general.jsonl")
    assert header.fields["channel"] == "lab-1-general"


def test_should_register_a_handler_for_every_module_handler_when_the_runner_is_built(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    registered: list[type] = []

    class RecordingBus(CommandBus):
        def register(self, command_type, handler):
            registered.append(command_type)
            super().register(command_type, handler)

    monkeypatch.setattr(runner_app, "CommandBus", RecordingBus)
    home = FactoryHome(Path("h"))
    modules = [
        *AUTH_COMMAND_HANDLERS,
        *DELIVERY_COMMAND_HANDLERS,
        *PUBLISHING_COMMAND_HANDLERS,
        *TALK_COMMAND_HANDLERS,
        *SESSIONS_COMMAND_HANDLERS,
        *CONTROL_COMMAND_HANDLERS,
        *HELP_COMMAND_HANDLERS,
        *METERING_COMMAND_HANDLERS,
    ]

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    target.executor.shutdown()

    # Assert
    assert set(registered) == {handler.command_type for handler in modules}
    assert DispatchStoryCommand in registered
    assert ParkStoryCommand in registered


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
    assert result["data"]["health_problems"] == ["factory.toml is missing"]
    assert result["data"]["summary"].splitlines()[1].endswith("1 health problem.")
    assert mode == 0o600
    assert not home.socket.exists()
    assert [len(timer.entries) for timer in target.timers.values()] == [8, 20, 0]
    assert git.calls == []


def test_should_commit_journaled_write_and_reject_stray_inside_state_worktree_when_loop_runs(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    home.factory_root.mkdir(parents=True)
    (home.factory_root / "stray.json").write_text("{}")
    FileWriteJournal(home.write_journal).note("control.json")
    git = FakeGit(
        refs={"refs/remotes/origin/main": SHA, "refs/remotes/origin/staging": SHA, "HEAD": SHA},
        changes=[
            FileChange(".factory/control.json", tracked=True, deleted=False),
            FileChange(".factory/stray.json", tracked=False, deleted=False),
        ],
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
    # The commit cleared the journal; the digest, the watch and the daily review write after it, so they
    # wait for the next one.
    assert home.write_journal.read_text() == (
        "health.jsonl\ngithub-watch.json\nagents/operations-director/inbox.jsonl\n"
    )


@pytest.mark.parametrize(
    ("timer", "expected"),
    [
        (
            "loop",
            [
                "publishing.loop",
                "sessions.epic-restart",
                "clocks.advance-help",
                "clocks.apply-escalation-deadlines",
                "clocks.sweep-obligations",
                "clocks.health-digest",
                "clocks.archive-stale-health",
                "control.watch-power",
                "control.deploy-runtime",
                "observing.watch-github",
                "delivery.worktrees",
                "delivery.build-result",
                "delivery.setup-ready",
                "delivery.reconcile",
                "delivery.readiness",
                "delivery.release",
                "delivery.changes",
                "knowledge.wiki-lint",
                "knowledge.daily-review",
                "control.watch-runtime",
                "control.restart-runner",
            ],
        ),
        ("token", ["publishing.token"]),
    ],
)
def test_should_register_publishing_entries_when_config_is_valid(tmp_path, timer, expected):
    # Arrange
    home = FactoryHome(tmp_path / "h")

    # Act
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())
    target.executor.shutdown()

    # Assert
    assert [entry.name for entry in target.timers[timer].entries] == expected
    assert target.timers[timer].entries[-1].name == (
        "control.restart-runner" if timer == "loop" else "publishing.token"
    )


def test_should_run_the_registered_obligation_sweep_without_a_wiring_error(tmp_path):
    # Arrange: the sweep takes git, gate and slug positionally, so a swap fails here, not on a live loop.
    home = FactoryHome(tmp_path / "h")
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())

    # Act
    [entry] = [entry for entry in target.timers["loop"].entries if entry.name == "clocks.sweep-obligations"]
    answer = entry.run()

    # Assert
    assert answer.to_data() == {"woken": []}
    target.executor.shutdown()


def test_should_close_the_settled_owner_question_when_the_registered_sweep_runs(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    records.append(
        "escalations.jsonl",
        Record.create(
            "runner",
            "escalation.opened",
            "runner:obligation:owner:po:item:01a2a78:202611020900:escalation",
            {
                "issue": 57,
                "escalation_kind": "rescue",
                "question": "How should the Factory go on?",
                "context": "The PO is late.",
                "options": ["Keep waiting", "Park the Story"],
                "recommendation": "Keep waiting",
                "default": "The Factory waits.",
                "default_safe": True,
                "deadline": "2026-11-03T09:12:00Z",
            },
            datetime(2026, 11, 2, 9, 12, tzinfo=UTC),
        ),
    )
    outside = _outside(github=FakeGitHub())
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    [entry] = [entry for entry in target.timers["loop"].entries if entry.name == "clocks.sweep-obligations"]
    entry.run()
    target.executor.shutdown()

    # Assert
    kinds = [record.kind for record in records.records("escalations.jsonl")]
    assert kinds == ["escalation.opened", "escalation.closed"]


def test_should_name_the_story_by_its_title_when_the_registered_sweep_asks_the_user(tmp_path):
    # Arrange: the claim is two hours old and every reminder is spent, so this pass asks the User.
    home = FactoryHome(tmp_path / "h")
    claim_id = "01a24930-0000-7000-8000-0000000000c1"
    key = f"run:1-2:claimed:{claim_id}"
    plan = home.gate / MERGE_WORKTREE / DEFAULT_LAYOUT.plan_index
    plan.parent.mkdir(parents=True)
    plan.write_text(
        "version: 1\nwork_units:\n  - {id: epic-1, flow: project, path: epics.md, reason: One design.}\n"
        "stories:\n  - {id: 1-2, unit: epic-1, title: Lock the account, kind: feature, depends_on: [], "
        "touches: [src/**], blueprint_refs: [{doc: .ai-aftifacts/planning-artifacts/prds/prd.md, anchor: login, sha256: "
        + "a" * 64
        + "}]}\n"
    )

    def seed(path, *entries):
        log = home.factory_root / path
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("".join(json.dumps(entry) + "\n" for entry in entries))

    seed(
        "runs/1-2/state.jsonl",
        {
            "id": claim_id,
            "time": "2026-11-02T07:00:00.000Z",
            "agent": "delivery-manager",
            "kind": "run.state-changed",
            "request_id": "dm:claim:1-2",
            "story_id": "1-2",
            "to": "claimed",
            "lab_id": "lab-1",
        },
    )
    seed(
        "obligations.jsonl",
        *(
            {
                "id": f"01a24930-0000-7000-8000-0000000000d{number}",
                "time": f"2026-11-02T07:3{number}:00.000Z",
                "agent": "runner",
                "kind": "obligation.overdue",
                "request_id": f"obligation:{key}:{number}",
                "obligation": key,
                "owner": "delivery-manager",
                "opened_by": claim_id,
                "deadline": "2026-11-02T07:10:00Z",
                "action": action,
                "attempt": attempt,
            }
            for number, (action, attempt) in enumerate((("rering", 1), ("rering", 2), ("health", 2)))
        ),
    )
    github = FakeGitHub()
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(github=github))
    [entry] = [entry for entry in target.timers["loop"].entries if entry.name == "clocks.sweep-obligations"]

    # Act
    entry.run()
    target.executor.shutdown()

    # Assert
    [issue] = github.issued
    assert "“Lock the account”" in issue.body


def test_should_read_the_head_of_the_configured_branch_when_factory_toml_sets_main_branch(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    config_directory = install_config(tmp_path / "config", "node")
    set_key(config_directory, "main_branch", '"idea/x"')
    github = FakeGitHub()
    heads = []
    github.main_sha = lambda main_branch: heads.append(main_branch.name) or "9" * 40
    # The cursor already holds that head, so the loop sends no sync over the fake git.
    home.factory_root.mkdir(parents=True)
    (home.factory_root / "github-watch.json").write_text(json.dumps({"main_sha": "9" * 40}))
    target = build_runner(home, REPO, config_directory, _outside(github=github))
    [entry] = [entry for entry in target.timers["loop"].entries if entry.name == "observing.watch-github"]

    # Act
    entry.run()

    # Assert
    assert heads == ["idea/x"]
    target.executor.shutdown()


def test_should_read_the_layout_once_from_factory_toml_when_the_runner_is_built(tmp_path):
    # Arrange
    config_directory = install_config(tmp_path / "config", "node")
    factory = config_directory / "factory.toml"
    factory.write_text(factory.read_text().replace("\ndesign = []", '\ndesign = ["docs/designs/**"]'))
    broken = tmp_path / "broken"
    broken.mkdir()

    # Act
    layouts = [
        runner_app._product_layout(TomlConfigRepository(folder, JsonschemaValidator()))
        for folder in (config_directory, broken)
    ]

    # Assert
    assert layouts[0].blueprint.design == ("docs/designs/**",)
    assert layouts[1] == DEFAULT_LAYOUT


def test_should_ring_the_current_po_session_from_the_registered_sweep(tmp_path):
    # Arrange: the log holds an earlier PO session and the current one; no plan is at staging.
    home = FactoryHome(tmp_path / "h")
    log = home.factory_root / "agents" / "po" / "sessions.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text(
        "\n".join(
            json.dumps(record)
            for record in (
                {
                    "id": "01a24930-0000-7000-8000-0000000000a1",
                    "time": "2026-11-02T08:30:00.000Z",
                    "agent": "po",
                    "kind": "session.started",
                    "request_id": "runner:session:a:start",
                    "session_id": "sid-a",
                },
                {
                    "id": "01a24930-0000-7000-8000-0000000000b2",
                    "time": "2026-11-02T08:40:00.000Z",
                    "agent": "po",
                    "kind": "session.started",
                    "request_id": "runner:session:b:start",
                    "session_id": "sid-b",
                },
            )
        )
        + "\n",
        encoding="utf-8",
    )
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())
    [entry] = [entry for entry in target.timers["loop"].entries if entry.name == "clocks.sweep-obligations"]

    # Act
    answer = entry.run()

    # Assert: the row opens at the current session, with no start passed by the runner.
    [ring] = [
        json.loads(line)
        for line in (home.factory_root / "obligations.jsonl").read_text(encoding="utf-8").splitlines()
        if json.loads(line)["obligation"] == "plan:acme-shop"
    ]
    assert ring["opened_by"] == "01a24930-0000-7000-8000-0000000000b2"
    assert answer.to_data() == {"woken": ["po"]}
    target.executor.shutdown()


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


def test_should_refuse_cf612_naming_the_url_and_clone_nothing_when_the_runner_starts_logged_out(
    tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    blueprint = _blueprint(tmp_path / "blueprint")
    _skills(FactoryHome(Path("h")))
    git = FakeGit(
        refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
        remotes={tmp_path / "h" / "gate": REPO.url},
    )
    outside = replace(_outside(git), auth=FakeAuth(logged_in=False))
    _deploy(FactoryHome(tmp_path / "h"))
    _stage_blueprint(FactoryHome(Path("h")))
    target = build_runner(home, REPO, tmp_path / "config", outside)
    install_config(tmp_path / "config", "node")

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "control.start",
            {"blueprint_path": str(blueprint), "blueprint_relative_path": BLUEPRINT_RELATIVE},
        )
    )

    # Assert
    assert result["code"] == "CF612"
    assert "https://claude.com/cai/oauth/authorize?state=example" in result["message"]
    assert not [call for call in git.calls if call[0] in ("clone", "clone_local")]


def test_should_close_the_config_problem_and_add_publishing_entries_when_a_start_finds_the_config_fixed(
    tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    blueprint = _blueprint(tmp_path / "blueprint")
    _skills(FactoryHome(Path("h")))
    git = FakeGit(
        refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
        remotes={tmp_path / "h" / "gate": REPO.url},
    )
    built_for = []

    def app_token(config):
        built_for.append(config.factory.github_app_id)
        return FakeAppToken()

    outside = replace(_outside(git), app_token=app_token)
    _deploy(FactoryHome(tmp_path / "h"))
    _stage_blueprint(FactoryHome(Path("h")))
    target = build_runner(home, REPO, tmp_path / "config", outside)
    install_config(tmp_path / "config", "node")

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "control.start",
            {"blueprint_path": str(blueprint), "blueprint_relative_path": BLUEPRINT_RELATIVE},
        )
    )

    # Assert
    assert result["status"] == "ok"
    assert result["data"]["summary"].startswith(f"Started on {blueprint}. Agents running: Nahida,")
    assert built_for == [123456]
    absolute = FactoryHome(tmp_path / "h")
    assert git.calls[0] == ("clone", REPO.url, absolute.gate, "token1")
    assert ("clone_local", absolute.gate, absolute.work, REPO.url) in git.calls
    assert [entry.name for timer in target.timers.values() for entry in timer.entries] == [
        "auth.expire-login",
        "sessions.stop-sessions",
        "sessions.recover-after-sleep",
        "sessions.refresh-status",
        "sessions.compact-sessions",
        "sessions.restart-on-signal",
        "clocks.rewake-inboxes",
        "metering.tick",
        "sessions.epic-restart",
        "clocks.advance-help",
        "clocks.apply-escalation-deadlines",
        "clocks.sweep-obligations",
        "clocks.health-digest",
        "clocks.archive-stale-health",
        "control.watch-power",
        "control.deploy-runtime",
        "observing.watch-github",
        "delivery.worktrees",
        "delivery.build-result",
        "delivery.setup-ready",
        "delivery.reconcile",
        "delivery.readiness",
        "delivery.release",
        "delivery.changes",
        "knowledge.wiki-lint",
        "knowledge.daily-review",
        "publishing.loop",
        "control.watch-runtime",
        "control.restart-runner",
        "publishing.token",
    ]
    assert target.timers["loop"].entries[-1].name == "control.restart-runner"


def test_should_launch_the_five_shared_agents_in_tmux_and_bind_each_pane_pid_when_control_start_passes(
    tmp_path, monkeypatch, tools_run
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    blueprint = _blueprint(tmp_path / "blueprint")
    _skills(FactoryHome(Path("h")))
    mock_run = tools_run
    tools = tmp_path / "tools"
    outside = _outside(
        FakeGit(
            refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
            trees={RUNTIME_SPEC: SHA},
            remotes={tmp_path / "h" / "gate": REPO.url},
        ),
        mock_run,
        tools,
    )
    _deploy(FactoryHome(tmp_path / "h"))
    _stage_blueprint(FactoryHome(Path("h")))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "control.start",
            {"blueprint_path": str(blueprint), "blueprint_relative_path": BLUEPRINT_RELATIVE},
        )
    )

    # Assert
    assert result["status"] == "ok"
    assert (
        "Agents running: Nahida, Zhongli, Domain Keeper, Neuvillette, Asmoday." in result["data"]["summary"]
    )
    tmux = ["tmux", "-L", "celestia"]
    absolute = tmp_path / "h"
    opened = [argv for argv in mock_run.argvs if PANE_CALLS & set(argv)]
    [first, *splits] = opened
    head = [
        *tmux,
        "new-session",
        "-d",
        "-s",
        "factory",
        "-n",
        "Factory",
        "-c",
        str(absolute / "work" / "po"),
        "-P",
        "-F",
        "#{pane_id} #{pane_pid}",
    ]
    assert first[: len(head)] == head
    ready = next(index for index, argv in enumerate(mock_run.argvs) if argv == first)
    assert mock_run.argvs[ready - 1] == [*tmux, "has-session", "-t", "factory"]
    claude = str(tools / "2.1.308" / "claude")
    for pane, role, display_name in zip(
        opened,
        ["po", "architect", "delivery-manager", "review-lead", "operations-director"],
        ["Nahida", "Zhongli", "Domain Keeper", "Neuvillette", "Asmoday"],
        strict=True,
    ):
        command = pane[pane.index(claude) :]
        session_id = command[2]
        assert pane[pane.index("-c") + 1] == str(absolute / "work" / role)
        assert pane[pane.index(claude) - 4].endswith("celestia/apps/factory_exec.py")
        assert pane[pane.index(claude) - 3 : pane.index(claude)] == [
            session_id,
            str(absolute / "registry" / "env" / f"{session_id}.env"),
            "--",
        ]
        assert command[1] == "--session-id"
        assert command[3:15] == [
            "--name",
            display_name,
            "--settings",
            str(absolute / "settings" / f"{role}.json"),
            "--setting-sources",
            "project",
            "--strict-mcp-config",
            "--disallowedTools",
            "AskUserQuestion",
            "--permission-mode",
            "acceptEdits",
            "--model",
        ]
        assert command[-1] == f"Load the factory-{role} skill and follow its boot read order."
    # The five shared Agents share the one Factory tab: the first starts the session, the rest split it.
    split_head = [
        *tmux,
        "split-window",
        "-d",
        "-P",
        "-F",
        "#{pane_id} #{pane_pid}",
        "-t",
        "factory:Factory",
    ]
    for pane, role in zip(
        splits,
        ["architect", "delivery-manager", "review-lead", "operations-director"],
        strict=True,
    ):
        assert pane[: len(split_head)] == split_head
        assert pane[len(split_head) : len(split_head) + 2] == [
            "-c",
            str(absolute / "work" / role),
        ]
    sessions = JsonRegistryRepository(home.sessions_file).sessions()
    assert [(session.agent_id, session.pid) for session in sessions] == [
        ("po", 1001),
        ("architect", 1002),
        ("delivery-manager", 1003),
        ("review-lead", 1004),
        ("operations-director", 1005),
    ]
    assert len(list(home.factory_root.glob("agents/*/sessions.jsonl"))) == 5
    assert (home.bin / "celestia").read_text().startswith("#!/bin/sh\nexec ")


def test_should_write_the_app_env_mode_0600_when_control_start_passes_with_one_app_key(
    tmp_path, monkeypatch, tools_run
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    blueprint = _blueprint(tmp_path / "blueprint")
    _skills(FactoryHome(Path("h")))
    config_directory = install_config(tmp_path / "config", "node")
    set_key(config_directory, "app_env_keys", '["DATABASE_URL"]')
    outside = replace(
        _outside(
            FakeGit(
                refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
                remotes={tmp_path / "h" / "gate": REPO.url},
            ),
            tools_run,
        ),
        keychain=FakeKeychain({("celestia.acme-shop.app-env", "DATABASE_URL"): "postgres://shop two"}),
    )
    _deploy(FactoryHome(tmp_path / "h"))
    _stage_blueprint(FactoryHome(Path("h")))
    target = build_runner(home, REPO, config_directory, outside)

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "control.start",
            {"blueprint_path": str(blueprint), "blueprint_relative_path": BLUEPRINT_RELATIVE},
        )
    )

    # Assert
    assert result["status"] == "ok"
    app_env = home.app_env_file
    assert (app_env.read_text(), stat.S_IMODE(app_env.stat().st_mode)) == (
        "DATABASE_URL='postgres://shop two'\n",
        0o600,
    )


def test_should_refuse_with_cf604_and_open_no_window_when_main_holds_no_runtime(
    tmp_path, monkeypatch, tools_run
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    blueprint = _blueprint(tmp_path / "blueprint")
    target = build_runner(
        home,
        REPO,
        install_config(tmp_path / "config", "node"),
        _outside(
            FakeGit(
                refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
                remotes={tmp_path / "h" / "gate": REPO.url},
            ),
            tools_run,
        ),
    )

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "control.start",
            {"blueprint_path": str(blueprint), "blueprint_relative_path": BLUEPRINT_RELATIVE},
        )
    )

    # Assert
    assert (result["status"], result["code"]) == ("refused", "CF604")
    assert ".factory-runtime" in result["message"]
    assert not any(PANE_CALLS & set(argv) for argv in tools_run.argvs)


def test_should_register_the_sessions_tick_entry_when_the_config_is_missing(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    target.executor.shutdown()

    # Assert
    assert [entry.name for entry in target.timers["tick"].entries] == [
        "auth.expire-login",
        "sessions.stop-sessions",
        "sessions.recover-after-sleep",
        "sessions.refresh-status",
        "sessions.compact-sessions",
        "sessions.restart-on-signal",
        "clocks.rewake-inboxes",
        "metering.tick",
    ]
    assert "config" in [problem.key for problem in JsonHealthProblemRepository(home.health_file).problems()]


def test_should_end_and_resume_a_session_with_a_transcript_when_the_tick_runs(
    tmp_path, monkeypatch, tools_run
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    absolute = tmp_path / "h"
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "po",
            Role.PO,
            DEAD_SESSION,
            4321,
            display_name="Nahida",
            window_id="%1",
            started_at=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
        )
    )
    transcript = transcript_path(
        FactoryHome(absolute).claude_config, FactoryHome(absolute).work / "po", DEAD_SESSION
    )
    transcript.parent.mkdir(parents=True)
    transcript.write_text("{}\n")
    _deploy(home)
    target = build_runner(
        home,
        REPO,
        install_config(tmp_path / "config", "node"),
        _outside(
            FakeGit(
                refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
                trees={RUNTIME_SPEC: SHA},
                remotes={tmp_path / "h" / "gate": REPO.url},
            ),
            tools_run,
        ),
    )

    # Act
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    assert [
        (record.kind, record.fields.get("end_reason"))
        for record in records.tail("agents/po/sessions.jsonl", 10)
    ] == [("session.ended", "window-closed"), ("session.started", None)]
    [pane] = [argv for argv in tools_run.argvs if PANE_CALLS & set(argv)]
    assert pane[pane.index("-c") + 1] == str(absolute / "work" / "po")
    assert (pane[pane.index("-n") + 1], pane[pane.index("--resume") + 1]) == (
        "Factory",
        DEAD_SESSION,
    )
    [session] = JsonRegistryRepository(home.sessions_file).sessions()
    assert (session.session_id, session.pid, session.status.value) == (
        DEAD_SESSION,
        1001,
        "starting",
    )


def test_should_launch_with_the_deployed_profile_when_the_runner_still_runs_the_old_tree(
    tmp_path, monkeypatch, tools_run
):
    # Arrange: a push changed the PO's model; the runner that restarts the PO started from the old config.
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, DEAD_SESSION, 4321, display_name="Nahida", window_id="%1")
    )
    _deploy(home)
    for folder, model in ((tmp_path / "config", "old-model"), (home.runtime / SHA / "config", "new-model")):
        if not folder.exists():
            install_config(folder, "node")
        profile = folder / "profiles" / "po.toml"
        profile.write_text(
            re.sub(r'^model = ".*"', f'model = "{model}"', profile.read_text(), flags=re.MULTILINE)
        )
    record = json.loads(home.runtime_record.read_text())
    home.runtime_record.write_text(json.dumps({**record, "digest": tree_digest(home.runtime / SHA)}))
    git = FakeGit(
        refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
        trees={RUNTIME_SPEC: SHA},
        remotes={tmp_path / "h" / "gate": REPO.url},
    )
    target = build_runner(home, REPO, tmp_path / "config", _outside(git, tools_run))

    # Act
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert
    [launch] = [argv for argv in tools_run.argvs if "--model" in argv]
    assert launch[launch.index("--model") + 1] == "new-model"


def test_should_keep_one_pane_when_a_crash_resumes_the_session(tmp_path, monkeypatch, tools_run):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    absolute = tmp_path / "h"
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "po",
            Role.PO,
            DEAD_SESSION,
            4321,
            display_name="Nahida",
            window_id="%1",
            started_at=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
        )
    )
    transcript = transcript_path(
        FactoryHome(absolute).claude_config, FactoryHome(absolute).work / "po", DEAD_SESSION
    )
    transcript.parent.mkdir(parents=True)
    transcript.write_text("{}\n")
    tools_run.respond.session = True
    tools_run.respond.panes = 1
    tools_run.respond.tabs = ["Factory"]
    tools_run.respond.session_of["%1"] = DEAD_SESSION
    tools_run.respond.dead.add(1)
    _deploy(home)
    target = build_runner(
        home,
        REPO,
        install_config(tmp_path / "config", "node"),
        _outside(
            FakeGit(
                refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
                trees={RUNTIME_SPEC: SHA},
                remotes={tmp_path / "h" / "gate": REPO.url},
            ),
            tools_run,
        ),
    )

    # Act
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert: the crashed pane takes the end line, then the relaunch replaces it.
    assert any("respawn-pane" in argv for argv in tools_run.argvs)
    assert ["tmux", "-L", "celestia", "kill-pane", "-t", "%1"] in tools_run.argvs
    assert tools_run.respond.panes == 2
    assert tools_run.respond.session_of == {"%2": DEAD_SESSION}


def test_should_open_the_claude_agents_problem_and_keep_every_status_when_the_agent_list_fails_twice(
    tmp_path,
):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "po",
            Role.PO,
            DEAD_SESSION,
            4321,
            display_name="Nahida",
            status=SessionStatus.IDLE,
        )
    )

    def answer(argv):
        if "agents" in argv:
            return OSError("the claude binary is missing")
        return (0, "", "")

    target = build_runner(
        home, REPO, install_config(tmp_path / "config", "node"), _outside(FakeGit(), FakeRun(answer))
    )

    # Act
    target.timers["tick"].fire()
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert
    health = JsonHealthProblemRepository(home.health_file)
    assert [problem.key for problem in health.problems()] == ["claude-agents"]
    assert "failed 2 times in a row" in health.problems()[0].message
    assert [session.status for session in JsonRegistryRepository(home.sessions_file).sessions()] == [
        SessionStatus.IDLE
    ]


def test_should_point_claude_at_the_factory_config_and_find_tmux_on_the_login_path_when_real_calls_are_built(
    tmp_path,
):
    # Arrange
    home = FactoryHome(Path("/Users/u/.celestia/acme-shop"))
    (tmp_path / "tmux").write_text("#!/bin/sh\nexit 99\n")
    (tmp_path / "tmux").chmod(0o755)

    def answer(argv):
        if argv[1] == "-lic":
            return (0, f"\0celestia-env\0PATH=/nowhere:{tmp_path}\0", "")
        return (0, "[]", "")

    mock_run = FakeRun(answer)
    target = real_outside_calls(home, REPO, mock_run)

    # Act
    target.claude.agents("2.1.308")
    target.tmux.has_session()

    # Assert
    assert target.claude.binary("2.1.308") == str(home.root.parent / "tools/claude/2.1.308/claude")
    [(_, agents_options)] = [(argv, options) for argv, options in mock_run.calls if "agents" in argv]
    assert agents_options["env"]["CLAUDE_CONFIG_DIR"] == str(home.claude_config)
    assert mock_run.argvs[-1][0] == str(tmp_path / "tmux")


def _guard_home(tmp_path, monkeypatch):
    """A home whose state worktree exists, so a `guard.alert` has somewhere to go."""
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    home.state_worktree.mkdir(parents=True)
    return home


def _register_this_process(home):
    JsonRegistryRepository(home.sessions_file).save(
        make_session("review-lead", Role.REVIEW_LEAD, GUARD_SESSION, os.getpid(), marker="n-1")
    )


def _alerts(home):
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    return [record.to_dict() for record in records.tail("alerts.jsonl", 10)]


def test_should_record_one_guard_alert_when_a_session_calls_hook_alert(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "hook.alert", ALERT))

    # Assert
    assert (result["status"], result["data"]["recorded"]) == ("ok", 1)
    [record] = _alerts(home)
    assert (record["kind"], record["agent"], record["rule"]) == (
        "guard.alert",
        "review-lead",
        "protected-path",
    )
    assert (record["session_id"], record["tool"], record["target"]) == (
        GUARD_SESSION,
        "Write",
        ".github/workflows/ci.yml",
    )


def test_should_replay_and_empty_the_spool_when_the_runner_starts(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    spool = SpoolFileApi(home.spool)
    spool.append({"method": "hook.alert", "params": ALERT})
    spool.append(
        {"method": "hook.alert", "params": {**ALERT, "rule": "gh-write", "request_id": "alert-0002"}}
    )

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    target.executor.shutdown()

    # Assert
    assert [record["rule"] for record in _alerts(home)] == ["protected-path", "gh-write"]
    assert spool.drain() == []


def test_should_keep_the_spool_until_the_state_worktree_exists_when_the_runner_starts(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    spool = SpoolFileApi(home.spool)
    spool.append({"method": "hook.alert", "params": ALERT})

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    target.executor.shutdown()

    # Assert
    assert [report["params"]["rule"] for report in spool.drain()] == ["protected-path"]
    assert not home.gate.exists()


def test_should_write_the_hook_and_guard_shims_when_the_runner_is_built(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    target.executor.shutdown()

    # Assert
    hook_shim = home.bin / "celestia-hook"
    guard_shim = home.root.parent / "bin" / "celestia-guard"
    assert hook_shim.read_text().startswith("#!/bin/sh\nexec ")
    assert hook_shim.read_text().endswith('/apps/hook_app.py "$@"\n')
    assert guard_shim.read_text().endswith("/apps/hook_app.py guard-session-start\n")
    assert stat.S_IMODE(hook_shim.stat().st_mode) == 0o755
    assert stat.S_IMODE(guard_shim.stat().st_mode) == 0o755


def test_should_commit_a_guard_alert_when_one_state_commit_ran_before_it(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    git = FakeGit(refs={"refs/remotes/origin/main": SHA, "refs/remotes/origin/staging": SHA, "HEAD": SHA})
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(git))
    FileWriteJournal(home.write_journal).note("control.json")
    git.changes = [FileChange(".factory/control.json", tracked=True, deleted=False)]
    target.timers["loop"].fire()

    # Act
    result, _ = asyncio.run(
        _call_while_serving(target, home, "hook.alert", {**ALERT, "request_id": "alert-0002"})
    )
    git.changes = [FileChange(".factory/alerts.jsonl", tracked=True, deleted=False)]
    target.timers["loop"].fire()
    target.executor.shutdown()

    # Assert
    assert result["status"] == "ok"
    assert [change.path for change in git.commits[-1]] == [".factory/alerts.jsonl"]
    assert "restore" not in [call[0] for call in git.calls]


def test_should_answer_the_empty_inbox_when_a_bound_session_calls_agent_inbox(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.inbox", {}))

    # Assert
    assert (result["status"], result["message"], result["data"]) == ("ok", "Nothing waiting", {"items": []})


def test_should_serve_agent_issue_open_with_the_bound_agents_marker_when_a_session_calls_it(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("review-lead", Role.REVIEW_LEAD, GUARD_SESSION, os.getpid(), display_name="Neuvillette")
    )
    github = FakeGitHub()
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(github=github))

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "agent.issue.open",
            {
                "request_id": "review-lead:issue:1",
                "title": "A decision",
                "body": "The reasons.",
                "assign_user": True,
            },
        )
    )

    # Assert
    assert (result["status"], result["data"]) == (
        "ok",
        {"issue": 60, "url": "https://github.com/acme/shop/issues/60"},
    )
    [issued] = github.issued
    assert issued.assignee == "octocat"
    assert issued.body.startswith("**[Neuvillette · Review Lead]**\n\nThe reasons.")
    assert "<!-- factory-agent=review-lead; key=issue:review-lead:" in issued.body


def test_should_serve_agent_escalation_open_with_the_factory_label_when_a_session_calls_it(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "delivery-manager", Role.DELIVERY_MANAGER, GUARD_SESSION, os.getpid(), display_name="Nahida"
        )
    )
    github = FakeGitHub()
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(github=github))
    params = {
        "request_id": "delivery-manager:escalation:1-2:rescue",
        "escalation_kind": "rescue",
        "question": "Should a locked account unlock by itself after 15 minutes?",
        "context": "PR 42 failed review 5 times.",
        "options": ["Unlock after 15 minutes", "Admin unlocks only"],
        "recommendation": "Unlock after 15 minutes",
        "default": "Story 1-2 waits; other Stories go on",
        "default_safe": False,
        "story_id": "1-2",
        "work": "The Factory builds the sign-in page of your shop.",
        "steps": ["Write the code", "Review the code", "You decide", "Merge the code"],
        "current_step": 3,
        "option_effects": [
            "A locked user can sign in again after 15 minutes.",
            "A locked user must ask you.",
        ],
        "recommended_option": 1,
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.escalation.open", params))

    # Assert
    assert result["status"] == "ok"
    assert result["data"]["issue"] == 60
    [issued] = github.issued
    assert issued.labels == ("factory:escalation",)
    assert issued.assignee == "octocat"
    assert issued.body.startswith("**[Nahida · Delivery Manager]**\n\n**What the Factory was doing**")
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    [record] = records.tail("escalations.jsonl", 1)
    assert (record.kind, record.agent) == ("escalation.opened", "delivery-manager")
    assert record.fields["issue"] == 60


def test_should_serve_agent_decision_record_with_a_copy_when_a_session_calls_it(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "delivery-manager", Role.DELIVERY_MANAGER, GUARD_SESSION, os.getpid(), display_name="Nahida"
        )
    )
    github = FakeGitHub()
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(github=github))
    params = {
        "request_id": "delivery-manager:decision:pr-43",
        "subject": "silver-pr",
        "question": "PR 43 touches payments. Merge it?",
        "user_words": "yes",
        "where": "https://github.com/acme/shop/pull/43#pullrequestreview-3001",
        "pr": 43,
        "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
        "approves": True,
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.decision.record", params))

    # Assert
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    [record] = records.tail("decisions.jsonl", 1)
    assert result["status"] == "ok"
    assert result["data"] == {"decision_id": record.id, "copy_url": record.fields["copy_url"]}
    [(number, body, in_reply_to)] = github.commented
    assert (number, in_reply_to) == (43, None)
    assert body.startswith("**[Nahida · Delivery Manager]**\n\n**The User's answer, recorded**")
    assert "<!-- factory-agent=delivery-manager; key=decision:43:" in body
    assert (record.kind, record.agent) == ("decision.recorded", "delivery-manager")
    assert record.fields["approves"] is True
    assert "**Counts as your approval:** yes" in body


def test_should_serve_agent_wiki_write_into_the_labs_folder_when_a_lab_agent_calls_it(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("lab-1-dev", Role.DEV, GUARD_SESSION, os.getpid(), display_name="Lab Dev")
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    params = {
        "request_id": "lab-1-dev:wiki:seed-user",
        "wiki": "lab-1",
        "page": "testing/seed-user.md",
        "text": "# Seed user\n\nShare one.\n",
        "log_line": "testing/seed-user: first page",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.wiki.write", params))

    # Assert
    assert (result["status"], result["data"]) == ("ok", {"path": "labs/lab-1/wiki/testing/seed-user.md"})
    folder = home.factory_root / "labs/lab-1/wiki"
    assert (folder / "testing/seed-user.md").read_text() == "# Seed user\n\nShare one.\n"
    assert (folder / "index.md").read_text() == "# Index\n\n- [testing/seed-user.md](testing/seed-user.md)\n"
    assert len((folder / "log.md").read_text().splitlines()) == 1


def test_should_refuse_cf103_when_an_agent_command_names_the_configured_holdouts_folder(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, GUARD_SESSION, os.getpid(), display_name="Nahida")
    )
    config_directory = install_config(tmp_path / "config", "node")
    factory = config_directory / "factory.toml"
    factory.write_text(factory.read_text().replace('\nholdouts = ""', '\nholdouts = "qa/scenarios"'))
    target = build_runner(home, REPO, config_directory, _outside())
    # The knowledge request checks only `text` and `evidence`, so the topic reaches the socket's own check.
    params = {
        "request_id": "po:wiki-propose:seed-user",
        "slug": "seed-user",
        "topic": "qa/scenarios/HS-1.md",
        "text": "Share the App Validator's seed user.",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.wiki.propose", params))

    # Assert
    assert (result["status"], result["code"]) == ("refused", "CF103")


def test_should_serve_agent_wiki_propose_with_one_record_when_a_bound_session_calls_it(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, GUARD_SESSION, os.getpid(), display_name="Nahida")
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    params = {
        "request_id": "po:wiki-propose:seed-user",
        "slug": "seed-user",
        "topic": "one seed user",
        "text": "Share the App Validator's seed user.",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.wiki.propose", params))

    # Assert
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    [record] = records.tail("wiki-proposals/index.jsonl", 1)
    assert result["status"] == "ok"
    assert result["data"] == {"record_id": record.id, "proposal_path": "wiki-proposals/seed-user.md"}
    assert (record.kind, record.agent) == ("wiki.proposed", "po")
    assert (home.factory_root / "wiki-proposals/seed-user.md").is_file()


def test_should_save_the_messaging_socket_when_a_bound_session_reports_its_start(
    tmp_path, monkeypatch
):  # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    report = {
        "session_id": GUARD_SESSION,
        "pid": os.getpid(),
        "source": "startup",
        "marker": "n-1",
        "messaging_socket": "/private/tmp/claude-501/msg-48211.sock",
        "cwd": "/Users/u/.celestia/acme-shop/work/review-lead",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "hook.session-start", report))

    # Assert
    assert (result["status"], result["data"]) == ("ok", {"decision": "allow"})
    [session] = JsonRegistryRepository(home.sessions_file).sessions()
    assert session.messaging_socket == "/private/tmp/claude-501/msg-48211.sock"


def test_should_ring_one_rung_per_tick_when_an_idle_agent_has_an_old_item(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, DEAD_SESSION, 4321, display_name="Nahida", status=SessionStatus.IDLE)
    )
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    records.append(
        "agents/po/inbox.jsonl",
        Record.create(
            "architect",
            "inbox.item",
            "architect:inbox:item-1",
            {
                "to": "po",
                "item": "help",
                "ref": "0199a6f0-0100-7000-8000-000000000100",
                "summary": "A question waits.",
            },
            datetime.now(UTC) - timedelta(seconds=30),
        ),
    )
    outside = replace(_outside(), claude=FakeIdleClaude(4321))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    target.timers["tick"].fire()
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert
    # The second tick runs inside the 10 s proof window, so the wake sends no second rung.
    assert home.doorbell("po").read_text().splitlines() == [doorbell_line("w-1")]


def test_should_serve_when_the_hook_shims_cannot_be_written(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)

    def refuse(self, runtime_root):
        raise OSError(f"{self._bin_folder} is not writable")

    monkeypatch.setattr(runner_app.FileRuntimeShimsRepository, "install", refuse)

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    result, _ = asyncio.run(_call_while_serving(target, home, "control.status", {}))

    # Assert
    assert result["status"] == "ok"
    assert not (home.root.parent / "bin" / "celestia-guard").exists()


def test_should_serve_when_the_spool_cannot_be_drained(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)

    def refuse(self):
        raise FactoryError(ErrorCode.LOCK_TIMEOUT)

    monkeypatch.setattr(SpoolFileApi, "drain", refuse)

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    result, _ = asyncio.run(_call_while_serving(target, home, "control.status", {}))

    # Assert
    assert result["status"] == "ok"
    assert not home.factory_root.exists()


def test_should_log_one_runner_sleep_and_resume_the_dead_session_when_the_tick_sees_a_sleep_gap(
    tmp_path,
):
    # Arrange
    monkeypatch_home = FactoryHome(tmp_path / "h")
    clock = FakeClock()
    tools_run = FakeRun(ToolsAnswer())
    _deploy(monkeypatch_home)
    target = build_runner(
        monkeypatch_home,
        REPO,
        install_config(tmp_path / "config", "node"),
        _outside(
            FakeGit(
                refs={"refs/remotes/origin/main": SHA, "origin/staging": SHA, "HEAD": SHA},
                remotes={tmp_path / "h" / "gate": REPO.url},
            ),
            tools_run,
            clock=lambda records: clock,
        ),
    )
    target.timers["tick"].fire()
    JsonRegistryRepository(monkeypatch_home.sessions_file).save(
        make_session(
            "po",
            Role.PO,
            DEAD_SESSION,
            4321,
            display_name="Nahida",
            window_id="%1",
            started_at=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
        )
    )
    transcript = transcript_path(
        FactoryHome(tmp_path / "h").claude_config, FactoryHome(tmp_path / "h").work / "po", DEAD_SESSION
    )
    transcript.parent.mkdir(parents=True)
    transcript.write_text("{}\n")

    # Act
    clock.move(timedelta(hours=1), timedelta(seconds=5))
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert
    records = JsonlRecordRepository(
        monkeypatch_home.factory_root, FileWriteJournal(monkeypatch_home.write_journal), JsonschemaValidator()
    )
    [sleep] = records.records("runner/sleeps.jsonl")
    assert sleep.kind == "runner.sleep"
    assert (sleep.fields["from"], sleep.fields["to"], sleep.fields["seconds"]) == (
        "2026-11-02T09:00:00Z",
        "2026-11-02T10:00:00Z",
        3600,
    )
    assert [
        (record.kind, record.fields.get("end_reason"))
        for record in records.tail("agents/po/sessions.jsonl", 10)
    ] == [("session.ended", "window-closed"), ("session.started", None)]
    [pane] = [argv for argv in tools_run.argvs if PANE_CALLS & set(argv)]
    assert pane[pane.index("--resume") + 1] == DEAD_SESSION


def test_should_hold_and_release_caffeinate_and_warn_once_when_the_loop_runs(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    power = FakePower(battery=True)
    _deploy(home)
    target = build_runner(
        home,
        REPO,
        install_config(tmp_path / "config", "node"),
        _outside(
            FakeGit(
                refs={"refs/remotes/origin/main": SHA, "refs/remotes/origin/staging": SHA, "HEAD": SHA},
                trees={RUNTIME_SPEC: SHA},
            ),
            power=power,
        ),
    )

    # Act
    target.timers["loop"].fire()
    home.factory_root.mkdir(parents=True, exist_ok=True)
    (home.factory_root / "control.json").write_text('{"paused": true}', encoding="utf-8")
    target.timers["loop"].fire()
    target.executor.shutdown()

    # Assert
    assert power.held == [os.getpid()]
    assert power.released == 1
    assert [problem.key for problem in JsonHealthProblemRepository(home.health_file).problems()] == [
        "battery"
    ]


def test_should_sigterm_then_kill_a_session_and_record_its_end_when_the_tick_advances_a_stop(
    tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, DEAD_SESSION, 4321, display_name="Nahida", window_id="%1")
    )
    stops = JsonStopRepository(home.stop_file)
    stops.save(
        Shutdown(
            stopping=True,
            started_at=datetime.now(UTC) - timedelta(minutes=5),
            sessions=(SessionShutdown("po", ShutdownPhase.NOTICE, datetime.now(UTC) - timedelta(minutes=5)),),
        )
    )
    process = FakeProcess()
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(process=process))

    # Act
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert
    assert process.terminated == [4321]
    assert stops.read().session("po").phase is ShutdownPhase.TERM


def test_should_keep_the_pane_and_print_the_end_line_when_the_tick_ends_it_in_a_stop(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, DEAD_SESSION, 4321, display_name="Nahida", window_id="%1")
    )
    JsonStopRepository(home.stop_file).save(
        Shutdown(
            stopping=True,
            started_at=datetime.now(UTC) - timedelta(minutes=5),
            sessions=(
                SessionShutdown(
                    "po",
                    ShutdownPhase.TERM,
                    datetime.now(UTC) - timedelta(minutes=5),
                    term_at=datetime.now(UTC) - timedelta(minutes=4),
                ),
            ),
        )
    )
    run = FakeRun(ToolsAnswer())
    run.respond.session_of["%1"] = DEAD_SESSION
    target = build_runner(
        home, REPO, install_config(tmp_path / "config", "node"), _outside(run=run, process=FakeProcess())
    )

    # Act
    target.timers["tick"].fire()
    target.executor.shutdown()

    # Assert
    [kept] = [argv for argv in run.argvs if "respawn-pane" in argv]
    assert kept[kept.index("-t") + 1] == "%1"
    assert "session ended stop at " in kept[-1]
    assert not any("kill-pane" in argv for argv in run.argvs)


def test_should_pause_with_the_reset_when_a_session_reports_a_rate_limit(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    meter = home.meter / f"{GUARD_SESSION}.json"
    meter.parent.mkdir(parents=True)
    meter.write_text(
        json.dumps(
            {
                "session_id": GUARD_SESSION,
                "cost_usd": 1.0,
                "written_at": "2026-11-02T09:00:00Z",
                "five_hour": {"used_pct": 100.0, "resets_at": 1793635200},
            }
        ),
        encoding="utf-8",
    )
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    store.replace(
        "budget.json",
        {
            "day": "2026-11-02",
            "budget_usd": 80.0,
            "spent_usd": 1.0,
            "by_role": {"review-lead": 1.0},
            "guard": "normal",
            "updated_at": "2026-11-02T09:00:00Z",
        },
    )
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "hook.stop-failure",
            {"session_id": GUARD_SESSION, "error": "rate_limit", "resets_at": "2026-11-02T14:00:00Z"},
        )
    )

    # Assert
    assert (result["status"], result["data"]) == ("ok", {})
    control = store.read("control.json")
    assert control["paused"] is True
    assert control["pause_reason"] == "The plan rate limit was reached; the Factory waits for the reset."
    budget = store.read("budget.json")
    assert budget["guard"] == "rate-limited"
    assert budget["rate_limited_until"] == "2026-11-02T14:00:00Z"
    notices = [
        record
        for record in JsonlRecordRepository(
            home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
        ).records("agents/review-lead/inbox.jsonl")
        if record.kind == "inbox.item"
    ]
    assert [record.fields["item"] for record in notices] == ["notice"]


def test_should_pause_escalate_and_name_the_login_when_the_stop_failure_is_an_authentication_failure(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    github = FakeGitHub()
    outside = replace(_outside(github=github), auth=FakeAuth(logged_in=False))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )

    # Act
    result, _ = asyncio.run(
        _call_while_serving(
            target,
            home,
            "hook.stop-failure",
            {"session_id": GUARD_SESSION, "error": "authentication_failed"},
        )
    )
    # `control.status` is the User's: a caller bound to an Agent session is refused `CF201`.
    JsonRegistryRepository(home.sessions_file).remove("review-lead")
    status, _ = asyncio.run(_call_while_serving(target, home, "control.status", {}))

    # Assert
    assert (result["status"], result["data"]) == ("ok", {})
    control = store.read("control.json")
    assert control["paused"] is True
    assert control["pause_reason"] == REASON_LOGIN
    [problem] = JsonHealthProblemRepository(home.health_file).problems()
    assert problem.key == "claude-login"
    [opened] = [
        record for record in records.records("escalations.jsonl") if record.kind == "escalation.opened"
    ]
    assert opened.agent == "runner"
    assert opened.request_id.startswith("runner:claude-login:")
    assert [issue.title for issue in github.issued] == [LOGIN_QUESTION]
    first = status["data"]["summary"].splitlines()[0]
    assert first.startswith("Paused.")
    assert first.endswith(REASON_LOGIN)


def test_should_resume_without_a_restart_when_the_tick_sees_the_login_back(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    store.replace(
        "control.json",
        {
            "paused": True,
            "holds": [],
            "paused_at": "2026-11-02T09:12:00Z",
            "pause_reason": REASON_LOGIN,
        },
    )
    JsonHealthProblemRepository(home.health_file).add(
        "claude-login", REASON_LOGIN, datetime(2026, 11, 2, 9, 12, tzinfo=UTC)
    )
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    records.append(
        "escalations.jsonl",
        Record.create(
            "runner",
            "escalation.opened",
            "runner:claude-login:2026-11-02T09:12",
            {
                "issue": 57,
                "escalation_kind": "rescue",
                "question": LOGIN_QUESTION,
                "context": "The login was lost.",
                "options": ["I ran `celestia login`", "Leave the Factory paused"],
                "recommendation": "Run `celestia login`.",
                "default": "The Factory stays paused.",
                "default_safe": True,
                "deadline": "2026-11-03T09:12:00Z",
            },
            datetime(2026, 11, 2, 9, 12, tzinfo=UTC),
        ),
    )
    before = [entry.session_id for entry in JsonRegistryRepository(home.sessions_file).sessions()]
    github = FakeGitHub()
    outside = replace(_outside(github=github), auth=FakeAuth(logged_in=True))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    target.timers["tick"].fire()

    # Assert
    assert store.read("control.json")["paused"] is False
    assert JsonHealthProblemRepository(home.health_file).problems() == []
    assert github.closed == [57]
    assert [(number, "The login is back" in body) for number, body, _ in github.commented] == [(57, True)]
    [closed] = [
        record for record in records.records("escalations.jsonl") if record.kind == "escalation.closed"
    ]
    assert closed.fields["outcome"] == LOGIN_RESUMED
    after = [entry.session_id for entry in JsonRegistryRepository(home.sessions_file).sessions()]
    assert after == before


def test_should_keep_the_user_pause_when_the_login_comes_back(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    store.replace(
        "control.json",
        {
            "paused": True,
            "holds": [],
            "paused_at": "2026-11-02T09:12:00Z",
            "pause_reason": "User asked",
        },
    )
    JsonHealthProblemRepository(home.health_file).add(
        "claude-login", REASON_LOGIN, datetime(2026, 11, 2, 9, 12, tzinfo=UTC)
    )
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    records.append(
        "escalations.jsonl",
        Record.create(
            "runner",
            "escalation.opened",
            "runner:claude-login:2026-11-02T09:12",
            {
                "issue": 57,
                "escalation_kind": "rescue",
                "question": LOGIN_QUESTION,
                "context": "The login was lost.",
                "options": ["I ran `celestia login`", "Leave the Factory paused"],
                "recommendation": "Run `celestia login`.",
                "default": "The Factory stays paused.",
                "default_safe": True,
                "deadline": "2026-11-03T09:12:00Z",
            },
            datetime(2026, 11, 2, 9, 12, tzinfo=UTC),
        ),
    )
    outside = replace(_outside(github=FakeGitHub()), auth=FakeAuth(logged_in=True))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    target.timers["tick"].fire()

    # Assert
    control = store.read("control.json")
    assert control["paused"] is True
    assert control["pause_reason"] == "User asked"
    assert JsonHealthProblemRepository(home.health_file).problems() == []
    closed = [record for record in records.records("escalations.jsonl") if record.kind == "escalation.closed"]
    assert len(closed) == 1


def test_should_keep_the_plan_pause_as_a_login_pause_when_the_reset_arrives_logged_out(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    store.replace(
        "control.json",
        {
            "paused": True,
            "holds": [],
            "paused_at": "2026-11-02T09:00:00Z",
            "pause_reason": REASON,
        },
    )
    store.replace(
        "budget.json",
        {
            "day": "2026-11-02",
            "budget_usd": 80.0,
            "spent_usd": 1.0,
            "by_role": {},
            "guard": "rate-limited",
            "rate_limited_until": "2026-11-02T09:05:00Z",
            "updated_at": "2026-11-02T09:00:00Z",
        },
    )
    JsonHealthProblemRepository(home.health_file).add(
        "claude-login", REASON_LOGIN, datetime(2026, 11, 2, 9, 6, tzinfo=UTC)
    )
    outside = replace(_outside(), auth=FakeAuth(logged_in=False))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    target.timers["tick"].fire()
    status, _ = asyncio.run(_call_while_serving(target, home, "control.status", {}))

    # Assert
    assert store.read("control.json")["pause_reason"] == REASON_LOGIN
    first = status["data"]["summary"].splitlines()[0]
    assert first.startswith("Paused.")
    assert first.endswith(REASON_LOGIN)


def test_should_keep_the_login_pause_when_the_tick_sees_the_login_back_under_a_plan_wait(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    store.replace(
        "control.json",
        {
            "paused": True,
            "holds": [],
            "paused_at": "2026-11-02T09:00:00Z",
            "pause_reason": REASON_LOGIN,
        },
    )
    store.replace(
        "budget.json",
        {
            "day": "2026-11-02",
            "budget_usd": 80.0,
            "spent_usd": 1.0,
            "by_role": {},
            "guard": "rate-limited",
            "rate_limited_until": "2099-01-01T00:00:00Z",
            "updated_at": "2026-11-02T09:00:00Z",
        },
    )
    JsonHealthProblemRepository(home.health_file).add(
        "claude-login", REASON_LOGIN, datetime(2026, 11, 2, 9, 6, tzinfo=UTC)
    )
    outside = replace(_outside(), auth=FakeAuth(logged_in=True))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    target.timers["tick"].fire()
    status, _ = asyncio.run(_call_while_serving(target, home, "control.status", {}))

    # Assert
    control = store.read("control.json")
    assert (control["paused"], control["pause_reason"]) == (True, REASON)
    budget = Budget.from_document(store.read("budget.json"))
    assert claim_refusal(budget, paused=control["paused"]) is not None
    lines = status["data"]["summary"].splitlines()
    assert lines[0].endswith(REASON)
    assert "Guard on: rate limited" in lines[1]


def test_should_pause_for_the_login_when_the_tick_resets_a_plan_wait_logged_out(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    store.replace(
        "control.json",
        {
            "paused": True,
            "holds": [],
            "paused_at": "2026-11-02T09:00:00Z",
            "pause_reason": REASON,
        },
    )
    store.replace(
        "budget.json",
        {
            "day": "2026-11-02",
            "budget_usd": 80.0,
            "spent_usd": 1.0,
            "by_role": {},
            "guard": "rate-limited",
            "rate_limited_until": "2026-11-02T09:05:00Z",
            "updated_at": "2026-11-02T09:00:00Z",
        },
    )
    outside = replace(_outside(), auth=FakeAuth(logged_in=False))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    target.timers["tick"].fire()
    status, _ = asyncio.run(_call_while_serving(target, home, "control.status", {}))

    # Assert
    assert store.read("control.json")["pause_reason"] == REASON_LOGIN
    first = status["data"]["summary"].splitlines()[0]
    assert first.startswith("Paused.")
    assert first.endswith(REASON_LOGIN)


def test_should_name_the_login_over_a_plan_pause_and_keep_the_plan_guard(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))
    store.replace(
        "control.json",
        {
            "paused": True,
            "holds": [],
            "paused_at": "2026-11-02T09:00:00Z",
            "pause_reason": REASON,
        },
    )
    store.replace(
        "budget.json",
        {
            "day": "2026-11-02",
            "budget_usd": 80.0,
            "spent_usd": 1.0,
            "by_role": {},
            "guard": "rate-limited",
            "rate_limited_until": "2099-01-01T00:00:00Z",
            "five_hour": {"used_pct": 100.0, "resets_at": "2099-01-01T00:00:00Z"},
            "updated_at": "2026-11-02T09:00:00Z",
        },
    )
    outside = replace(_outside(), auth=FakeAuth(logged_in=False))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    asyncio.run(
        _call_while_serving(
            target,
            home,
            "hook.stop-failure",
            {"session_id": GUARD_SESSION, "error": "authentication_failed"},
        )
    )
    JsonRegistryRepository(home.sessions_file).remove("review-lead")
    status, _ = asyncio.run(_call_while_serving(target, home, "control.status", {}))

    # Assert
    assert store.read("control.json")["pause_reason"] == REASON_LOGIN
    budget = Budget.from_document(store.read("budget.json"))
    assert claim_refusal(budget, paused=False) == PLAN_LIMIT
    first = status["data"]["summary"].splitlines()[0]
    assert first.endswith(REASON_LOGIN)


def test_should_sum_the_meter_files_into_budget_when_the_tick_runs(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    meter = home.meter / f"{GUARD_SESSION}.json"
    meter.parent.mkdir(parents=True)
    meter.write_text(
        json.dumps(
            {
                "session_id": GUARD_SESSION,
                "cost_usd": 12.5,
                "written_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
            }
        ),
        encoding="utf-8",
    )
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())
    store = JsonSnapshotRepository(home.factory_root, FileWriteJournal(home.write_journal))

    # Act
    target.timers["tick"].fire()

    # Assert
    budget = store.read("budget.json")
    assert budget["spent_usd"] == 12.5
    assert budget["by_role"] == {"review-lead": 12.5}
    assert budget["guard"] == "normal"
    assert budget["budget_usd"] == 25.0


def test_should_name_the_deploy_this_runner_started_from_when_it_runs_one(tmp_path, monkeypatch):
    # Arrange
    home = FactoryHome(tmp_path)
    runtime = tmp_path / "runtime" / SHA
    runtime.mkdir(parents=True)
    monkeypatch.setattr(runner_app, "RUNTIME", runtime)
    target = runner_app._running_runtime_sha

    # Act
    result = target(home)

    # Assert
    assert result == SHA


def test_should_name_no_deploy_when_the_runner_runs_from_a_checkout(tmp_path, monkeypatch):
    # Arrange
    home = FactoryHome(tmp_path)
    monkeypatch.setattr(runner_app, "RUNTIME", tmp_path / "checkout" / "runtime" / "celestia")
    target = runner_app._running_runtime_sha

    # Act
    result = target(home)

    # Assert
    assert result is None


class LiveSessionAnswer(ToolsAnswer):
    """`claude agents --json` with one live idle session at `pid`, so the tick keeps it."""

    def __init__(self, pid, session_id):
        super().__init__()
        self.pid = pid
        self.session_id = session_id

    def __call__(self, argv):
        if argv[1:] == ["agents", "--json"]:
            return (
                0,
                json.dumps(
                    [{"sessionId": self.session_id, "name": "Nahida", "pid": self.pid, "status": "idle"}]
                ),
                "",
            )
        return super().__call__(argv)


def test_should_build_the_launchd_api_with_the_reload_and_stop_records(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")

    # Act
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())
    target.executor.shutdown()

    # Assert
    [(_arguments, options)] = LAUNCHD_CALLS
    assert options["reload_file"] == home.reload_file
    assert options["stop_file"] == home.stop_file


def test_should_reload_the_running_runner_into_the_deployed_tree_when_the_loop_ends(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    home = FactoryHome(Path("h"))
    old_sha, new_sha = "a" * 40, "b" * 40
    old_tree = tmp_path / "h" / "runtime" / old_sha
    old_tree.parent.mkdir(parents=True)
    old_tree.symlink_to(RUNTIME)
    new_tree = tmp_path / "h" / "runtime" / new_sha
    (new_tree / "celestia" / "apps").mkdir(parents=True)
    (new_tree / "celestia" / "apps" / "runner_app.py").write_text("")
    (new_tree / "VERSION").write_text("0.1.0\n")
    marker = new_tree / "RELOAD_MARKER"
    marker.write_text("9.13\n")
    home.registry.mkdir(parents=True)
    home.runtime_record.write_text(
        json.dumps({"sha": new_sha, "digest": tree_digest(new_tree), "deployed_at": "2026-12-05T00:00:00Z"})
    )
    monkeypatch.setattr(runner_app, "RUNTIME", old_tree)
    entry = make_session(
        "po",
        Role.PO,
        "8d7c2f10-3a4b-4c5d-8e9f-01a2b3c4d5e6",
        4242,
        display_name="Nahida",
        runtime_sha=old_sha,
        status=SessionStatus.IDLE,
    )
    JsonRegistryRepository(home.sessions_file).save(entry)
    config = install_config(tmp_path / "config", "node")
    mock_launchd = FakeRunnerLaunchd()
    target = build_runner(
        home,
        REPO,
        config,
        _outside(
            run=FakeRun(LiveSessionAnswer(4242, "8d7c2f10-3a4b-4c5d-8e9f-01a2b3c4d5e6")),
            process=FakeProcess(commands={4242: "claude"}),
        ),
        launchd=mock_launchd,
    )

    # Act: the live session still runs the old tree, so the first loop reloads nothing.
    target.timers["loop"].fire()

    # Assert
    assert mock_launchd.jobs == []

    # Act: the session ends, so the next loop reloads into the deploy.
    JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    ).append(
        f"{agent_dir('po')}/sessions.jsonl",
        Record.create(
            "runner",
            "session.ended",
            session_end_request_id(entry),
            session_end_fields(entry, "window-closed", False),
            datetime.now(UTC),
        ),
    )
    target.timers["loop"].fire()

    # Assert
    [job] = mock_launchd.jobs
    assert job.program_arguments[3] == str(new_tree / "celestia" / "apps" / "runner_app.py")
    assert Path(job.program_arguments[3]).is_file()
    assert mock_launchd.reloads == [(job.label, Path(f"/plist/{job.label}.plist"))]
    assert target.timers["loop"].entries[-1].name == "control.restart-runner"
    [reloaded] = JsonRegistryRepository(home.sessions_file).sessions()
    assert reloaded.pid == 4242

    # The child's reboot starts the next process from the deployed tree; it reads the same registry.
    JsonRegistryRepository(home.sessions_file).save(
        replace(entry, runtime_sha=new_sha, status=SessionStatus.BUSY)
    )
    monkeypatch.setattr(runner_app, "RUNTIME", new_tree)
    second = build_runner(
        home,
        REPO,
        config,
        _outside(
            run=FakeRun(LiveSessionAnswer(4242, "8d7c2f10-3a4b-4c5d-8e9f-01a2b3c4d5e6")),
            process=FakeProcess(commands={4242: "claude"}),
        ),
        launchd=FakeRunnerLaunchd(),
    )
    second.timers["tick"].fire()
    result, _ = asyncio.run(_call_while_serving(second, home))

    # Assert
    assert result["data"]["runtime_sha"] == new_sha
    assert marker.read_text() == "9.13\n"
    [session] = JsonRegistryRepository(home.sessions_file).sessions()
    assert (session.agent_id, session.session_id, session.pid, session.status) == (
        "po",
        "8d7c2f10-3a4b-4c5d-8e9f-01a2b3c4d5e6",
        4242,
        SessionStatus.IDLE,
    )


class PlanPullGitHub(FakeGitHub):
    """A Plan PR at the asked SHA: the merge reads it, finds no Decision Record, and refuses."""

    def read_pr(self, number):
        return PullRequestState(
            number,
            f"https://github.com/acme/shop/pull/{number}",
            SHA,
            "plan/epic-3",
            "staging",
            "OPEN",
            None,
            "3: the plan",
        )


class StoryPullGitHub(FakeGitHub):
    """A Story PR at the asked SHA with no grade record: the merge reads it and refuses `CF403`."""

    def read_pr(self, number):
        return PullRequestState(
            number,
            f"https://github.com/acme/shop/pull/{number}",
            SHA,
            "story/5-7-gold-prs",
            "staging",
            "OPEN",
            None,
            "Gold PRs merge",
        )


def test_should_serve_agent_request_and_refuse_cf401_when_a_bound_dm_merges_without_a_record(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "delivery-manager", Role.DELIVERY_MANAGER, GUARD_SESSION, os.getpid(), display_name="Nahida"
        )
    )
    target = build_runner(
        home, REPO, install_config(tmp_path / "config", "node"), _outside(github=PlanPullGitHub())
    )
    params = {
        "request_id": "delivery-manager:request:merge:51:b7e2",
        "action": "merge",
        "pr": 51,
        "sha": SHA,
        "work_unit": "epic-3",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.request", params))

    # Assert
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    requests = records.tail("requests.jsonl", 10)
    assert result["status"] == "ok", result
    assert result["data"] == {
        "request_record_id": requests[0].id,
        "state": "accepted",
        "code": "CF401",
    }
    assert [record.kind for record in requests] == ["request.submitted", "request.refused"]
    assert requests[1].fields["code"] == "CF401"


def test_should_refuse_cf611_when_a_bound_dm_asks_for_an_action_no_story_built(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "delivery-manager", Role.DELIVERY_MANAGER, GUARD_SESSION, os.getpid(), display_name="Nahida"
        )
    )
    monkeypatch.setattr(
        execute_request_usecase,
        "BUILT_ACTIONS",
        tuple(action for action in execute_request_usecase.BUILT_ACTIONS if action != "sync-staging"),
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    params = {
        "request_id": "delivery-manager:request:sync-staging:51:b7e2",
        "action": "sync-staging",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.request", params))

    # Assert
    assert (result["status"], result["code"]) == ("failed", "CF611")
    assert "`request sync-staging`" in result["message"]


def test_should_inject_the_snapshot_store_into_the_build_result_read(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)

    # Act
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())

    # Assert
    controller = target.server._methods["hook.stop"].__self__
    assert isinstance(controller._read_build_result._snapshots, JsonSnapshotRepository)


def test_should_serve_agent_holdout_result_and_write_one_record_when_a_validator_records_it(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("lab-1-validator", Role.VALIDATOR, GUARD_SESSION, os.getpid(), display_name="Ganyu")
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    ).append(
        "runs/4-7/state.jsonl",
        Record.create(
            "lab-1-validator",
            "run.state-changed",
            "lab-1-validator:run:4-7:validating:1",
            {"story_id": "4-7", "from": "building", "to": "validating", "lab_id": "lab-1"},
            datetime.now(UTC),
        ),
    )
    params = {
        "request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e",
        "target": "story",
        "story_id": "4-7",
        "scenario_id": "HS-07",
        "sha": SHA,
        "result": "pass",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.holdout.result", params))

    # Assert
    assert (result["status"], result["code"]) == ("ok", "CF000")
    assert result["data"]["record_id"]
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    [record] = records.records("runs/4-7/holdouts.jsonl")
    assert (record.agent, record.fields["scenario_id"], record.fields["result"]) == (
        "lab-1-validator",
        "HS-07",
        "pass",
    )


def test_should_refuse_cf201_when_a_dev_session_records_a_holdout_result(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("lab-1-dev", Role.DEV, GUARD_SESSION, os.getpid(), display_name="Ganyu")
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    params = {
        "request_id": "lab-1-dev:holdout:4-7:HS-07:3f9a1c2b7d4e",
        "target": "story",
        "story_id": "4-7",
        "scenario_id": "HS-07",
        "sha": SHA,
        "result": "pass",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.holdout.result", params))

    # Assert
    assert (result["status"], result["code"]) == ("refused", "CF201")
    assert not (home.factory_root / "runs" / "4-7" / "holdouts.jsonl").exists()


def test_should_post_one_comment_review_and_write_the_verdict_when_a_review_lead_sends_back(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("review-lead", Role.REVIEW_LEAD, GUARD_SESSION, os.getpid(), display_name="Aether")
    )
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    records.append(
        "runs/4-2/state.jsonl",
        Record.create(
            "lab-1-validator",
            "run.state-changed",
            "seed:4-2:validating",
            {"story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": SHA},
            datetime.now(UTC),
        ),
    )
    records.append(
        "runs/4-2/holdouts.jsonl",
        Record.create(
            "lab-1-validator",
            "holdout.result",
            "seed:4-2:HS-07",
            {"target": "story", "scenario_id": "HS-07", "sha": SHA, "result": "pass", "story_id": "4-2"},
            datetime.now(UTC),
        ),
    )
    github = FakeGitHub(checks=(CheckRun("factory-quality", "completed", "success"),), head_sha=SHA)
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside(github=github))
    params = {
        "request_id": "review-lead:verdict:42:3f9a1c2b7d4e",
        "story_id": "4-2",
        "pr": 42,
        "sha": SHA,
        "verdict": "send-back",
        "summary": "Send back: 1 finding.",
        "findings": [
            {
                "path": "src/auth/lock.py",
                "line": 18,
                "severity": "blocking",
                "cites": "PRD FR-12 AC2",
                "text": "The lock never ends.",
            }
        ],
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.review.verdict", params))

    # Assert
    assert (result["status"], result["code"]) == ("ok", "CF000")
    assert result["data"] == {
        "verdict_path": f"reviews/42/{SHA}.json",
        "review_url": "https://github.com/acme/shop/pull/42#pullrequestreview-1000",
    }
    [(number, review)] = github.reviewed
    assert number == 42
    assert review.body == "Send back: 1 finding."
    assert [(comment.path, comment.line) for comment in review.comments] == [("src/auth/lock.py", 18)]
    written = json.loads((home.factory_root / "reviews" / "42" / f"{SHA}.json").read_text(encoding="utf-8"))
    assert (written["verdict"], written["findings"][0]["n"]) == ("send-back", 1)
    assert written["findings"][0]["comment_id"] == 1001
    [item] = [
        record
        for record in records.records("agents/delivery-manager/inbox.jsonl")
        if record.kind == "inbox.item"
    ]
    assert dict(item.fields) == {
        "to": "delivery-manager",
        "item": "verdict",
        "ref": f"reviews/42/{SHA}.json",
        "summary": "Review verdict: send-back, 1 finding.",
    }


class BlueprintPullGitHub(FakeGitHub):
    """An open Blueprint Change PR at SHA that changes one file of the product's own design folder."""

    def __init__(self):
        super().__init__()
        self.grades = []

    def read_pr(self, number):
        url = f"https://github.com/acme/shop/pull/{number}"
        return PullRequestState(
            number, url, SHA, "blueprint/lock", "main", "OPEN", None, "The lock", by_factory=True
        )

    def pull_paths(self, number):
        return ("docs/designs/a.md",)

    def pull_comments(self, number):
        return ()

    def bot_login(self):
        return "celestia-factory[bot]"

    def set_grade_label(self, number, grade):
        self.grades.append((number, grade))


def _review_blueprint(tmp_path, monkeypatch, agent_id, role):
    """One `agent.blueprint.review` of that Agent through the built runner: the answer, GitHub, the file."""
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(agent_id, role, GUARD_SESSION, os.getpid(), display_name="Asmoday")
    )
    config_directory = install_config(tmp_path / "config", "node")
    factory = config_directory / "factory.toml"
    factory.write_text(factory.read_text().replace("\ndesign = []", '\ndesign = ["docs/designs/**"]'))
    github = BlueprintPullGitHub()
    target = build_runner(home, REPO, config_directory, _outside(github=github))
    params = {
        "request_id": f"{agent_id}:blueprint-review:81:3f9a1c2b7d4e",
        "pr": 81,
        "sha": SHA,
        "result": "fits",
        "before": "A lock had no end.",
        "after": "A lock ends after 15 minutes.",
        "why": "You asked for it.",
        "diagram": "flowchart LR\n    A --> B",
    }
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.blueprint.review", params))
    return result, github, home.factory_root / "blueprint-reviews" / "81" / f"{SHA}.json"


def test_should_store_the_review_and_comment_as_the_director_when_the_product_names_its_design_folder(
    tmp_path, monkeypatch
):
    # Arrange
    director = ("operations-director", Role.OPERATIONS_DIRECTOR)

    # Act
    result, github, path = _review_blueprint(tmp_path, monkeypatch, *director)

    # Assert
    assert result["status"] == "ok", result
    assert (result["data"]["grade"], github.grades) == ("gold", [(81, "gold")])
    written = json.loads(path.read_text(encoding="utf-8"))
    assert (written["kind"], written["after"]) == ("blueprint.review", "A lock ends after 15 minutes.")
    [(number, body, _)] = github.commented
    assert (number, "Asmoday" in body) == (81, True)


def test_should_refuse_cf201_and_write_nothing_when_another_role_reviews_a_blueprint_change(
    tmp_path, monkeypatch
):
    # Arrange
    manager = ("delivery-manager", Role.DELIVERY_MANAGER)

    # Act
    result, github, path = _review_blueprint(tmp_path, monkeypatch, *manager)

    # Assert
    assert (result["status"], result["code"]) == ("refused", "CF201")
    assert (path.exists(), github.commented, github.grades) == (False, [], [])


def test_should_answer_the_worktree_list_when_a_bound_po_session_calls_it(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, GUARD_SESSION, os.getpid(), display_name="Nahida")
    )
    entry = {
        "path": "/home/.celestia/shop/work/lab-1/story-1-2",
        "kind": "story",
        "owner": "lab-1-dev",
        "lab_id": "lab-1",
        "story_id": "1-2",
        "branch": "story/1-2-login-lockout",
        "head": SHA,
        "dirty": True,
    }
    home.factory_root.mkdir(parents=True, exist_ok=True)
    (home.factory_root / "worktrees.json").write_text(
        json.dumps({"updated_at": "2026-11-02T09:12:00Z", "worktrees": [entry]}), encoding="utf-8"
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.worktree.list", {}))
    target.executor.shutdown()

    # Assert
    assert (result["status"], result["code"]) == ("ok", "CF000")
    assert result["data"] == {
        "worktrees": [
            {
                "path": "/home/.celestia/shop/work/lab-1/story-1-2",
                "owner": "lab-1-dev",
                "lab_id": "lab-1",
                "story_id": "1-2",
                "branch": "story/1-2-login-lockout",
                "head": SHA,
                "dirty": True,
            }
        ]
    }


def test_should_refuse_cf201_when_a_po_session_asks_for_a_privileged_request(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session("po", Role.PO, GUARD_SESSION, os.getpid(), display_name="Nahida")
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    params = {"request_id": "po:request:1", "action": "merge", "pr": 51, "sha": SHA, "work_unit": "epic-3"}

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.request", params))

    # Assert
    assert (result["status"], result["code"]) == ("refused", "CF201")


def test_should_read_the_board_pat_from_its_keychain_item_when_the_runner_is_built(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    asked = []
    answers = ["github_pat_board", None]

    def read(self, service, account):
        asked.append((service, account))
        return answers.pop(0)

    monkeypatch.setattr(runner_app.MacosKeychainApi, "read", read)
    captured = []

    def factory(token, renew, board_token):
        captured.append(board_token)
        return FakeGitHub()

    outside = replace(_outside(), github=factory)
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)

    # Act
    [board_token] = captured
    token = board_token()
    missing = board_token()

    # Assert
    assert target is not None
    assert token == "github_pat_board"
    assert missing is None
    assert asked == [("celestia.acme-shop.board-pat", "octocat")] * 2


def test_should_serve_agent_run_set_and_refuse_cf411_when_a_bound_dm_claims_outside_the_plan(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "delivery-manager", Role.DELIVERY_MANAGER, GUARD_SESSION, os.getpid(), display_name="Nahida"
        )
    )
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())
    params = {
        "request_id": "delivery-manager:run:4-2:claimed:1",
        "story_id": "4-2",
        "to": "claimed",
        "lab_id": "lab-1",
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.run.set", params))

    # Assert
    assert (result["status"], result["code"]) == ("refused", "CF411")
    assert "factory-plan.yaml" in result["message"]
    assert not (home.factory_root / "runs" / "4-2" / "state.jsonl").exists()


def test_should_refuse_cf403_when_a_bound_dm_merges_a_story_that_holds_no_grade(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "delivery-manager", Role.DELIVERY_MANAGER, GUARD_SESSION, os.getpid(), display_name="Nahida"
        )
    )
    target = build_runner(
        home, REPO, install_config(tmp_path / "config", "node"), _outside(github=StoryPullGitHub())
    )
    params = {
        "request_id": "delivery-manager:request:merge:51:c4d8",
        "action": "merge",
        "story_id": "5-7",
        "pr": 51,
        "sha": SHA,
    }

    # Act
    result, _ = asyncio.run(_call_while_serving(target, home, "agent.request", params))

    # Assert
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    requests = records.tail("requests.jsonl", 10)
    assert result["status"] == "ok", result
    assert (result["data"]["state"], result["data"]["code"]) == ("accepted", "CF403")
    assert [record.kind for record in requests] == ["request.submitted", "request.refused"]


def test_should_run_one_worker_and_keep_only_control_status_read_only_when_the_runner_is_built(
    tmp_path, monkeypatch
):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)

    # Act
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), _outside())

    # Assert
    assert (target.executor._max_workers, control_module.READ_ONLY_METHODS) == (
        1,
        frozenset({"control.status"}),
    )
    target.executor.shutdown()


def test_should_write_one_readiness_record_when_the_built_loop_entry_runs(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    merge = home.gate / READINESS_WORKTREE
    for name in (
        "README.md",
        ".gitignore",
        ".ai-aftifacts/planning-artifacts/intent/i.md",
        ".ai-aftifacts/planning-artifacts/prds/p.md",
        ".ai-aftifacts/planning-artifacts/architecture/a.md",
        ".ai-aftifacts/planning-artifacts/design/d.md",
        ".github/workflows/ci.yml",
        ".github/pull_request_template.md",
        ".factory-runtime/config/factory.toml",
    ):
        path = merge / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('app_start_command = "npm run dev"\n' if name.endswith("factory.toml") else "x\n")
    git = FakeGit(
        repositories={home.gate, merge},
        refs={"HEAD": SHA, "origin/staging": SHA},
        reset_moves_head=True,
        remotes={home.gate: REPO.url},
    )
    github = FakeGitHub(checks=(CheckRun("factory-quality", "completed", "success", 1),))
    prior = Record.create(
        "runner",
        "grade.readiness",
        "runner:readiness:start:prior",
        {"sha": "1" * 40, "grade": "silver", "trigger": "start", "failed_checks": ["ci-green"]},
        datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
    )
    log = home.factory_root / "grades" / "readiness.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text(json.dumps(prior.to_dict()) + "\n", encoding="utf-8")
    target = build_runner(
        home, REPO, install_config(tmp_path / "config", "node"), _outside(git, github=github)
    )
    entry = next(entry for entry in target.timers["loop"].entries if entry.name == "delivery.readiness")

    # Act
    entry.run()
    target.executor.shutdown()

    # Assert
    written = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [record["kind"] for record in written] == ["grade.readiness", "grade.readiness"]
    assert written[-1]["trigger"] == "merge"
    assert written[-1]["merge_pr"] == 42
    assert ("fetch", home.gate, "token1") in git.calls
    assert ("reset_hard", merge, "origin/staging") in git.calls
    assert not any(call[:2] == ("reset_hard", home.gate / "merge") for call in git.calls)


PLAN_WITH_ONE_READY_UNIT = """\
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
stories:
  - id: 6-1
    unit: epic-6
    title: The Release report
    kind: feature
    depends_on: []
    touches:
      - runtime/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-13
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
"""


def test_should_announce_a_ready_unit_from_the_readiness_worktree_when_the_release_entry_runs(
    tmp_path,
):
    # Arrange
    home = FactoryHome(tmp_path / "h")
    tree = home.gate / READINESS_WORKTREE
    artifacts = tree / ".ai-aftifacts/implementation-artifacts"
    artifacts.mkdir(parents=True)
    (artifacts / "factory-plan.yaml").write_text(PLAN_WITH_ONE_READY_UNIT, encoding="utf-8")
    (artifacts / "spec-6-1-release-report.md").write_text(
        "---\ntitle: '6.1'\nstatus: 'done'\n---\n", encoding="utf-8"
    )
    git = FakeGit(repositories={home.gate, tree}, refs={"HEAD": SHA})
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            "delivery-manager",
            Role.DELIVERY_MANAGER,
            DEAD_SESSION,
            4321,
            display_name="Domain Keeper",
            status=SessionStatus.IDLE,
        )
    )
    outside = replace(_outside(git), claude=FakeIdleClaude(4321))
    target = build_runner(home, REPO, install_config(tmp_path / "config", "node"), outside)
    entry = next(entry for entry in target.timers["loop"].entries if entry.name == "delivery.release")

    # Act
    entry.run()
    target.executor.shutdown()

    # Assert
    records = JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.write_journal), JsonschemaValidator()
    )
    [item] = records.records("agents/delivery-manager/inbox.jsonl")
    assert (item.kind, item.request_id) == ("inbox.item", "runner:release:epic-6:1")
    assert item.fields["ref"] == ".ai-aftifacts/planning-artifacts/epics.md"
    assert SHA[:7] in item.fields["summary"]
    bell = home.doorbell("delivery-manager")
    assert (bell.read_text().splitlines() if bell.exists() else []) == [doorbell_line("w-1")]


def test_should_allow_the_turn_when_turn_done_was_the_outcome(tmp_path, monkeypatch):
    # Arrange
    home = _guard_home(tmp_path, monkeypatch)
    _register_this_process(home)
    target = build_runner(home, REPO, tmp_path / "no-config", _outside())

    # Act
    [done, check], _ = asyncio.run(
        _calls_while_serving(
            target,
            home,
            [
                (
                    "agent.turn.done",
                    {"request_id": "review-lead:turn:1", "reason": "The DM's message was a thank-you."},
                ),
                (
                    "hook.turn-check",
                    {"session_id": GUARD_SESSION, "stop_hook_active": False, "background_tasks": 0},
                ),
            ],
        )
    )
    [entry] = JsonRegistryRepository(home.sessions_file).sessions()
    target.executor.shutdown()

    # Assert
    assert done["status"] == "ok"
    assert check["status"] == "ok"
    assert entry.last_outcome_at is not None
    assert entry.turn_blocks == 0
    # The check allows only because the composed runner passed `note_outcome` to the RPC server: without
    # that callback the turn has no outcome and the answer is a block.
    assert check["data"] == {}
    assert getattr(target.server._on_outcome, "__func__", None) is SessionsController.note_outcome


class StoppedRunner:
    """A runner whose `serve` ends at once: a clean stop, or another runner that holds the socket."""

    def __init__(self, error=None):
        self.error = error

    async def serve(self, stop):
        if self.error is not None:
            raise self.error


@pytest.mark.parametrize(
    ("error", "code"),
    [(None, 0), (RunnerAlreadyRunningError("another runner"), 1)],
    ids=["a stop", "a second runner"],
)
def test_should_forget_the_counted_start_when_the_runner_ends_on_purpose(tmp_path, monkeypatch, error, code):
    # Arrange
    monkeypatch.chdir(tmp_path)  # a relative home keeps the socket path under macOS's 104 bytes
    starts = tmp_path / "home" / "registry" / "runner-starts"
    starts.parent.mkdir(parents=True)
    starts.write_text(f"{SHA} 2\n")
    monkeypatch.setattr(runner_app, "RUNTIME", tmp_path / "home" / "runtime" / SHA)
    monkeypatch.setattr(runner_app, "real_outside_calls", lambda *arguments: None)
    monkeypatch.setattr(runner_app, "build_runner", lambda *arguments: StoppedRunner(error))

    # Act
    result = runner_app.main(["--home", "home", "--repo", "acme/shop"])

    # Assert
    assert (result, starts.exists()) == (code, False)


def test_should_know_its_deploy_when_the_factory_home_is_behind_a_link(tmp_path, monkeypatch):
    # Arrange
    tree = tmp_path / "disk" / "runtime" / SHA
    tree.mkdir(parents=True)
    (tmp_path / "home").symlink_to(tmp_path / "disk")
    monkeypatch.setattr(runner_app, "RUNTIME", tree.resolve())
    target = runner_app._running_runtime_sha

    # Act
    sha = target(FactoryHome(tmp_path / "home"))

    # Assert
    assert sha == SHA
