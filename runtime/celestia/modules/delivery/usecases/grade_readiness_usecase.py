import hashlib
import json
import logging
import shutil
import threading
import tomllib
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.models.presenters.grade_presenter import GradePresenter
from celestia.modules.delivery.models.requests.grade_readiness_request import GradeReadinessRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH, STAGING_BRANCH
from celestia.shared.domain.constants.timings import READINESS_SETTLE_WINDOW
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.blueprint_repository import BlueprintRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.blueprint_parts import check_blueprint, listing_roots, repo_files
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log, notice, summary
from celestia.shared.domain.rules.readiness_grade import (
    ReadinessGrade,
    dropped,
    readiness_grade,
    tier_rank,
)
from celestia.shared.domain.rules.staging_readiness import (
    all_results_present,
    ci_green,
    expected_scenarios,
    holdouts_pass,
    scenario_ids,
    staging_results,
    unsettled_reason,
)
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout, join
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

READINESS_KIND = "grade.readiness"
# The record name `readiness` of the canon Record catalog.
READINESS_LOG = "grades/readiness.jsonl"
STAGING_HOLDOUTS = "grades/staging-holdouts.jsonl"
RUNNER = "runner"
DM = "delivery-manager"
MERGE_TRIGGER = "merge"
START_TRIGGER = "start"
# The graded tree's own config: the deployed copy lags the merge that set the command.
TREE_CONFIG = Path(".factory-runtime/config/factory.toml")
WORKFLOWS = Path(".github/workflows")
PR_TEMPLATE = Path(".github/pull_request_template.md")
PR_TEMPLATE_FOLDER = Path(".github/PULL_REQUEST_TEMPLATE")
STATE_LOGS = "runs/*/state.jsonl"

logger = logging.getLogger(__name__)


class GradeReadinessUseCase:
    """Grade the `staging` tree at start or after a merge, and write `grade.readiness` (FR-32).

    At start, `execute` answers the six checks the tree and its config prove. `execute_loop` grades the
    fetched `origin/staging` tip after every merge: it answers all eight checks, waits until CI and the
    Holdout results are complete, forces a grade after `READINESS_SETTLE_WINDOW`, wakes the DM on a settled
    drop, and records the fix Story on the grade that comes back up (D1 to D6).
    """

    def __init__(
        self,
        records: RecordRepository,
        blueprints: BlueprintRepository,
        git: GitApi,
        staging_tree: Path,
        github: GitHubApi | None = None,
        app_token: AppTokenApi | None = None,
        bus: CommandBus | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._records = records
        self._blueprints = blueprints
        self._git = git
        self._staging_tree = staging_tree
        self._github = github
        self._app_token = app_token
        self._bus = bus
        self._now = now
        # Start (RPC thread) and the 60 s loop (worker) touch one readiness worktree; one lock serializes them.
        self._lock = threading.Lock()

    def execute(self, request: GradeReadinessRequest) -> GradePresenter:
        """The start grade, or an explicit merge grade; with GitHub wired it answers all eight checks."""
        with self._lock:
            return self._execute(request)

    def _execute(self, request: GradeReadinessRequest) -> GradePresenter:
        if self._github is not None and not self._refresh_staging():
            raise FactoryError(
                ErrorCode.CONFIG_MISSING, "the readiness worktree cannot be created; see the log"
            )
        staging_sha = self._staging_sha()
        earlier = self._earlier(MERGE_TRIGGER, staging_sha)
        if earlier is not None:
            return self._presenter(earlier)
        if self._github is None:
            return self._write(request, staging_sha)
        expected = expected_scenarios(self._holdout_files(), self._layout.holdouts_folder)
        results = staging_results(self._records.records(STAGING_HOLDOUTS), staging_sha)
        try:
            checks = self._github.check_runs(staging_sha)
        except FactoryError as error:
            logger.warning(
                "readiness of %s: GitHub did not answer the check runs (%s); grading the tree only",
                staging_sha[:7],
                error.message,
            )
            checks = None
        return self._write(request, staging_sha, expected, results, checks)

    @staticmethod
    def _presenter(record: Record) -> GradePresenter:
        grade = record.fields.get("grade")
        failed = record.fields.get("failed_checks")
        return GradePresenter(
            grade if isinstance(grade, str) else "bronze",
            tuple(str(check) for check in failed) if isinstance(failed, list) else (),
            record.id,
        )

    def execute_loop(self) -> GradePresenter | None:
        """Grade the fetched `origin/staging` tip after a merge (D1); None when the loop writes nothing."""
        with self._lock:
            return self._execute_loop()

    def _execute_loop(self) -> GradePresenter | None:
        if self._github is None or self._app_token is None or not self._refresh_staging():
            return None
        staging_sha = self._staging_sha()
        self._retry_drop_notice(staging_sha)
        if self._earlier(MERGE_TRIGGER, staging_sha) is not None:
            return None
        if self._forced(MERGE_TRIGGER, staging_sha):
            expected = expected_scenarios(self._holdout_files(), self._layout.holdouts_folder)
            results = staging_results(self._records.records(STAGING_HOLDOUTS), staging_sha)
            if not all_results_present(expected, results):
                return None
        try:
            pull = self._github.pull_for_commit(staging_sha, base=STAGING_BRANCH)
        except FactoryError as error:
            logger.warning(
                "readiness of %s: GitHub did not answer the pull request (%s); the next loop retries",
                staging_sha[:7],
                error.message,
            )
            return None
        if pull is None:
            logger.debug("readiness of %s: no pull request, so the tip is a sync push", staging_sha[:7])
            return None
        previous = self._last_grade()
        if previous is None:
            logger.warning(
                "readiness of %s: no earlier grade.readiness record, so a merge grade cannot name "
                "`previous`; the start grade writes that record first",
                staging_sha[:7],
            )
            return None
        expected, skipped = scenario_ids(self._holdout_files(), self._layout.holdouts_folder)
        if skipped:
            logger.warning(
                "readiness of %s: skipped holdout files whose name is not a scenario id: %s",
                staging_sha[:7],
                ", ".join(skipped),
            )
        results = staging_results(self._records.records(STAGING_HOLDOUTS), staging_sha)
        try:
            checks = self._github.check_runs(staging_sha)
        except FactoryError as error:
            logger.warning(
                "readiness of %s: GitHub did not answer the check runs (%s); grading without them",
                staging_sha[:7],
                error.message,
            )
            checks = None
        reason = unsettled_reason(expected, results, checks)
        if reason is not None and not self._window_over(pull):
            logger.info("readiness of %s waits at PR %s: %s", staging_sha[:7], pull, reason)
            return None
        if reason is not None:
            logger.warning(
                "readiness of %s graded after the %d-minute settle window with unsettled inputs: %s",
                staging_sha[:7],
                READINESS_SETTLE_WINDOW.total_seconds() // 60,
                reason,
            )
        if reason is not None and self._forced(MERGE_TRIGGER, staging_sha):
            return None
        request = GradeReadinessRequest(MERGE_TRIGGER, previous=previous, merge_pr=pull)
        return self._write(request, staging_sha, expected, results, checks, settled=reason is None)

    def _staging_sha(self) -> str:
        staging_sha = self._git.ref_sha(self._staging_tree, "HEAD")
        if staging_sha is None:
            raise FactoryError(ErrorCode.CONFIG_MISSING, "`staging` has no commit to grade; start again")
        return staging_sha

    def _ensure_worktree(self) -> bool:
        """Create the readiness worktree when absent, without fetching or touching `merge/` (K5)."""
        gate = self._staging_tree.parent
        if self._git.is_repository(self._staging_tree):
            return True
        if not self._git.is_repository(gate):
            logger.warning("readiness: the gate has no clone at %s", gate)
            return False
        if self._staging_tree.exists():
            stale = self._staging_tree.with_name(self._staging_tree.name + ".stale")
            try:
                if stale.exists():
                    shutil.rmtree(stale)
                self._staging_tree.rename(stale)
            except OSError as error:
                logger.warning("readiness: cannot move the stale %s: %s", self._staging_tree, error)
                return False
            logger.info("%s was not a worktree; it moved to %s", self._staging_tree, stale)
        try:
            self._git.worktree_prune(gate)
            self._git.worktree_add_detached(gate, self._staging_tree, REMOTE_STAGING_BRANCH)
        except FactoryError as error:
            logger.warning("readiness: cannot create %s: %s", self._staging_tree, error.message)
            return False
        return True

    def _refresh_staging(self) -> bool:
        """Fetch and reset the gate's merge tree to the branch tip before any read (D1).

        A scratch or broken repo answers a warning, not a raise: the loop must not take the other timer
        entries down, and a repo with no `origin` is not asked to fetch on every loop.
        """
        gate = self._staging_tree.parent
        if not self._git.is_repository(gate):
            logger.warning("readiness: the gate has no clone at %s", gate)
            return False
        if self._git.remote_url(gate) is None:
            logger.warning("readiness: %s has no `origin` remote; no grade", gate)
            return False
        try:
            with_token(self._app_token, lambda token: self._git.fetch(gate, token))
            if self._git.ref_sha(gate, REMOTE_STAGING_BRANCH) is None:
                logger.warning("readiness: origin has no `staging` branch")
                return False
            if not self._ensure_worktree():
                return False
            self._git.reset_hard(self._staging_tree, REMOTE_STAGING_BRANCH)
        except FactoryError as error:
            logger.warning("readiness: cannot refresh %s: %s", self._staging_tree, error.message)
            return False
        return True

    def _window_over(self, pull: int) -> bool:
        """Whether the merge is older than the settle window, read from the PR's own `merged_at`.

        An answer that names no usable anchor is treated as over, so a broken PR shape forces the grade
        instead of stalling the tip forever.
        """
        try:
            merged_at = self._github.read_pr(pull).merged_at
        except FactoryError as error:
            logger.warning(
                "readiness: PR %s did not answer the merge time (%s); grading the tip without waiting",
                pull,
                error.message,
            )
            return True
        if not merged_at:
            logger.warning(
                "readiness: PR %s has no usable merged_at anchor; grading the tip without waiting", pull
            )
            return True
        try:
            moment = datetime.fromisoformat(merged_at)
        except ValueError, TypeError:
            logger.warning(
                "readiness: PR %s has an unreadable merged_at `%s`; grading the tip without waiting",
                pull,
                merged_at,
            )
            return True
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=UTC)
        now = self._now()
        if moment > now:
            logger.warning(
                "readiness: PR %s has a future merged_at `%s`; grading the tip without waiting",
                pull,
                merged_at,
            )
            return True
        return now - moment >= READINESS_SETTLE_WINDOW

    def _holdout_files(self) -> list[str]:
        """The files of the layout's holdouts folder on `staging`, relative to the tree's root."""
        folder = self._layout.holdouts_folder
        return [join(folder, file) for file in self._blueprints.files(self._staging_tree / folder) or []]

    def _last_grade(self) -> str | None:
        """The last real grade; a forced read is not a grade the repo earned (L1)."""
        for record in reversed(self._records.records(READINESS_LOG)):
            if record.request_id.endswith(":forced"):
                continue
            grade = record.fields.get("grade")
            if isinstance(grade, str):
                return grade
        return None

    def _fix_story(self, pull: int) -> str | None:
        """The Story id of the newest `merged` run record of this PR; None for a Plan or Wiki merge (D5)."""
        matches: list[tuple[str, str, int, str]] = []
        for path in self._records.log_paths(STATE_LOGS):
            for index, record in enumerate(self._records.records(path)):
                if record.fields.get("to") != "merged" or str(record.fields.get("pr")) != str(pull):
                    continue
                story_id = record.fields.get("story_id")
                if isinstance(story_id, str):
                    matches.append((record.time, path, index, story_id))
        if not matches:
            return None
        return max(matches, key=lambda match: match[:3])[3]

    def _last_drop(self) -> tuple[int, Record] | None:
        """The newest merge drop that no later merge grade has reached, with its log index."""
        records = self._records.records(READINESS_LOG)
        for index in range(len(records) - 1, -1, -1):
            record = records[index]
            if record.request_id.endswith(":forced"):
                continue
            if record.fields.get("trigger") != MERGE_TRIGGER:
                continue
            previous = record.fields.get("previous")
            grade = record.fields.get("grade")
            if not (isinstance(previous, str) and isinstance(grade, str) and dropped(previous, grade)):
                continue
            if any(self._reached(later, previous) for later in records[index + 1 :]):
                continue
            return index, record
        return None

    @staticmethod
    def _reached(record: Record, previous: str) -> bool:
        """A later merge grade at or above the drop's `previous` consumes that drop (J4, J5)."""
        grade = record.fields.get("grade")
        return (
            record.fields.get("trigger") == MERGE_TRIGGER
            and isinstance(grade, str)
            and tier_rank(grade) >= tier_rank(previous)
        )

    def _fix_eligible(self, grade: str, staging_sha: str) -> bool:
        """A fix Story is named only when this grade settles and reaches the open drop."""
        drop = self._last_drop()
        if drop is None:
            return False
        _index, record = drop
        previous = record.fields.get("previous")
        drop_sha = record.fields.get("sha")
        if (
            not isinstance(previous, str)
            or not isinstance(drop_sha, str)
            or tier_rank(grade) < tier_rank(previous)
        ):
            return False
        asked = f"{RUNNER}:readiness-drop:{drop_sha[:12]}"
        if self._records.find_by_request_id(inbox_log(DM), asked) is None:
            return False
        return drop_sha != staging_sha

    def _write(
        self,
        request: GradeReadinessRequest,
        staging_sha: str,
        expected: Sequence[str] | None = None,
        results: dict[str, str] | None = None,
        checks: Sequence[CheckRun] | None = None,
        *,
        settled: bool = True,
    ) -> GradePresenter:
        grade = readiness_grade(self._answers(request.blueprint, expected, results, checks))
        fields = self._fields(request, staging_sha, grade)
        if settled and self._fix_eligible(grade.grade, staging_sha):
            fix_story_id = self._fix_story(request.merge_pr) if request.merge_pr is not None else None
            if fix_story_id is not None:
                fields["fix_story_id"] = fix_story_id
        request_id = self._request_id(request.trigger, staging_sha, fields)
        if not settled:
            request_id = f"{request_id}:forced"
        record = Record.create(RUNNER, READINESS_KIND, request_id, fields, self._now())
        appended = self._records.append(READINESS_LOG, record)
        logger.info(
            "readiness of %s is %s; failed checks: %s",
            staging_sha[:7],
            grade.grade,
            ", ".join(grade.failed_checks) or "none",
        )
        if appended.id == record.id and settled and dropped(request.previous, grade.grade):
            self._deliver_drop_notice(appended)
        return GradePresenter(grade.grade, grade.failed_checks, appended.id)

    def _retry_drop_notice(self, staging_sha: str) -> None:
        """A lost drop notice is written again on the next loop, before the tip's latch returns (J11)."""
        drop = self._last_drop()
        if drop is None:
            return
        _index, record = drop
        if record.request_id.endswith(":forced"):
            return
        drop_sha = record.fields.get("sha")
        if not isinstance(drop_sha, str):
            return
        if self._git.merge_base(self._staging_tree.parent, drop_sha, staging_sha) is None:
            logger.warning(
                "delivery-manager: drop %s is not in %s history; its notice is not retried",
                drop_sha[:7],
                staging_sha[:7],
            )
            return
        asked = f"{RUNNER}:readiness-drop:{drop_sha[:12]}"
        if self._records.find_by_request_id(inbox_log(DM), asked) is not None:
            return
        self._deliver_drop_notice(record)

    def _deliver_drop_notice(self, record: Record) -> None:
        """One `notice` item to the DM, then one wake; a lost item or wake never hides the grade."""
        drop_sha = record.fields.get("sha")
        if not isinstance(drop_sha, str):
            return
        text = (
            f"Readiness dropped from {record.fields.get('previous')} to "
            f"{record.fields.get('grade')} after PR {record.fields.get('merge_pr')} "
            f"merged at {drop_sha[:7]}. Ask the PO for a fix Story at the front of its work unit, after "
            "the Setup Stories it depends on."
        )
        item = notice(
            DM,
            f"{RUNNER}:readiness-drop:{drop_sha[:12]}",
            record.id,
            summary(text),
            self._now(),
        )
        try:
            written = self._records.append(inbox_log(DM), item)
        except Exception as error:  # noqa: BLE001 -- the next loop rewrites the lost notice (J11)
            logger.warning(
                "delivery-manager: the readiness drop notice %s was lost: %r", item.request_id, error
            )
            return
        if written.id != item.id or self._bus is None:
            return
        try:
            self._bus.execute(WakeAgentCommand(DM, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("delivery-manager: the readiness drop wake failed: %r", error)

    def _answers(
        self,
        blueprint: Path | None,
        expected: Sequence[str] | None = None,
        results: dict[str, str] | None = None,
        checks: Sequence[CheckRun] | None = None,
    ) -> dict[str, bool]:
        tree = self._staging_tree
        parts = self._layout.blueprint_parts(None if blueprint is None else blueprint.as_posix())
        files = repo_files({root: self._blueprints.files(tree / root) for root in listing_roots(parts)})
        return {
            "readme": (tree / "README.md").is_file(),
            "gitignore": (tree / ".gitignore").is_file(),
            "blueprint": not check_blueprint(files, parts).missing,
            "ci-workflow": self._any_file(tree / WORKFLOWS),
            "pr-template": (tree / PR_TEMPLATE).is_file() or self._any_file(tree / PR_TEMPLATE_FOLDER),
            "app-start": self._app_start_set(tree),
            "ci-green": checks is not None and ci_green(checks),
            "holdouts-on-staging": (
                expected is not None and results is not None and holdouts_pass(expected, results)
            ),
        }

    @staticmethod
    def _any_file(folder: Path) -> bool:
        """A folder that does not exist answers no; one file is enough."""
        return any(path.is_file() for path in folder.glob("*"))

    @staticmethod
    def _app_start_set(tree: Path) -> bool:
        """The command the graded tree declares; D28 makes `""` None here, so a blank one answers no."""
        try:
            document = tomllib.loads((tree / TREE_CONFIG).read_text(encoding="utf-8"))
        except OSError, UnicodeDecodeError, tomllib.TOMLDecodeError:
            return False
        command = document.get("app_start_command")
        return isinstance(command, str) and bool(command.strip())

    @staticmethod
    def _latch_id(trigger: str, staging_sha: str) -> str:
        """The id prefix the latch reads: one per trigger and SHA, whatever content the grade hashed."""
        return f"{RUNNER}:readiness:{trigger}:{staging_sha[:12]}"

    @classmethod
    def _request_id(cls, trigger: str, staging_sha: str, fields: Mapping[str, object]) -> str:
        """One id per trigger, SHA and content, so a check flip writes a new grade and a repeat does not."""
        digest = hashlib.sha256(json.dumps(fields, sort_keys=True, default=str).encode("utf-8")).hexdigest()[
            :12
        ]
        return f"{cls._latch_id(trigger, staging_sha)}:{digest}"

    def _graded(self, trigger: str, staging_sha: str) -> list[Record]:
        """The grades of this trigger and SHA, the pre-digest exact id included."""
        latch = self._latch_id(trigger, staging_sha)
        prefix = f"{latch}:"
        return [
            record
            for record in self._records.records(READINESS_LOG)
            if record.request_id == latch or record.request_id.startswith(prefix)
        ]

    def _earlier(self, trigger: str, staging_sha: str) -> Record | None:
        """The newest settled grade of this trigger and SHA, whatever content its id hashed."""
        settled = [
            record
            for record in self._graded(trigger, staging_sha)
            if not record.request_id.endswith(":forced")
        ]
        return settled[-1] if settled else None

    def _forced(self, trigger: str, staging_sha: str) -> bool:
        """True when a window-forced grade already exists for this trigger and SHA (K1)."""
        return any(record.request_id.endswith(":forced") for record in self._graded(trigger, staging_sha))

    @staticmethod
    def _fields(request: GradeReadinessRequest, staging_sha: str, grade: ReadinessGrade) -> dict[str, object]:
        """The record's own fields; `previous` and `merge_pr` exist only on a merge."""
        fields: dict[str, object] = {
            "sha": staging_sha,
            "grade": grade.grade,
            "trigger": request.trigger,
            "failed_checks": list(grade.failed_checks),
        }
        if request.previous is not None:
            fields["previous"] = request.previous
        if request.merge_pr is not None:
            fields["merge_pr"] = request.merge_pr
        return fields
