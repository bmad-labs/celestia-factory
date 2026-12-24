import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

from celestia.modules.publishing.commands.sync_board_command import SyncBoardCommand
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.apis.yaml_parser import YamlParser
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.constants.labels import STORY_LABEL
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.board import (
    BOARD,
    BOARD_PROBLEM,
    EPIC_FIELD,
    ORDER_FIELD,
    STATUS_FIELD,
    belongs_to_board,
    board_is_missing,
    board_owner_of,
    issue_body,
    project_story_text,
    quick_story_text,
    story_key,
    unit_title,
)
from celestia.shared.domain.rules.github_writes import agent_marker
from celestia.shared.domain.rules.inbox import RUNNER, inbox_log, notice, summary
from celestia.shared.domain.types.board import BoardField, BoardProject
from celestia.shared.domain.types.github_objects import NewIssue
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PROJECT_FLOW = "project"
TEXT = "TEXT"
NUMBER = "NUMBER"

logger = logging.getLogger(__name__)


class _BoardMissing(FactoryError):
    """The read found no board; a write 404 keeps its own health problem and asks for nothing."""


@dataclass(frozen=True)
class _Board:
    """The ids one sync writes with, read once from the board: the owner, the project and its fields."""

    owner: str
    number: int
    project_id: str
    epic_field_id: str
    order_field_id: str


class SyncBoardHandler:
    """`SyncBoardCommand`: one issue per Story, one board item each, the `Epic` and `Order` fields (AD-11).

    It reads the plan and both flows' text from the runner's staging tree, which it resets to
    `origin/staging` first: the Plan PR merged on GitHub, so the tree is behind. A board fault opens the
    health problem `board:sync` with GitHub's message and is never raised into the merge that sent the
    command, because that merge is already recorded.
    """

    command_type: ClassVar[type[SyncBoardCommand]] = SyncBoardCommand

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        staging_tree: Path,
        plan: PlanRepository,
        github: GitHubApi,
        config: ConfigRepository,
        snapshots: SnapshotRepository,
        health: HealthProblemRepository,
        records: RecordRepository,
        parser: YamlParser,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._git = git
        self._layout = layout
        self._app_token = app_token
        self._staging_tree = staging_tree
        self._plan = plan
        self._github = github
        self._config = config
        self._snapshots = snapshots
        self._health = health
        self._records = records
        self._parser = parser
        self._now = now

    def execute(self, command: SyncBoardCommand) -> None:
        try:
            self._sync()
        except FactoryError as error:
            logger.warning("the board sync failed: %s", error.message)
            self._health.add(BOARD_PROBLEM, error.message, self._now())
            if isinstance(error, _BoardMissing):
                self._ask_for_the_board()
        else:
            self._health.remove(BOARD_PROBLEM)

    def _ask_for_the_board(self) -> None:
        """One Delivery Manager `notice` per board absence, keyed by the project and the problem's start.

        The health problem still tells `celestia status`; this item is the onboarding ask. Its request
        id makes every later sync of the same absence return the first item, while a board that returned
        and later vanished again has a new start and writes one new item.
        """
        try:
            number = self._config.load().factory.board_project_number
            since = next(
                (problem.since for problem in self._health.problems() if problem.key == BOARD_PROBLEM),
                self._now(),
            )
            item = notice(
                Role.DELIVERY_MANAGER.value,
                f"{RUNNER}:board-onboarding:{number}:{since:%Y%m%dT%H%M%S}",
                f"project:{number}",
                summary(
                    f"Project {number} does not exist; create it so every Story can show on the board, "
                    "or set `board_owner` to the board's owner, or set `board_project_number = 0` to "
                    "run without a board."
                ),
                self._now(),
            )
            self._records.append(inbox_log(Role.DELIVERY_MANAGER.value), item)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("the missing board item did not write: %r", error)

    def _sync(self) -> None:
        settings = self._config.load().factory
        number = settings.board_project_number
        if number == 0:
            # No board: the sync writes nothing, and `execute` clears the problem (RD-13).
            return
        owner = board_owner_of(settings.board_owner, settings.user_github_login)
        self._refresh_staging_tree()
        units = {unit.id: unit for unit in self._plan.work_units()}
        stories = self._plan.stories()
        project = self._board_read(owner, number)
        status = self._status(project, number)
        board = _Board(
            owner,
            number,
            project.project_id,
            self._field(owner, number, project, EPIC_FIELD, TEXT).id,
            self._field(owner, number, project, ORDER_FIELD, NUMBER).id,
        )
        labels = {unit_id: self._unit_label(unit) for unit_id, unit in units.items()}
        texts = {story.id: self._story_text(story, units[story.unit]) for story in stories}
        cached = self._cached_items(owner, number)
        items = [
            self._sync_story(story, labels[story.unit], texts[story.id], board, cached) for story in stories
        ]
        self._snapshots.replace(
            BOARD,
            {
                "owner": owner,
                "project_number": number,
                "project_id": project.project_id,
                "status_field_id": status.id,
                "status_options": dict(status.options),
                "epic_field_id": board.epic_field_id,
                "order_field_id": board.order_field_id,
                "items": items,
                "synced_at": _moment_text(self._now()),
            },
        )

    def _board_read(self, owner: str, number: int) -> BoardProject:
        """The board, or `_BoardMissing` when the read says it does not exist.

        Only the read decides the onboarding ask; an item or field write that answers 404 keeps its own
        health problem, because the board exists and the stale item is the fault.
        """
        try:
            return self._github.board_read(owner, number)
        except FactoryError as error:
            if board_is_missing(error.message):
                raise _BoardMissing(ErrorCode.GITHUB_REJECTED, error.message) from None
            raise

    def _refresh_staging_tree(self) -> None:
        """The tree the merge left behind is reset to `origin/staging`: the plan read is the merged one."""
        if not self._git.is_repository(self._staging_tree):
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                "the runner's staging tree is missing; start the Factory again, then sync the board",
            )
        with_token(self._app_token, lambda token: self._git.fetch(self._staging_tree, token))
        self._git.reset_hard(self._staging_tree, REMOTE_STAGING_BRANCH)

    def _field(self, owner: str, number: int, project: BoardProject, name: str, data_type: str) -> BoardField:
        """The field by name, or the one the sync creates: a board may start with neither of our two."""
        found = project.field(name)
        if found is not None:
            return found
        return self._github.board_create_field(owner, number, name, data_type)

    def _status(self, project: BoardProject, number: int) -> BoardField:
        """The Status field every board starts with; without it `board.json` cannot name a column."""
        status = project.field(STATUS_FIELD)
        if status is None:
            raise FactoryError(
                ErrorCode.GITHUB_REJECTED,
                f"project {number} has no `{STATUS_FIELD}` field; add one so the board shows every Story",
            )
        return status

    def _sync_story(
        self, story: Story, label: str, text: str, board: _Board, cached: Mapping[str, Any]
    ) -> dict[str, Any]:
        """One Story: its issue, its board item, and both fields; the cache spares the lookups."""
        entry = cached.get(story.id) or {}
        issue = entry.get("issue")
        if not isinstance(issue, int) or isinstance(issue, bool):
            issue = self._issue(story, label, text)
        item = entry.get("item_id")
        if not isinstance(item, str) or not item:
            item = self._github.board_add_item(board.owner, board.number, issue)
        self._github.board_set(item, board.project_id, board.epic_field_id, label)
        self._github.board_set(item, board.project_id, board.order_field_id, story.order)
        return {"story_id": story.id, "issue": issue, "item_id": item}

    def _issue(self, story: Story, label: str, text: str) -> int:
        """The Story's issue, found by its body marker when a lost cache asks again, else opened once.

        The marker, not the bare key: `board:story:3-1` is a prefix of `board:story:3-10`, and the
        closing ` -->` of the marker is what tells the two apart.
        """
        key = story_key(story.id)
        marker = agent_marker(RUNNER, key)
        found = self._github.find_issue(marker)
        if found is not None:
            return found.number
        body = f"{issue_body(label, story, text)}\n\n{marker}"
        issue = self._github.open_issue(
            NewIssue(title=f"{story.id}: {story.title}", body=body, labels=(STORY_LABEL,))
        )
        return issue.number

    def _unit_label(self, unit: WorkUnit) -> str:
        return unit_title(unit, self._read(self._staging_tree / unit.path))

    def _story_text(self, story: Story, unit: WorkUnit) -> str:
        """The Story's own words: its paragraph in `epics.md`, or its `description` in `stories.yaml`."""
        path = self._staging_tree / unit.path
        if unit.flow == PROJECT_FLOW:
            return project_story_text(story, self._read(path))
        document = self._read(path.parent / self._layout.files.stories)
        if document is None:
            return ""
        try:
            parsed = self._parser.parse(document)
        except ValueError:
            return ""
        return quick_story_text(story, parsed)

    def _cached_items(self, owner: str, number: int) -> dict[str, dict[str, Any]]:
        """The item ids of an earlier sync of this board; another owner's or project's cache names nothing."""
        document = self._snapshots.read(BOARD)
        if not belongs_to_board(document, owner, number):
            return {}
        entries = document.get("items")
        if not isinstance(entries, list):
            return {}
        return {
            entry["story_id"]: entry
            for entry in entries
            if isinstance(entry, Mapping) and isinstance(entry.get("story_id"), str)
        }

    def _read(self, path: Path) -> str | None:
        """A plan or BMAD file as it is; None when it is gone or not text, so the title falls back."""
        try:
            return path.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            return None


def _moment_text(moment: datetime) -> str:
    """`synced_at`: ISO-8601 UTC with `Z`, as every snapshot writes it."""
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
