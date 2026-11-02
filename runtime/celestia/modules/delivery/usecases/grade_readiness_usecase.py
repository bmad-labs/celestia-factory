import logging
import tomllib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.models.presenters.grade_presenter import GradePresenter
from celestia.modules.delivery.models.requests.grade_readiness_request import GradeReadinessRequest
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.blueprint_repository import BlueprintRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.blueprint_parts import check_blueprint
from celestia.shared.domain.rules.protected_path import BLUEPRINT as BLUEPRINT_FOLDER
from celestia.shared.domain.rules.readiness_grade import ReadinessGrade, readiness_grade
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

READINESS_KIND = "grade.readiness"
# The record name `readiness` of the canon Record catalog.
READINESS_LOG = "grades/readiness.jsonl"
RUNNER = "runner"
DEFAULT_BLUEPRINT = Path(BLUEPRINT_FOLDER)
# The graded tree's own config: the deployed copy lags the merge that set the command.
TREE_CONFIG = Path(".factory-runtime/config/factory.toml")
WORKFLOWS = Path(".github/workflows")
PR_TEMPLATE = Path(".github/pull_request_template.md")
PR_TEMPLATE_FOLDER = Path(".github/PULL_REQUEST_TEMPLATE")

logger = logging.getLogger(__name__)


class GradeReadinessUseCase:
    """Grade the `staging` tree at start or after a merge, and write `grade.readiness` (FR-32).

    Six checks are answered here, from the tree and its own config. The two Gold checks answer no: the CI
    results and the App Validator's Holdout results on the graded SHA arrive with the grading path, so no
    repo is called Gold before them.
    """

    def __init__(
        self,
        records: RecordRepository,
        blueprints: BlueprintRepository,
        git: GitApi,
        staging_tree: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._blueprints = blueprints
        self._git = git
        self._staging_tree = staging_tree
        self._now = now

    def execute(self, request: GradeReadinessRequest) -> GradePresenter:
        staging_sha = self._git.ref_sha(self._staging_tree, "HEAD")
        if staging_sha is None:
            raise FactoryError(ErrorCode.CONFIG_MISSING, "`staging` has no commit to grade; start again")
        grade = readiness_grade(self._answers(request.blueprint))
        record = Record.create(
            RUNNER,
            READINESS_KIND,
            self._request_id(request.trigger, staging_sha),
            self._fields(request, staging_sha, grade),
            self._now(),
        )
        appended = self._records.append(READINESS_LOG, record)
        logger.info(
            "readiness of %s is %s; failed checks: %s",
            staging_sha[:7],
            grade.grade,
            ", ".join(grade.failed_checks) or "none",
        )
        return GradePresenter(grade.grade, grade.failed_checks, appended.id)

    def _answers(self, blueprint: Path | None) -> dict[str, bool]:
        tree = self._staging_tree
        folder = tree / (blueprint or DEFAULT_BLUEPRINT)
        return {
            "readme": (tree / "README.md").is_file(),
            "gitignore": (tree / ".gitignore").is_file(),
            "blueprint": not check_blueprint(self._blueprints.files(folder) or []).missing,
            "ci-workflow": self._any_file(tree / WORKFLOWS),
            "pr-template": (tree / PR_TEMPLATE).is_file() or self._any_file(tree / PR_TEMPLATE_FOLDER),
            "app-start": self._app_start_set(tree),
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
    def _request_id(trigger: str, staging_sha: str) -> str:
        """One id per trigger and SHA; the record store dedupes a repeat of the same content."""
        return f"{RUNNER}:readiness:{trigger}:{staging_sha[:12]}"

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
