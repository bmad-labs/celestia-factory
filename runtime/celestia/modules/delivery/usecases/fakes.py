"""Test fakes for the delivery use cases."""

from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.usecases.grade_readiness_usecase import (
    TREE_CONFIG,
    GradeReadinessUseCase,
)
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STAGING_SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
BLUEPRINT = ".ai-aftifacts/planning-artifacts"
BLUEPRINT_FILES = (
    f"{BLUEPRINT}/intent/intent.md",
    f"{BLUEPRINT}/prds/prd-shop/prd.md",
    f"{BLUEPRINT}/architecture/arch-shop/ARCHITECTURE-SPINE.md",
    f"{BLUEPRINT}/architecture/arch-shop/designs/README.md",
)
# Every file a Silver repo has, including the graded tree's own config, which `app-start` reads.
READY_FILES = (
    "README.md",
    ".gitignore",
    *BLUEPRINT_FILES,
    ".github/workflows/ci.yml",
    ".github/pull_request_template.md",
    TREE_CONFIG.as_posix(),
)
# The two Gold checks the runner does not prove yet.
GOLD_UNPROVEN = ["ci-green", "holdouts-on-staging"]


class FakeRecords:
    """Keeps every append in memory; `paths` answers the records of one log."""

    def __init__(self) -> None:
        self.appended: list[tuple[str, object]] = []
        self.paths: dict[str, list[object]] = {}

    def append(self, path: str, record):
        self.appended.append((path, record))
        self.paths.setdefault(path, []).append(record)
        return record

    def tail(self, path: str, count: int):
        return self.paths.get(path, [])[-count:]


def make_grade_readiness(tree: Path) -> tuple[GradeReadinessUseCase, FakeRecords]:
    """A `GradeReadinessUseCase` over an in-memory record store and a `staging` HEAD of `STAGING_SHA`."""
    records = FakeRecords()
    return (
        GradeReadinessUseCase(
            records,
            FileBlueprintRepository(),
            FakeGit(refs={"HEAD": STAGING_SHA}),
            tree,
            lambda: NOW,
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
