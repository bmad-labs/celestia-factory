import logging
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.models.responses.build_result_response import BuildResultResponse
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.constants.branches import IMPLEMENTATION_ARTIFACTS
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.build_result import (
    BUILD_RESULT,
    EVIDENCE,
    UNKNOWN_COMMIT,
    BuildOutcome,
    baseline_revision,
    build_outcome,
    has_result,
)
from celestia.shared.domain.rules.inbox import ITEM, inbox_log, summary
from celestia.shared.domain.rules.live_session import live_dev_session
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.story_spec import spec_hint, spec_paths, spec_status
from celestia.shared.domain.rules.story_worktree import story_worktree
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUN_STATES = "runs/*/state.jsonl"
RUN_STATE = "run-state"
RUNNER = "runner"
HEAD = "HEAD"
RUNS = "runs"
DEV_AGENT = Role.DEV.value
DM = Role.DELIVERY_MANAGER.value
BUILD_RESULT_ITEM = "build-result"
STORY_END = "story-end"


class ReadBuildResultUseCase:
    """`hook.stop` and `loop`: read one Story's build result from its worktree (AD-6, `modules.md:154`).

    Only files answer: the spec's `status:` line, `HEAD` against the claim's `sha`, `git status`, and the
    branch's changed paths. The spec is the text of the commit `HEAD` names, so the result describes what
    the branch pushes and an uncommitted flip stays `blocked`. The model's text is never read,
    `FACTORY_RESULT` included (AD-6 `:236`). A result is written once per attempt and per HEAD: a repeat
    read of the same HEAD writes nothing, so the loop that follows cannot turn one build into two records,
    and a commit made after the read is read again.

    Run evidence moves to `runs/<story-id>/` before `git status` is read, so `dirty` means "work the Story
    PR would miss" and not "the files the runner is about to take away" (AD-6 `:237`, D3). Nothing here
    moves a run state and nothing here writes `done`: `validating` is the App Validator's and `reviewing`
    is the Review Lead's (AD-11 `:341-342`).
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        git: GitApi,
        locks: SessionLockApi,
        process: ProcessApi,
        bus: CommandBus,
        home: FactoryHome,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._registry = registry
        self._git = git
        self._locks = locks
        self._process = process
        self._bus = bus
        self._home = home
        self._now = now

    def execute(self, session_id: str) -> BuildResultResponse:
        """`hook.stop`: a turn ended, so read the build of the Dev Agent session that ended.

        A session of any other Role answers nothing: `hooks.md:35` gives the `Stop` event to the Dev
        Agent, and the six other Roles share the same registered hook. Every written result ends the
        session with `story-end`: an `in-review` build has no more work for it (FR-36), and a `blocked`
        build must release the Story before the Delivery Manager can re-dispatch it, because
        `DispatchStoryUseCase` answers `CF602` while a live Dev Agent holds it (AD-1 `:125`,
        `epics.md:1328-1329`). The DM's claim is written first, so `ReconcileRunsUseCase` retries the
        dispatch once the shutdown finishes and no Lab loop is lost (Story 4.8).
        """
        session = self._session(session_id)
        if session.role is not Role.DEV or session.story_id is None:
            return BuildResultResponse()
        records = self._records.records(record_source(RUN_STATE, story_id=session.story_id))
        outcome = self._read(session.story_id, records)
        if outcome is not None:
            self._bus.execute(StopSessionCommand(session.agent_id, STORY_END))
        return BuildResultResponse()

    def execute_loop(self) -> BuildResultResponse:
        """`loop`: read every `building` run whose Dev Agent session is gone and whose HEAD has no result.

        This runs before the reconcile pass, so the record a killed Dev Agent never wrote is in the log
        the reconcile reads in the same loop. A run whose session still lives is left alone: its `Stop`
        hook is the reader, and its build may not be finished yet.
        """
        sessions = self._sessions()
        if sessions is None:
            return BuildResultResponse()
        for path in self._records.log_paths(RUN_STATES):
            try:
                self._pass(path, sessions)
            except (FactoryError, OSError) as error:
                # One Story never stops the pass; the next loop reads the same run again.
                logger.warning("%s: the build result was not read: %s", path, error)
        return BuildResultResponse()

    def _pass(self, path: str, sessions: list[Session]) -> None:
        records = self._records.records(path)
        run = Run.from_records(records)
        if run.state is not RunState.BUILDING or run.lab_id is None:
            return
        agent_id = f"{run.lab_id}-{DEV_AGENT}"
        if live_dev_session(sessions, run.story_id, agent_id, self._locks, self._process) is not None:
            return
        self._read(run.story_id, records)

    def _read(self, story_id: str, records: list[Record]) -> BuildOutcome | None:
        """One run's result, written and reported; None when this attempt is read already, not building,
        or a turn that committed nothing and flipped nothing."""
        run = Run.from_records(records)
        if run.state is not RunState.BUILDING or run.lab_id is None:
            return None
        baseline = baseline_revision(records)
        worktree = story_worktree(self._home.work, run.lab_id, story_id)
        head = self._git.ref_sha(worktree, HEAD)
        if has_result(records, head):
            return None
        evidence = self._keep_evidence(worktree, story_id)
        specs = self._committed_specs(worktree, head, story_id)
        paths = tuple(path for path, _ in specs)
        spec_path = paths[0] if paths else spec_hint(story_id)
        outcome = build_outcome(
            spec_status(specs[0][1]) if specs else None,
            head,
            baseline,
            self._git.changed_paths(worktree, baseline, head)
            if head is not None and baseline is not None
            else (),
            paths,
            story_id,
        )
        if outcome is None:
            return None
        # A worktree this read cannot inspect counts as uncommitted work: no HEAD means no commit to read.
        dirty = True if head is None else bool(self._git.status(worktree))
        record = self._write(story_id, outcome, spec_path, head, baseline, dirty, evidence, run.lab_loop)
        if record is None:
            return None
        self._ring(story_id, record, outcome)
        return outcome

    def _committed_specs(
        self, worktree: Path, head: str | None, story_id: str
    ) -> tuple[tuple[str, str], ...]:
        """This Story's specs in the commit `head` names, each relative to the worktree with its text.

        The status, the two-spec check and the reason describe the commit the branch pushes, so the list
        comes from that commit and not from the worktree: a spec the Dev Agent deleted or renamed away is
        still one the PR carries, and a draft it never committed is not. The worktree only locates the
        tree `git` reads.
        """
        if head is None:
            return ()
        found = []
        for path in spec_paths(self._git.ls_tree(worktree, head), story_id):
            text = self._git.file_at(worktree, head, path)
            if text is not None:
                found.append((path, text))
        return tuple(found)

    def _keep_evidence(self, worktree: Path, story_id: str) -> list[str]:
        """Move the run's own result file and saved patches out of the worktree, before the PR exists."""
        folder = worktree / IMPLEMENTATION_ARTIFACTS
        if not folder.is_dir():
            return []
        target = self._home.factory_root / RUNS / story_id
        moved: list[str] = []
        for pattern in EVIDENCE:
            for path in sorted(folder.glob(pattern)):
                target.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), str(target / path.name))
                moved.append(f"{RUNS}/{story_id}/{path.name}")
        return moved

    def _write(
        self,
        story_id: str,
        outcome: BuildOutcome,
        spec_path: str,
        head: str | None,
        baseline: str | None,
        dirty: bool,
        evidence: list[str],
        lab_loop: int,
    ) -> Record | None:
        """One `run.build-result`, keyed by the attempt and its HEAD; None when the attempt has one already.

        The key carries `lab_loop`, so a re-dispatch that starts a new attempt at the same HEAD writes its
        own result instead of colliding with the attempt before it (`CF104`). A repeat read of the same
        attempt answers the first record: `append` returns it when the content matches, and a store that
        raises `CF104` for it is answered here with the record it already holds. A run that ends with no
        commit still writes a record, so the reconcile stops re-dispatching it: the schema needs a full
        SHA, so the missing one is git's null id and the `reason` names it.
        """
        head_sha = head or UNKNOWN_COMMIT
        fields: dict[str, object] = {
            "story_id": story_id,
            "status": outcome.status,
            "spec_path": spec_path,
            "head": head_sha,
            "baseline_revision": baseline or UNKNOWN_COMMIT,
            "dirty": dirty,
        }
        if outcome.reason is not None:
            fields["reason"] = outcome.reason
        if evidence:
            fields["evidence"] = evidence
        path = record_source(RUN_STATE, story_id=story_id)
        record = Record.create(
            RUNNER,
            BUILD_RESULT,
            f"{RUNNER}:build:{story_id}:{head_sha[:12]}:{lab_loop}",
            fields,
            self._now(),
        )
        try:
            written = self._records.append(path, record)
        except FactoryError as error:
            if error.error_code is not ErrorCode.REQUEST_ID_REUSED:
                raise
            earlier = self._records.find_by_request_id(path, record.request_id)
            if earlier is None or not earlier.same_content(record):
                raise
            return None
        return None if written.id != record.id else written

    def _ring(self, story_id: str, record: Record, outcome: BuildOutcome) -> None:
        """One `build-result` item to the DM, then one wake; a failed wake never hides a written result."""
        text = f"Story {story_id} build result: {outcome.status}"
        if outcome.reason is not None:
            text = f"{text}; {outcome.reason}"
        item = Record.create(
            RUNNER,
            ITEM,
            f"{RUNNER}:{BUILD_RESULT_ITEM}:{record.id}",
            {"to": DM, "item": BUILD_RESULT_ITEM, "ref": record.id, "summary": summary(text)},
            self._now(),
        )
        self._records.append(inbox_log(DM), item)
        try:
            self._bus.execute(WakeAgentCommand(DM, BUILD_RESULT_ITEM))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the build-result wake failed: %r", DM, error)

    def _session(self, session_id: str) -> Session:
        """The registry entry of this hook's session; `CF207` when the runner started none."""
        session = next((entry for entry in self._registry.sessions() if entry.session_id == session_id), None)
        if session is None:
            raise FactoryError(
                ErrorCode.SESSION_NOT_FACTORY,
                f"no session {session_id} of this Factory runs here; call again from its own window",
            )
        return session

    def _sessions(self) -> list[Session] | None:
        """The registry entries, or None when it does not read: no unknown answer writes a result."""
        try:
            return self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, no build result is read: %s", error)
            return None
