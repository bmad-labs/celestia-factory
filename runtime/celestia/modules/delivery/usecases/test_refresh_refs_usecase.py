"""`refresh-refs` against a real repository: a local bare origin stands in for GitHub."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.delivery.usecases.refresh_refs_usecase import RefreshRefsUseCase
from celestia.modules.publishing.usecases.fakes import FakeAppToken
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.rules.blueprint_section import section_hash
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PRD = ".ai-aftifacts/planning-artifacts/prds/prd.md"
PLAN = DEFAULT_LAYOUT.plan_index


def _prd(login="Five tries.", reset="An email link."):
    return f"# PRD\n\n## Login\n\n{login}\n\n## Reset\n\n{reset}\n"


def _plan_text(prd):
    entries = "".join(
        f"  - id: {story}\n"
        "    unit: epic-1\n"
        f"    title: {anchor}\n"
        "    kind: feature\n"
        "    depends_on: []\n"
        '    touches: ["src/x"]\n'
        "    blueprint_refs:\n"
        f"      - doc: {PRD}\n"
        f"        anchor: {anchor}\n"
        f"        sha256: {section_hash(prd, anchor)}\n"
        for story, anchor in (("1-1", "login"), ("1-2", "reset"))
    )
    return (
        "# the plan of the shop\n"
        "version: 1\n"
        "work_units:\n"
        "  - id: epic-1\n"
        "    flow: project\n"
        "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
        "    reason: One design.\n"
        "stories:\n" + entries
    )


class RacingGit(GitCliApi):
    """Another writer pushes `staging` just before each of the first `races` pushes of the runner."""

    def __init__(self, world, races, path, text):
        super().__init__()
        self._world, self._races, self._path, self._text = world, races, path, text
        self.pushes = 0

    def push(self, worktree, branch, token):
        self.pushes += 1
        if self.pushes <= self._races:
            self._world.commit(self._path, f"{self._text}{self.pushes}\n")
        super().push(worktree, branch, token)


class World:
    def __init__(self, folder: Path):
        self.folder = folder
        self.commits = 0
        self.origin = make_origin(folder)
        self.commit(PRD, _prd(), start="main")
        self.commit(PLAN, _plan_text(_prd()))
        self.gate = folder / "gate"
        run_git("clone", "--quiet", str(self.origin), str(self.gate))
        self.target = self.build(GitCliApi())

    def build(self, git):
        return RefreshRefsUseCase(
            git,
            FakeAppToken(),
            YamlPlanRepository(Path("/nonexistent"), PyYamlParser(), JsonschemaValidator()),
            self.gate,
            self.folder / "approve",
        )

    def commit(self, path, text, branch="staging", start="main"):
        self.commits += 1
        return push_change(self.origin, branch, path, text, self.folder / f"scratch{self.commits}", start)

    def refresh(self, sha, *story_ids):
        return self.target.execute(SimpleNamespace(story_ids=story_ids, sha=sha))

    def head(self):
        return run_git("rev-parse", "staging", cwd=self.origin).strip()

    def plan(self):
        return run_git("show", f"staging:{PLAN}", cwd=self.origin)

    def plan_bytes(self):
        """`run_git` reads text, which turns CRLF into LF."""
        command = ["git", "show", f"staging:{PLAN}"]
        return subprocess.run(command, cwd=self.origin, capture_output=True, check=True).stdout


def test_should_write_the_hashes_of_the_named_stories_in_one_commit_when_their_sections_moved(tmp_path):
    # Arrange
    world = World(tmp_path)
    before = world.plan()
    moved = _prd("Three tries.", "A code by email.")
    sha = world.commit(PRD, moved)

    # Act
    outcome, key = world.refresh(sha, "1-1")

    # Assert
    assert world.plan() == before.replace(section_hash(_prd(), "login"), section_hash(moved, "login"))
    assert run_git("rev-parse", "staging~1", cwd=world.origin).strip() == sha
    assert run_git("diff", "--name-only", "staging~1", "staging", cwd=world.origin).split() == [PLAN]
    assert key == f"refresh-refs:{world.head()}"
    assert "1-1" in outcome and "1-2" not in outcome


def test_should_commit_nothing_when_the_plan_already_holds_the_hashes_of_the_sha(tmp_path):
    # Arrange
    world = World(tmp_path)
    sha = world.commit(PRD, _prd("Three tries."))
    world.refresh(sha, "1-1")
    written = world.head()

    # Act
    outcome, _ = world.refresh(sha, "1-1")

    # Assert
    assert world.head() == written
    assert outcome.startswith("nothing to write")


def _moved_again(world):
    sha = world.commit(PRD, _prd("Three tries."))
    world.commit(PRD, _prd("Two tries."))
    return sha, ("1-1",), ErrorCode.STALE_BASE, "login"


def _elsewhere(world):
    sha = world.commit("notes.txt", "x\n", branch="side")
    return sha, ("1-1",), ErrorCode.INPUT_INVALID, "not on the history of `staging`"


def _unknown_sha(world):
    return "f" * 40, ("1-1",), ErrorCode.INPUT_INVALID, "not on the history of `staging`"


def _unknown_story(world):
    sha = world.commit(PRD, _prd("Three tries."))
    return sha, ("1-1", "9-9"), ErrorCode.UNKNOWN_STORY, "9-9"


def _section_gone(world):
    sha = world.commit(PRD, _prd("Three tries."))
    world.commit(PRD, "# PRD\n\n## Login\n\nThree tries.\n")
    return sha, ("1-1", "1-2"), ErrorCode.INPUT_INVALID, "#reset.*Plan PR"


@pytest.mark.parametrize(
    "case",
    [_moved_again, _elsewhere, _unknown_sha, _unknown_story, _section_gone],
    ids=["the section moved", "another branch", "an unknown sha", "an unknown Story", "a section gone"],
)
def test_should_write_nothing_when_the_request_does_not_match_staging(tmp_path, case):
    # Arrange
    world = World(tmp_path)
    sha, story_ids, code, words = case(world)
    before = world.head()

    # Act
    act = lambda: world.refresh(sha, *story_ids)

    # Assert
    with pytest.raises(FactoryError, match=words) as raised:
        act()
    assert raised.value.error_code is code
    assert world.head() == before


def test_should_redo_the_write_once_when_another_push_wins(tmp_path):
    # Arrange
    world = World(tmp_path)
    sha = world.commit(PRD, _prd("Three tries."))
    git = RacingGit(world, 1, "notes.txt", "note ")
    world.target = world.build(git)

    # Act
    world.refresh(sha, "1-1")

    # Assert
    assert git.pushes == 2
    assert section_hash(_prd("Three tries."), "login") in world.plan()
    assert run_git("show", "staging:notes.txt", cwd=world.origin) == "note 1\n"


@pytest.mark.parametrize(
    ("races", "path", "text", "code"),
    [
        (2, "notes.txt", "note ", ErrorCode.PUSH_REJECTED),
        (1, PRD, _prd("Two tries."), ErrorCode.STALE_BASE),
    ],
    ids=["a second rejected push", "the section moved meanwhile"],
)
def test_should_leave_the_plan_when_the_redo_cannot_write(tmp_path, races, path, text, code):
    # Arrange
    world = World(tmp_path)
    before = world.plan()
    sha = world.commit(PRD, _prd("Three tries."))
    world.target = world.build(RacingGit(world, races, path, text))

    # Act
    act = lambda: world.refresh(sha, "1-1")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is code
    assert world.plan() == before


def _one_old_hash_for_two_sections():
    """One Story names both sections with the same old hash, so one text cannot become two."""
    refs = "".join(
        f"      - doc: {PRD}\n        anchor: {anchor}\n        sha256: {'a' * 64}\n"
        for anchor in ("login", "reset")
    )
    head = _plan_text(_prd()).split("stories:\n")[0]
    return head + (
        "stories:\n  - id: 1-1\n    unit: epic-1\n    title: both\n    kind: feature\n"
        f'    depends_on: []\n    touches: ["src/x"]\n    blueprint_refs:\n{refs}'
    )


def _flow_style_story():
    """An entry with no `- id:` line, which the text replacement does not find."""
    head = _plan_text(_prd()).split("stories:\n")[0]
    return head + (
        "stories:\n  - {id: 1-1, unit: epic-1, title: login, kind: feature, depends_on: [], "
        f"touches: [src/x], blueprint_refs: [{{doc: {PRD}, anchor: login, sha256: {'a' * 64}}}]}}\n"
    )


@pytest.mark.parametrize(
    "plan", [_one_old_hash_for_two_sections, _flow_style_story], ids=["one hash twice", "flow style"]
)
def test_should_refuse_cf610_when_the_hashes_alone_cannot_be_changed(tmp_path, plan):
    # Arrange
    world = World(tmp_path)
    world.commit(PLAN, plan())
    sha = world.head()

    # Act
    act = lambda: world.refresh(sha, "1-1")

    # Assert
    with pytest.raises(FactoryError, match="cannot change only the hashes") as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert world.head() == sha


def test_should_keep_each_byte_but_the_hash_when_the_plan_has_crlf_lines(tmp_path):
    # Arrange
    world = World(tmp_path)
    world.commit(PLAN, _plan_text(_prd()).replace("\n", "\r\n"))
    moved = _prd("Three tries.")
    sha = world.commit(PRD, moved)
    before = world.plan_bytes()

    # Act
    world.refresh(sha, "1-1")

    # Assert
    old, new = (section_hash(text, "login").encode() for text in (_prd(), moved))
    assert b"\r\n" in before
    assert world.plan_bytes() == before.replace(old, new)
