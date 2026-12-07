import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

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
from celestia.shared.domain.rules.validation_passed import validation_passed
from celestia.utils.factory_error import FactoryError

RUN_STATES = "runs/*/state.jsonl"
RUN_STATE = "run-state"
HOLDOUTS = "holdouts"
PUSHES = "pushes"
BRANCH_PUSHED = "branch.pushed"
RUNNER = "runner"
VALIDATOR = "validator"
OPEN = "OPEN"
SHORT_SHA = 12

logger = logging.getLogger(__name__)


class AnnounceSetupReadyUseCase:
    """`loop`: tell the User a validated Setup PR is ready to merge (FR-27, AD-23).

    Only the User merges a Setup PR, and its CI cannot be green on `main` with no toolchain, so the User
    has no other signal that the validation ended and passed. This use case assigns the PR to the User
    and posts one comment keyed `setup-ready:<story>:<sha>`: a fact, not routing (AD-26). A validation has
    ended when every result at the run's validated SHA passes and the Lab's App Validator is idle
    (`validation_passed`); a run that does not satisfy it waits for the next loop. A PR whose head moved
    past the validated SHA waits for its own validation, so the comment never calls an unvalidated head
    ready. Assign runs before the comment: a failed assign logs and returns, and the next loop retries
    both.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        plan: PlanRepository,
        config: ConfigRepository,
        github: GitHubApi,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._registry = registry
        self._plan = plan
        self._config = config
        self._github = github
        self._now = now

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
        validator = next((entry for entry in sessions if entry.agent_id == f"{run.lab_id}-{VALIDATOR}"), None)
        holdouts = self._records.records(record_source(HOLDOUTS, story_id=run.story_id))
        if not validation_passed(run, holdouts, validator):
            return
        sha = run.validated_sha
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
            logger.info("%s: no open PR names %s; the next loop reads again", run.story_id, branch)
            return
        state = self._github.read_pr(pull.number)
        if state.state != OPEN or state.head_sha != sha:
            logger.info(
                "%s: PR #%d is %s at %s, not open at the validated %s; the next loop reads again",
                run.story_id,
                pull.number,
                state.state,
                state.head_sha,
                sha,
            )
            return
        key = f"setup-ready:{run.story_id}:{sha}"
        if self._github.find_comment(pull.number, key, review_thread=False) is not None:
            return
        self._github.assign(pull.number, self._config.load().factory.user_github_login)
        body = (
            f"Validated at {sha[:SHORT_SHA]} by the App Validator. Ready for you to merge into main."
            f"\n\n{agent_marker(RUNNER, key)}"
        )
        self._github.comment(pull.number, body)

    def _push_at(self, story_id: str, sha: str | None, pushes: Sequence[Record]) -> Record | None:
        """The newest `branch.pushed` of this Story that names the validated SHA, or None."""
        found = None
        for record in pushes:
            if record.kind != BRANCH_PUSHED or record.fields.get("story_id") != story_id:
                continue
            if sha is None or record.fields.get("sha") != sha:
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
