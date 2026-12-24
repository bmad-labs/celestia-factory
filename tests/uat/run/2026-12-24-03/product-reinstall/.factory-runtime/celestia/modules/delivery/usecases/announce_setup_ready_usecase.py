import logging
from collections.abc import Sequence

from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.github_writes import agent_marker
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.setup_worktree import SETUP
from celestia.shared.domain.rules.user_message import picture, table, technical_details
from celestia.shared.domain.rules.validation_passed import validation_passed
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.factory_error import FactoryError

RUN_STATES = "runs/*/state.jsonl"
HOLDOUTS = "holdouts"
PUSHES = "pushes"
BRANCH_PUSHED = "branch.pushed"
RUNNER = "runner"
VALIDATOR = "validator"
OPEN = "OPEN"
MERGED = "MERGED"
CLOSED = "CLOSED"
READY_STEPS = ("Write the setup", "Test the setup", "You merge it", "The Factory builds on it")
READY_CURRENT_STEP = 3

logger = logging.getLogger(__name__)


class AnnounceSetupReadyUseCase:
    """`loop`: tell the User a validated Setup PR is ready to merge (FR-27, AD-23).

    Only the User merges a Setup PR, and its CI cannot be green on `main` with no toolchain, so the User
    has no other signal that the validation ended and passed. This use case assigns the PR to the User
    and posts one comment keyed `setup-ready:<story>:<sha>`: a fact, not routing (AD-26). A validation has
    ended when every result at the run's validated SHA passes and the Lab's App Validator is idle
    (`validation_passed`); the run's current state does not matter, because the Delivery Manager may have
    parked or sent the Story on before the next tick (R1-15-1). Only an open, non-draft PR whose base is
    `main` and whose head is still the validated SHA is announced, so the comment never calls an
    unvalidated head ready. A PR this loop saw open and then gone, one the run's `pr` field reports
    merged or closed, and one that already carries the announce marker are settled and never polled
    again; a restart re-reads a PR that is still open and settles it on its marker in one tick. A
    closed PR with no `pr` field and no open sighting in this process cannot be settled: the loop keeps
    its one lookup per tick until a record names the PR. Assign runs before the comment: a failed assign
    logs and returns, and the next loop retries both.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        plan: PlanRepository,
        config: ConfigRepository,
        github: GitHubApi,
        *,
        main_branch: MainBranch,
    ) -> None:
        self._records = records
        self._registry = registry
        self._plan = plan
        self._config = config
        self._github = github
        self._main_branch = main_branch
        # The PRs this process saw open at the validated head and the ones no announce can come back for,
        # both keyed by the Story and the SHA. The marker on the PR is the restart-safe half.
        self._seen_open: set[tuple[str, str]] = set()
        self._settled: set[tuple[str, str]] = set()

    def execute_loop(self) -> None:
        """Announce every validated Setup PR; a registry or plan it cannot read writes nothing."""
        sessions = self._sessions()
        if sessions is None:
            return
        try:
            _, stories = self._plan.index()
        except FactoryError as error:
            logger.warning("setup-ready: the plan cannot be read (%s); nothing announced", error.message)
            return
        kinds = {story.id: story.kind for story in stories}
        pushes = self._pushes()
        for path in self._records.log_paths(RUN_STATES):
            try:
                self._pass(path, sessions, kinds, pushes)
            except (FactoryError, OSError) as error:
                # One Story never stops the pass, and the next loop retries it.
                logger.warning("%s: the setup PR was not announced: %s", path, error)

    def _pass(
        self,
        path: str,
        sessions: Sequence[Session],
        kinds: dict[str, str],
        pushes: Sequence[Record],
    ) -> None:
        run = Run.from_records(self._records.records(path))
        if kinds.get(run.story_id) != SETUP or run.lab_id is None:
            return
        sha = run.validated_sha
        if sha is None:
            return
        key = (run.story_id, sha)
        if key in self._settled:
            return
        validator = next((entry for entry in sessions if entry.agent_id == f"{run.lab_id}-{VALIDATOR}"), None)
        holdouts = self._records.records(record_source(HOLDOUTS, story_id=run.story_id))
        if not validation_passed(run, holdouts, validator):
            return
        push = self._push_at(run.story_id, sha, pushes)
        if push is None:
            logger.info(
                "%s: no branch.pushed names the validated %s; the next loop reads again", run.story_id, sha
            )
            return
        branch = push.fields.get("branch")
        if not isinstance(branch, str) or not branch:
            logger.warning("%s: the validated push names no branch; no PR to announce", run.story_id)
            return
        pull = self._github.find_pr(branch)
        if pull is None:
            if self._settled_pr(run, key):
                return
            logger.info("%s: no open PR names %s; the next loop reads again", run.story_id, branch)
            return
        state = self._github.read_pr(pull.number)
        if (
            state.state != OPEN
            or state.head_sha != sha
            or state.is_draft
            or state.base_branch != self._main_branch.name
        ):
            logger.info(
                "%s: PR #%d is %s at %s into %s, not open at the validated %s; the next loop reads again",
                run.story_id,
                pull.number,
                state.state,
                state.head_sha,
                state.base_branch,
                sha,
            )
            return
        self._seen_open.add(key)
        marker = f"setup-ready:{run.story_id}:{sha}"
        if self._github.find_comment(pull.number, marker, review_thread=False):
            # The comment proves the announce happened, so a later disappearance is settled at once;
            # that keeps the settle true across a restart that starts while the PR is still open.
            self._settled.add(key)
            return
        self._github.assign(pull.number, self._config.load().factory.user_github_login)
        text = _ready_text(self._main_branch.name, sha)
        self._github.comment(pull.number, f"{text}\n\n{agent_marker(RUNNER, marker)}")

    def _settled_pr(self, run: Run, key: tuple[str, str]) -> bool:
        """True when the Setup PR is merged or closed, or carries the announce marker, so it is settled.

        `find_pr` lists open PRs only, so a None is either "not opened yet" or "gone". The run's `pr`
        field answers the second case when a move named it, and the marker proves the announce already
        happened even when `read_pr` cannot tell a merge. Otherwise a PR this process saw open at that
        head and no longer sees is gone. A restart that finds no `pr` and never saw the PR open cannot
        settle: that is the recorded limit of a memory and marker settle with no persisted PR number.
        """
        marker = f"setup-ready:{run.story_id}:{key[1]}"
        if run.pr is not None:
            state = self._github.read_pr(run.pr)
            if state.state in (MERGED, CLOSED) or self._github.find_comment(
                run.pr, marker, review_thread=False
            ):
                self._settled.add(key)
                return True
        if key in self._seen_open:
            self._settled.add(key)
            return True
        return False

    def _push_at(self, story_id: str, sha: str, pushes: Sequence[Record]) -> Record | None:
        """The newest `branch.pushed` of this Story that names the validated SHA, or None."""
        found = None
        for record in pushes:
            if record.kind != BRANCH_PUSHED or record.fields.get("story_id") != story_id:
                continue
            if record.fields.get("sha") != sha:
                continue
            if found is None or record.time > found.time:
                found = record
        return found

    def _pushes(self) -> list[Record]:
        """The `branch.pushed` records of the pass; a read fault answers none and logs once."""
        path = record_source(PUSHES)
        if path is None:
            return []
        try:
            return list(self._records.records(path))
        except (FactoryError, OSError) as error:
            logger.warning("pushes.jsonl did not read; no setup PR is announced: %s", error)
            return []

    def _sessions(self) -> list[Session] | None:
        """The registry entries, or None when it does not read: no unknown answer writes to GitHub."""
        try:
            return self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, no setup PR is announced: %s", error)
            return None


def _ready_text(main_branch: str, sha: str) -> str:
    """The comment for a reader with no Factory knowledge: what this is, what to do, and what follows."""
    return "\n\n".join(
        [
            "**This pull request is ready. Please merge it.**",
            (
                "It holds setup work: the tools and settings that your product needs before the Factory can build "
                f"on them. The Factory tested it, and every test passed. It goes into `{main_branch}`, your main "
                "branch, and only you may merge there."
            ),
            picture(READY_STEPS, READY_CURRENT_STEP),
            table(
                ("What you can do", "What happens"),
                (
                    ("Merge this pull request (recommended)", "The work that needs this setup can start."),
                    ("Leave it open", "The work that needs this setup waits. Other work goes on."),
                ),
            ),
            technical_details({"Tested commit": sha}),
        ]
    )
