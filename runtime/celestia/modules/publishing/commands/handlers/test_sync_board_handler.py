from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from celestia.modules.publishing.commands.handlers.sync_board_handler import SyncBoardHandler
from celestia.modules.publishing.commands.sync_board_command import SyncBoardCommand
from celestia.modules.publishing.usecases.fakes import FakeAppToken
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.types.board import BoardField, BoardProject
from celestia.shared.domain.types.github_objects import Issue, NewIssue
from celestia.shared.files.repositories.json_health_problem_repository import (
    JsonHealthProblemRepository,
)
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
TOKEN = "ghs_secret"
PLAN_INDEX = ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
EPICS = ".ai-aftifacts/planning-artifacts/epics.md"
SPEC = ".ai-aftifacts/specs/spec-password-reset/SPEC.md"
STORIES_FILE = ".ai-aftifacts/specs/spec-password-reset/stories.yaml"
BOARD = "board.json"
PROBLEM = "board:sync"
SHA = "9f2c" * 16
EPIC_LABEL = "epic-3 · Hand over a Blueprint, get an approved plan on GitHub"
PLAN_TEXT = f"""version: 1
work_units:
  - id: epic-3
    flow: project
    path: {EPICS}
    reason: Several Stories share one design.
  - id: spec-password-reset
    flow: quick
    path: {SPEC}
    reason: One small, self-contained requirement.
stories:
  - id: 3-5
    unit: epic-3
    title: Read-back, Plan PR and the User's approval
    kind: feature
    depends_on: []
    touches: ["runtime/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-5
        sha256: {SHA}
  - id: 3-6
    unit: epic-3
    title: The plan on the GitHub Progress Board
    kind: feature
    depends_on: ["3-5"]
    touches: ["runtime/celestia/modules/publishing/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-6
        sha256: {SHA}
  - id: password-reset.1
    unit: spec-password-reset
    title: Reset password by email link
    kind: feature
    depends_on: ["3-6"]
    touches: ["src/auth/reset/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-14
        sha256: {SHA}
"""
GROWN_PLAN_TEXT = (
    PLAN_TEXT
    + f"""  - id: password-reset.2
    unit: spec-password-reset
    title: Expire the link
    kind: feature
    depends_on: ["password-reset.1"]
    touches: ["src/auth/reset/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-14
        sha256: {SHA}
"""
)
EPICS_TEXT = """# Epic List

### Epic 3: Hand over a Blueprint, get an approved plan on GitHub

The User points the Factory at a Blueprint.

### Story 3.5: Read-back, Plan PR and the User's approval

As the User,
I want the plan read back to me before it merges.

### Story 3.6: The plan on the GitHub Progress Board

As the User,
I want every Epic and Story to show on my board.
"""
SPEC_TEXT = """# Password reset by email

Why it exists.
"""
STORIES_TEXT = """- id: "1"
  title: Reset password by email link
  description: >-
    Send a one-use link to the User's email.
"""
BROKEN_PLAN = "version: 1\nwork_units: []\nstories: []\n"
TEN_PLAN = f"""version: 1
work_units:
  - id: epic-3
    flow: project
    path: {EPICS}
    reason: Several Stories share one design.
stories:
  - id: 3-1
    unit: epic-3
    title: The first Story
    kind: feature
    depends_on: []
    touches: ["runtime/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-1
        sha256: {SHA}
  - id: 3-10
    unit: epic-3
    title: The tenth Story
    kind: feature
    depends_on: ["3-1"]
    touches: ["runtime/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-1
        sha256: {SHA}
"""


class _Journal:
    def note(self, path):
        pass


@dataclass
class FakeConfig:
    login: str = "tannt"
    number: int = 3
    owner: str | None = None

    def load(self):
        return SimpleNamespace(
            factory=SimpleNamespace(
                user_github_login=self.login, board_owner=self.owner, board_project_number=self.number
            )
        )


def _project(*, epic: bool = True, order: bool = True, status: bool = True) -> BoardProject:
    fields = []
    if status:
        fields.append(BoardField("Status", "PVTSSF_status", {"Planned": "f75ad846"}))
    if epic:
        fields.append(BoardField("Epic", "PVTF_epic", {}))
    if order:
        fields.append(BoardField("Order", "PVTF_order", {}))
    return BoardProject("PVT_project", tuple(fields))


@dataclass
class FakeGitHub:
    """The board and the issues one sync writes, with the lookup the adapter makes: a body holds a key."""

    project: BoardProject = field(default_factory=_project)
    refusal: FactoryError | None = None
    write_refusal: FactoryError | None = None
    complaints: list[str] = field(default_factory=list)
    issues: list[NewIssue] = field(default_factory=list)
    bodies: dict[int, str] = field(default_factory=dict)
    items: list[tuple[str, int, int]] = field(default_factory=list)
    created: list[tuple[str, str]] = field(default_factory=list)
    sets: list[tuple[str, str, str, object]] = field(default_factory=list)
    read_owners: list[str] = field(default_factory=list)

    def board_read(self, owner, number):
        self.read_owners.append(owner)
        if self.refusal is not None:
            raise self.refusal
        if number != 3:
            self.complaints.append(f"board read asked for project {number}")
        return self.project

    def board_create_field(self, owner, number, name, data_type):
        self.created.append((name, data_type))
        return BoardField(name, f"PVTF_{name.lower()}", {})

    def find_issue(self, key):
        """The adapter's own rule: the first Factory issue whose body carries `key`, newest first.

        `gh issue list` answers the newest issue first, so a bare key that is a prefix of a later
        Story's key finds the later Story first. That is what keeps a lookup test able to fail.
        """
        for number, body in sorted(self.bodies.items(), reverse=True):
            if key in body:
                return Issue(number, f"https://github.com/acme/shop/issues/{number}")
        return None

    def open_issue(self, request):
        self.issues.append(request)
        number = 100 + len(self.issues)
        self.bodies[number] = request.body
        return Issue(number, f"https://github.com/acme/shop/issues/{number}")

    def board_add_item(self, owner, number, issue):
        self.items.append((owner, number, issue))
        return f"PVTI_{issue}"

    def board_set(self, item, project_id, field_id, value):
        if self.refusal is not None:
            raise self.refusal
        if self.write_refusal is not None:
            raise self.write_refusal
        self.sets.append((item, project_id, field_id, value))


class FakeRecords:
    """The real store's request-id contract: equal content returns the first, different content is `CF104`."""

    def __init__(self):
        self.records: list[object] = []

    def append(self, path, record):
        first = next((entry for entry in self.records if entry.request_id == record.request_id), None)
        if first is not None:
            if first.same_content(record):
                return first
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{path}: request id {record.request_id} was used with different input; use a new request id",
            )
        self.records.append(record)
        return record


@dataclass
class World:
    origin: Path
    staging: Path
    github: FakeGitHub
    snapshots: JsonSnapshotRepository
    health: JsonHealthProblemRepository
    records: FakeRecords
    target: SyncBoardHandler


def _world(tmp_path, github=None, plan=PLAN_TEXT, number=3, now=lambda: NOW, config=None) -> World:
    origin = make_origin(tmp_path)
    # The Factory's own working branch exists on every installed product repo (AD-7).
    run_git("branch", "staging", "main", cwd=origin)
    push_change(origin, "staging", PLAN_INDEX, plan, tmp_path / "seed-plan")
    push_change(origin, "staging", EPICS, EPICS_TEXT, tmp_path / "seed-epics")
    push_change(origin, "staging", SPEC, SPEC_TEXT, tmp_path / "seed-spec")
    push_change(origin, "staging", STORIES_FILE, STORIES_TEXT, tmp_path / "seed-stories")
    gate = tmp_path / "gate"
    git = GitCliApi()
    git.clone(str(origin), gate, TOKEN)
    git.fetch(gate, TOKEN)
    staging = gate / "merge"
    git.worktree_add_detached(gate, staging, "origin/staging")
    snapshots = JsonSnapshotRepository(tmp_path / "factory", _Journal(), lambda: NOW)
    health = JsonHealthProblemRepository(tmp_path / "health.json", lambda: NOW)
    records = FakeRecords()
    github = github or FakeGitHub()
    target = SyncBoardHandler(
        git,
        FakeAppToken(),
        staging,
        YamlPlanRepository(staging, PyYamlParser(), JsonschemaValidator()),
        github,
        config or FakeConfig(number=number),
        snapshots,
        health,
        records,
        PyYamlParser(),
        now,
    )
    return World(origin, staging, github, snapshots, health, records, target)


def _labels(github) -> list[object]:
    return [value for _, _, field, value in github.sets if field == "PVTF_epic"]


def _orders(github) -> list[object]:
    return [value for _, _, field, value in github.sets if field == "PVTF_order"]


def test_should_open_one_issue_per_story_with_the_story_label_when_the_board_is_empty(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert [issue.title for issue in world.github.issues] == [
        "3-5: Read-back, Plan PR and the User's approval",
        "3-6: The plan on the GitHub Progress Board",
        "password-reset.1: Reset password by email link",
    ]
    assert [issue.labels for issue in world.github.issues] == [("factory:story",)] * 3


def test_should_read_the_board_of_board_owner_when_it_is_set(tmp_path):
    # Arrange
    world = _world(tmp_path, config=FakeConfig(owner="bmad-labs"))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert world.github.read_owners == ["bmad-labs"]
    assert world.snapshots.read(BOARD)["owner"] == "bmad-labs"


def test_should_skip_every_write_when_the_number_is_zero(tmp_path):
    # Arrange
    world = _world(tmp_path, number=0)
    world.health.add(PROBLEM, "an earlier refusal", NOW)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert world.github.read_owners == []
    assert (world.github.issues, world.github.items, world.github.sets) == ([], [], [])
    assert world.github.complaints == []
    assert world.snapshots.read(BOARD) is None
    assert world.health.problems() == []


def test_should_add_each_issue_to_the_configured_project_when_the_sync_runs(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert world.github.items == [("tannt", 3, 101), ("tannt", 3, 102), ("tannt", 3, 103)]
    assert world.github.complaints == []


def test_should_set_the_epic_and_order_fields_for_every_story_when_the_sync_runs(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert _labels(world.github) == [EPIC_LABEL, EPIC_LABEL, "spec-password-reset · Password reset by email"]
    assert _orders(world.github) == [1, 2, 3]
    assert {(item, project) for item, project, _, _ in world.github.sets} == {
        ("PVTI_101", "PVT_project"),
        ("PVTI_102", "PVT_project"),
        ("PVTI_103", "PVT_project"),
    }


def test_should_write_the_board_cache_when_the_sync_runs(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert world.snapshots.read(BOARD) == {
        "owner": "tannt",
        "project_number": 3,
        "project_id": "PVT_project",
        "status_field_id": "PVTSSF_status",
        "status_options": {"Planned": "f75ad846"},
        "epic_field_id": "PVTF_epic",
        "order_field_id": "PVTF_order",
        "items": [
            {"story_id": "3-5", "issue": 101, "item_id": "PVTI_101"},
            {"story_id": "3-6", "issue": 102, "item_id": "PVTI_102"},
            {"story_id": "password-reset.1", "issue": 103, "item_id": "PVTI_103"},
        ],
        "synced_at": "2026-11-02T09:00:00Z",
    }


def test_should_create_the_epic_and_order_fields_when_the_board_has_none(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeGitHub(project=_project(epic=False, order=False)))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert world.github.created == [("Epic", "TEXT"), ("Order", "NUMBER")]
    assert world.snapshots.read(BOARD)["epic_field_id"] == "PVTF_epic"
    assert world.snapshots.read(BOARD)["order_field_id"] == "PVTF_order"
    assert {field for _, _, field, _ in world.github.sets} == {"PVTF_epic", "PVTF_order"}


def test_should_never_set_the_status_field_when_the_sync_runs(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert [field for _, _, field, _ in world.github.sets if field == "PVTSSF_status"] == []


def test_should_leave_the_staging_tree_unchanged_when_the_sync_runs(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert run_git("status", "--porcelain", cwd=world.staging) == ""
    assert (world.staging / EPICS).read_text() == EPICS_TEXT
    assert (world.staging / PLAN_INDEX).read_text() == PLAN_TEXT


def test_should_open_no_second_issue_and_add_no_second_item_when_the_sync_runs_twice(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())
    world.target.execute(SyncBoardCommand())

    # Assert
    assert len(world.github.issues) == 3
    assert [issue for _, _, issue in world.github.items] == [101, 102, 103]
    # Both fields go on every Story on every sync, cached or not: three Stories, two fields, two syncs.
    assert len(world.github.sets) == 12


def test_should_reuse_the_issues_the_bodies_name_when_the_board_cache_is_lost(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(SyncBoardCommand())
    world.snapshots.replace("board.json", {"project_number": 0})

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    # The issues are reused; the item ids were in the lost cache, so each is added again, and GitHub
    # answers an add of a Story it already holds with that same item.
    assert len(world.github.issues) == 3
    assert [issue for _, _, issue in world.github.items][-3:] == [101, 102, 103]
    assert [item["issue"] for item in world.snapshots.read(BOARD)["items"]] == [101, 102, 103]


def test_should_read_the_plan_from_staging_after_the_merge_when_the_gate_is_stale(tmp_path):
    # Arrange
    world = _world(tmp_path)
    push_change(world.origin, "staging", PLAN_INDEX, GROWN_PLAN_TEXT, tmp_path / "merged")

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert [issue.title for issue in world.github.issues][-1] == "password-reset.2: Expire the link"


def test_should_open_the_board_sync_health_problem_when_the_board_write_is_refused(tmp_path):
    # Arrange
    refusal = FactoryError(
        ErrorCode.GITHUB_REJECTED, "gh project: HTTP 403: Resource not accessible by integration"
    )
    world = _world(tmp_path, github=FakeGitHub(refusal=refusal))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert [problem.key for problem in world.health.problems()] == [PROBLEM]
    assert world.snapshots.read(BOARD) is None


MISSING_BOARD = FactoryError(
    ErrorCode.GITHUB_REJECTED,
    "gh project: GraphQL: Could not resolve to a ProjectV2 with the number 3. (organization.projectV2)",
)


def test_should_write_one_board_notice_when_the_board_does_not_exist(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeGitHub(refusal=MISSING_BOARD))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [notice] = world.records.records
    assert notice.request_id == "runner:board-onboarding:3:20261102T090000"
    assert (notice.fields["to"], notice.fields["item"]) == ("delivery-manager", "notice")
    assert "Project 3" in notice.fields["summary"]


def test_should_key_the_notice_by_the_configured_project_when_it_is_not_three(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeGitHub(refusal=MISSING_BOARD), number=7)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [notice] = world.records.records
    assert notice.request_id.startswith("runner:board-onboarding:7:")
    assert "Project 7" in notice.fields["summary"]


def test_should_write_one_notice_when_github_answers_a_project_404(tmp_path):
    # Arrange
    refusal = FactoryError(ErrorCode.GITHUB_REJECTED, "gh project: HTTP 404: Not Found")
    world = _world(tmp_path, github=FakeGitHub(refusal=refusal))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [notice] = world.records.records
    assert notice.request_id.startswith("runner:board-onboarding:3:")


def test_should_write_no_second_notice_on_the_next_sync(tmp_path):
    # Arrange
    clock = SimpleNamespace(now=NOW)
    world = _world(tmp_path, github=FakeGitHub(refusal=MISSING_BOARD), now=lambda: clock.now)
    world.target.execute(SyncBoardCommand())
    clock.now = datetime(2026, 11, 2, 9, 1, tzinfo=UTC)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert len(world.records.records) == 1


def test_should_write_one_new_notice_when_the_board_returns_and_then_disappears_again(tmp_path):
    # Arrange
    clock = SimpleNamespace(now=NOW)
    world = _world(tmp_path, github=FakeGitHub(refusal=MISSING_BOARD), now=lambda: clock.now)
    world.target.execute(SyncBoardCommand())
    world.github.refusal = None
    world.target.execute(SyncBoardCommand())
    assert world.health.problems() == []
    clock.now = datetime(2026, 11, 3, 9, 0, tzinfo=UTC)
    world.github.refusal = MISSING_BOARD

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert len(world.records.records) == 2
    assert world.records.records[0].request_id != world.records.records[1].request_id


def test_should_write_no_board_notice_when_a_board_write_answers_a_project_404(tmp_path):
    # Arrange
    refusal = FactoryError(ErrorCode.GITHUB_REJECTED, "gh project: HTTP 404: Not Found")
    world = _world(tmp_path, github=FakeGitHub(write_refusal=refusal))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [problem] = world.health.problems()
    assert problem.key == PROBLEM
    assert world.records.records == []


def test_should_write_no_board_notice_when_the_sync_fails_for_another_reason(tmp_path):
    # Arrange
    refusal = FactoryError(ErrorCode.GITHUB_REJECTED, "gh project: HTTP 403: Resource not accessible")
    world = _world(tmp_path, github=FakeGitHub(refusal=refusal))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert world.records.records == []


def test_should_name_githubs_message_in_the_health_problem_when_the_board_write_is_refused(tmp_path):
    # Arrange
    refusal = FactoryError(
        ErrorCode.GITHUB_REJECTED, "gh project: HTTP 403: Resource not accessible by integration"
    )
    world = _world(tmp_path, github=FakeGitHub(refusal=refusal))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [problem] = world.health.problems()
    assert "Resource not accessible by integration" in problem.message
    assert world.github.issues == []


def test_should_remove_the_board_sync_health_problem_when_the_sync_succeeds(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.health.add(PROBLEM, "an earlier refusal", NOW)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert world.health.problems() == []


def test_should_open_the_health_problem_when_the_staging_tree_is_missing(tmp_path):
    # Arrange
    world = _world(tmp_path)
    run_git("worktree", "remove", "--force", str(world.staging), cwd=world.staging.parent)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [problem] = world.health.problems()
    assert problem.key == PROBLEM
    assert "staging tree is missing" in problem.message


def test_should_open_the_health_problem_when_the_plan_is_broken(tmp_path):
    # Arrange
    world = _world(tmp_path, plan=BROKEN_PLAN)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [problem] = world.health.problems()
    assert problem.key == PROBLEM
    assert PLAN_INDEX in problem.message


def test_should_open_the_health_problem_when_the_board_has_no_status_field(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeGitHub(project=_project(status=False)))

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    [problem] = world.health.problems()
    assert problem.key == PROBLEM
    assert "Status" in problem.message
    # The Status field is read before any field is created, so a board without one gains nothing.
    assert world.github.created == []
    assert world.github.issues == []


def test_should_report_the_epic_the_order_and_the_story_paragraph_when_the_story_is_a_project_story(
    tmp_path,
):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    body = world.github.issues[1].body
    assert body.startswith(f"Epic: {EPIC_LABEL}\nOrder: 2\nKind: feature\n\n")
    assert "As the User, I want every Epic and Story to show on my board." in body
    assert body.endswith("<!-- factory-agent=runner; key=board:story:3-6 -->")


def test_should_report_the_description_and_the_spec_title_when_the_story_is_a_quick_story(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    body = world.github.issues[2].body
    assert body.startswith("Epic: spec-password-reset · Password reset by email\nOrder: 3\nKind: feature\n\n")
    assert "Send a one-use link to the User's email." in body


def test_should_read_a_cache_of_another_project_as_empty_when_the_board_number_moved(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.snapshots.replace(
        BOARD,
        {
            "owner": "tannt",
            "project_number": 9,
            "project_id": "PVT_old",
            "status_field_id": "PVTSSF_old",
            "status_options": {},
            "epic_field_id": "PVTF_old",
            "order_field_id": "PVTF_old_order",
            "items": [{"story_id": "3-5", "issue": 7, "item_id": "PVTI_old"}],
            "synced_at": "2026-11-01T09:00:00Z",
        },
    )

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert len(world.github.issues) == 3
    assert world.snapshots.read(BOARD)["project_number"] == 3
    assert world.snapshots.read(BOARD)["items"][0]["issue"] == 101


def test_should_reuse_the_item_ids_when_the_cache_writes_the_project_number_as_text(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.target.execute(SyncBoardCommand())
    cache = dict(world.snapshots.read(BOARD))
    cache["project_number"] = str(cache["project_number"])
    world.snapshots.replace(BOARD, cache)
    cached_items = [item["item_id"] for item in cache["items"]]

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert len(world.github.items) == 3
    assert [item["item_id"] for item in world.snapshots.read(BOARD)["items"]] == cached_items


def test_should_read_a_cache_of_another_owner_as_empty_when_the_board_owner_moved(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.snapshots.replace(
        BOARD,
        {
            "owner": "someone-else",
            "project_number": 3,
            "project_id": "PVT_project",
            "status_field_id": "PVTSSF_status",
            "status_options": {},
            "epic_field_id": "PVTF_epic",
            "order_field_id": "PVTF_order",
            "items": [{"story_id": "3-5", "issue": 7, "item_id": "PVTI_theirs"}],
            "synced_at": "2026-11-01T09:00:00Z",
        },
    )

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert len(world.github.issues) == 3
    assert world.snapshots.read(BOARD)["owner"] == "tannt"
    assert world.snapshots.read(BOARD)["items"][0]["issue"] == 101


def test_should_tell_the_issue_of_3_1_from_the_issue_of_3_10_when_both_are_stories(tmp_path):
    # Arrange
    world = _world(tmp_path, plan=TEN_PLAN)
    world.target.execute(SyncBoardCommand())
    world.snapshots.replace(BOARD, {"project_number": 0})

    # Act
    world.target.execute(SyncBoardCommand())

    # Assert
    assert len(world.github.issues) == 2
    assert [issue for _, _, issue in world.github.items][-2:] == [101, 102]
    assert world.snapshots.read(BOARD)["items"] == [
        {"story_id": "3-1", "issue": 101, "item_id": "PVTI_101"},
        {"story_id": "3-10", "issue": 102, "item_id": "PVTI_102"},
    ]
