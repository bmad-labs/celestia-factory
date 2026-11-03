import logging

from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.models.responses.reconcile_response import ReconcileResponse
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.entities.control import CONTROL, ControlState
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.build_result import has_result
from celestia.shared.domain.rules.live_session import live_dev_session
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUN_STATES = "runs/*/state.jsonl"
DEV_AGENT = "dev"
# A claim starts the dispatch; the Dev Agent's boot moves the run to `building`. Both need a live session.
DISPATCHED_STATES = (RunState.CLAIMED, RunState.BUILDING)


class ReconcileRunsUseCase:
    """`loop`: re-dispatch every `claimed` or `building` Story whose Dev Agent session is gone
    (`modules.md`).

    A claim is a fact, and its dispatch can be refused: `settings/dev.json` may be missing, a work clone
    may refuse the fetch, or the runner may die between the record and the launch. A Dev Agent that boots
    moves the run to `building` (`skills/factory-dev/SKILL.md`), so a run there with no live session is the
    same lost work. Nothing else retries either, so this pass reads every run log and sends the dispatch
    again. A Story with a live Dev Agent session is left alone: one session per Story (AD-1). A paused
    Factory dispatches nothing: the claim path already refuses `CF410`, and a retry would otherwise start
    work the User paused.

    A `building` run whose log holds a `run.build-result` is left to the Delivery Manager: every move
    after a result is the DM's (`designs/README.md:165-167`), and `ReadBuildResultUseCase` writes that
    result at the `Stop` hook, before this pass reads the same log.

    The runner has one worker thread, so no tick and no claim can interleave with this pass: a claim whose
    dispatch is still running cannot be seen here as a Story that never dispatched.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        locks: SessionLockApi,
        process: ProcessApi,
        snapshots: SnapshotRepository,
        bus: CommandBus,
    ) -> None:
        self._records = records
        self._registry = registry
        self._locks = locks
        self._process = process
        self._snapshots = snapshots
        self._bus = bus

    def execute(self) -> ReconcileResponse:
        if not self._may_dispatch():
            return ReconcileResponse()
        sessions = self._sessions()
        if sessions is None:
            return ReconcileResponse()
        dispatched: list[str] = []
        for path in self._records.log_paths(RUN_STATES):
            records = self._records.records(path)
            run = Run.from_records(records)
            if run.state not in DISPATCHED_STATES or run.lab_id is None:
                continue
            if has_result(records):
                continue
            if (
                live_dev_session(
                    sessions, run.story_id, f"{run.lab_id}-{DEV_AGENT}", self._locks, self._process
                )
                is not None
            ):
                continue
            try:
                answer = self._bus.execute(DispatchStoryCommand(run.story_id, run.lab_id))
            except (FactoryError, OSError) as error:
                # One Story never stops the pass; the next loop sees the same claim and tries again.
                logger.warning("%s: the re-dispatch was refused: %s", run.story_id, error)
                continue
            if answer is None or not getattr(answer, "dispatched", False):
                # The handler logs its refusal and answers None, or a `done` spec answers False.
                continue
            dispatched.append(run.story_id)
        return ReconcileResponse(tuple(dispatched))

    def _may_dispatch(self) -> bool:
        """False while the Factory is paused, and when `control.json` cannot be read (fail-closed).

        A refused launch leaves the claim in place, so without this read every loop would dispatch
        again while the User has paused the Factory. The read answers what the claim path answers for
        the same file (`ControlState.from_document`), and an unreadable file counts as paused.
        """
        try:
            return not ControlState.from_document(self._snapshots.read(CONTROL)).paused
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("control.json did not read, no Story is dispatched again: %s", error)
            return False

    def _sessions(self) -> list[Session] | None:
        """The registry entries, or None when it does not read: no answer ever starts a second session."""
        try:
            return self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, no Story is dispatched again: %s", error)
            return None
