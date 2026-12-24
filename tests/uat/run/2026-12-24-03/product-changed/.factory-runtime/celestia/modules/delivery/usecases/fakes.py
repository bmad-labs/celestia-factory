"""Test fakes for the delivery use cases."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from celestia.modules.delivery.usecases.grade_readiness_usecase import (
    TREE_CONFIG,
    GradeReadinessUseCase,
)
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH, STAGING_BRANCH
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.types.github_objects import CheckRun, PullRequestState
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STAGING_SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
BLUEPRINT = DEFAULT_LAYOUT.planning_artifacts
BLUEPRINT_FILES = (
    f"{BLUEPRINT}/intent/intent.md",
    f"{BLUEPRINT}/prds/prd-shop/prd.md",
    f"{BLUEPRINT}/architecture/arch-shop/ARCHITECTURE-SPINE.md",
    f"{BLUEPRINT}/architecture/arch-shop/designs/README.md",
)
HOLDOUTS = (f"{DEFAULT_LAYOUT.holdouts_folder}/HS-01.md", f"{DEFAULT_LAYOUT.holdouts_folder}/HS-02.md")
# Every file a Silver repo has, including the graded tree's own config, which `app-start` reads.
READY_FILES = (
    "README.md",
    ".gitignore",
    *BLUEPRINT_FILES,
    *HOLDOUTS,
    ".github/workflows/ci.yml",
    ".github/pull_request_template.md",
    TREE_CONFIG.as_posix(),
)
# The two Gold checks; a start grade proves neither, and the loop grade proves both.
GOLD_UNPROVEN = ["ci-green", "holdouts-on-staging"]


class FakeRecords:
    """Keeps every append in memory, with the real request-id contract; `paths` answers the records of one log."""

    def __init__(self) -> None:
        self.appended: list[tuple[str, object]] = []
        self.paths: dict[str, list[object]] = {}
        self._first: dict[tuple[str, str], object] = {}
        self.failures: dict[str, list[Exception]] = {}

    def append(self, path: str, record):
        """Return the first record of a request id, or raise `CF104` when its content differs."""
        pending = self.failures.get(path)
        if pending:
            raise pending.pop(0)
        first = self._first.get((path, record.request_id))
        if first is not None:
            if first.same_content(record):
                return first
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{path}: request id {record.request_id} was used with different input; use a new request id",
            )
        self.appended.append((path, record))
        self.paths.setdefault(path, []).append(record)
        self._first[(path, record.request_id)] = record
        return record

    def records(self, path: str):
        return list(self.paths.get(path, []))

    def tail(self, path: str, count: int):
        return self.paths.get(path, [])[-count:]

    def find_by_request_id(self, path: str, request_id: str):
        return self._first.get((path, request_id))

    def log_paths(self, pattern: str) -> tuple[str, ...]:
        return tuple(path for path in self.paths if PurePosixPath(path).match(pattern))


@dataclass
class FakeBus:
    """Records each command it runs, then raises the next named failure."""

    commands: list = field(default_factory=list)
    failures: list = field(default_factory=list)

    def execute(self, command):
        self.commands.append(command)
        failure = self.failures.pop(0) if self.failures else None
        if failure is not None:
            raise failure


@dataclass
class FakeStagingGitHub:
    """The readiness loop's GitHub reads: the PR of a tip, its merge time, and the tip's check runs."""

    pull: int | None = 42
    pull_error: Exception | None = None
    merged_at: str | None = "2026-11-02T08:45:00Z"
    checks: tuple[CheckRun, ...] = ()
    checks_error: Exception | None = None
    read_error: Exception | None = None
    head: str = STAGING_SHA
    looked_up: list[str] = field(default_factory=list)
    bases: list[str] = field(default_factory=list)
    checked: list[str] = field(default_factory=list)
    read: list[int] = field(default_factory=list)

    def pull_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> int | None:
        self.looked_up.append(sha)
        self.bases.append(base)
        if self.pull_error is not None:
            raise self.pull_error
        return self.pull

    def merged_pulls_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> tuple[int, ...]:
        self.looked_up.append(sha)
        self.bases.append(base)
        if self.pull_error is not None:
            raise self.pull_error
        return () if self.pull is None else (self.pull,)

    def read_pr(self, number: int) -> PullRequestState:
        self.read.append(number)
        if self.read_error is not None:
            raise self.read_error
        return PullRequestState(
            number,
            f"https://github.com/acme/shop/pull/{number}",
            self.head,
            "story/5-9",
            "staging",
            "closed",
            self.merged_at,
            "5-9: readiness",
        )

    def check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        self.checked.append(sha)
        if self.checks_error is not None:
            raise self.checks_error
        return self.checks


class FakeWorktreeGit:
    """The git reads of one `worktrees.json` refresh: `HEAD` per path and the changes it counts.

    `failures[name]` lists the errors the next calls of `name` raise, so a test can make one read refuse.
    """

    def __init__(self, heads=None, changes=None, failures=None):
        self.heads = dict(heads or {})
        self.changes = dict(changes or {})
        self.failures = dict(failures or {})
        self.calls = []

    def _call(self, name, path):
        self.calls.append((name, path))
        pending = self.failures.get(name)
        if pending:
            raise pending.pop(0)

    def ref_sha(self, path, ref):
        self._call("ref_sha", path)
        return self.heads.get(path)

    def status(self, path):
        self._call("status", path)
        return list(self.changes.get(path, ()))


def make_grade_readiness(tree: Path) -> tuple[GradeReadinessUseCase, FakeRecords]:
    """A `GradeReadinessUseCase` over an in-memory record store and a `staging` HEAD of `STAGING_SHA`."""
    records = FakeRecords()
    return (
        GradeReadinessUseCase(
            records,
            FileBlueprintRepository(),
            FakeGit(refs={"HEAD": STAGING_SHA}),
            tree,
            now=lambda: NOW,
        ),
        records,
    )


def ready_tree(root: Path, *, app_start: str = "npm run dev", files: tuple[str, ...] = READY_FILES) -> Path:
    """Write `files` into `root`, and set the tree's own `app_start_command` to `app_start`."""
    for name in files:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# x\n", encoding="utf-8")
    config = root / TREE_CONFIG
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(f'app_start_command = "{app_start}"\n', encoding="utf-8")
    return root


def make_staging_readiness(
    tree: Path,
    github: FakeStagingGitHub,
    *,
    now: datetime = NOW,
    sha: str = STAGING_SHA,
    gate_head: str | None = None,
    remote: str | None = "https://github.com/acme/shop",
    existing_tree: bool = True,
) -> tuple[GradeReadinessUseCase, FakeRecords, FakeGit, FakeBus]:
    """The loop grade over an in-memory store and a gate tree whose `origin/staging` is `sha`."""
    records = FakeRecords()
    git = FakeGit(
        repositories={tree.parent, *({tree} if existing_tree else set())},
        refs={"HEAD": gate_head or sha, REMOTE_STAGING_BRANCH: sha},
        reset_moves_head=True,
        remotes={tree.parent: remote} if remote is not None else {},
    )
    bus = FakeBus()
    return (
        GradeReadinessUseCase(
            records,
            FileBlueprintRepository(),
            git,
            tree,
            github=github,
            app_token=FakeAppToken(),
            bus=bus,
            now=lambda: now,
        ),
        records,
        git,
        bus,
    )


def staging_result(
    records: FakeRecords,
    scenario: str,
    result: str = "pass",
    *,
    sha: str = STAGING_SHA,
    now: datetime = NOW,
):
    """Seed one `holdout.result` for `staging` at `sha`, as the App Validator writes it."""
    return records.append(
        "grades/staging-holdouts.jsonl",
        Record.create(
            "lab-1-validator",
            "holdout.result",
            f"lab-1-validator:holdout:staging:{scenario}:{sha[:12]}",
            {"target": "staging", "scenario_id": scenario, "sha": sha, "result": result},
            now,
        ),
    )


def merged_state(
    records: FakeRecords, story_id: str, pull: int, *, sha: str = STAGING_SHA, now: datetime = NOW
):
    """Seed the `run.state-changed` `merged` record `fix_story_id` reads."""
    return records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create(
            "runner",
            "run.state-changed",
            f"runner:merged-state:{pull}:{sha[:12]}",
            {"story_id": story_id, "from": "merging", "to": "merged", "pr": pull, "sha": sha},
            now,
        ),
    )
