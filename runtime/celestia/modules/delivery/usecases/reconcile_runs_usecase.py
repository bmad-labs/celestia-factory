import logging
from dataclasses import replace

from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.models.responses.reconcile_response import ReconcileResponse
from celestia.modules.delivery.usecases.execute_request_usecase import BUILT_ACTIONS, ExecuteRequestUseCase
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.constants.requests import DONE, REFUSED, REQUESTS_LOG, SUBMITTED
from celestia.shared.domain.entities.config import name_of
from celestia.shared.domain.entities.control import CONTROL, ControlState
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.build_result import has_result
from celestia.shared.domain.rules.live_session import live_dev_session
from celestia.shared.domain.rules.story_worktree import story_worktree
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUN_STATES = "runs/*/state.jsonl"
DEV_AGENT = "dev"
HEAD = "HEAD"
# A claim starts the dispatch; the Dev Agent's boot moves the run to `building`. Both need a live session.
DISPATCHED_STATES = (RunState.CLAIMED, RunState.BUILDING)
# The fields `ExecuteRequestRequest` takes back from a `request.submitted` record, in its own order.
REQUEST_FIELDS = ("action", "story_id", "pr", "sha", "lab_id", "work_unit", "names", "board_status")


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

    A `building` run whose log holds a `run.build-result` for its current HEAD is left to the Delivery
    Manager: every move after a result is the DM's (`designs/README.md:165-167`), and the build-result pass
    before this one writes the result once the remote branch and an open PR name HEAD. A result that names
    another commit is stale, because the branch moved after that read, so the run is dispatched again only
    if its Dev Agent session is gone. A run still waiting on its PR holds no result: this pass sends it
    back when its Dev Agent session is gone, and the new attempt waits its own `build_pr_wait_min`.

    The runner has one worker thread, so no tick and no claim can interleave with this pass: a claim whose
    dispatch is still running cannot be seen here as a Story that never dispatched.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        git: GitApi,
        locks: SessionLockApi,
        process: ProcessApi,
        snapshots: SnapshotRepository,
        bus: CommandBus,
        home: FactoryHome,
        execute_request: ExecuteRequestUseCase,
    ) -> None:
        self._records = records
        self._registry = registry
        self._git = git
        self._locks = locks
        self._process = process
        self._snapshots = snapshots
        self._bus = bus
        self._home = home
        self._execute_request = execute_request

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
            if has_result(records, self._head(run)):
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
        self._replay()
        return ReconcileResponse(tuple(dispatched))

    def _replay(self) -> None:
        """Re-run every `request.submitted` no outcome names, so a crash loses no privileged action.

        The request keeps its own id, so the second `request.submitted` is the first record and the action
        finds the work it already did: a merge after the push finds its head, a merge after the merge finds
        `mergedAt`. One refused action never stops the pass.
        """
        records = self._records.records(REQUESTS_LOG)
        answered = {record.fields.get("request_ref") for record in records if record.kind in (DONE, REFUSED)}
        for record in records:
            if record.kind != SUBMITTED or record.id in answered:
                continue
            if record.fields.get("action") not in BUILT_ACTIONS:
                continue
            try:
                self._execute_request.execute(_request_from(record))
            except (FactoryError, OSError) as error:
                logger.warning(
                    "request %s (%s) was replayed and refused: %s",
                    record.id,
                    record.fields.get("action"),
                    error,
                )

    def _head(self, run: Run) -> str | None:
        """The worktree HEAD a result must name, or None when this run has no build to read yet.

        A `claimed` run has not moved to `building` and holds no result either way, and an unreadable
        worktree answers None, which keeps any recorded result.
        """
        if run.state is not RunState.BUILDING or run.lab_id is None:
            return None
        return self._git.ref_sha(story_worktree(self._home.work, run.lab_id, run.story_id), HEAD)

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


def _request_from(record) -> ExecuteRequestRequest:
    """The request one `request.submitted` record holds, as the Delivery Manager asked it.

    The record keeps the bare names and the two pronouns apart, so the rebuild puts the object form back
    and the replayed ask writes the same record. A record written before the pronoun fields keeps its bare
    names and replays without them, so its identity does not change. A row that holds only one pronoun
    field, or the round-2 `Name (pronouns)` names, is refused with a sentence rather than dropped.
    """
    fields = record.fields
    params = {"request_id": record.request_id}
    params.update({name: fields[name] for name in REQUEST_FIELDS if name in fields})
    request = ExecuteRequestRequest.from_params(params, Caller(str(record.agent), Role.DELIVERY_MANAGER))
    names = request.names
    if not isinstance(names, dict):
        return request
    members = ("dev", "validator")
    held = [member for member in members if isinstance(fields.get(f"{member}_pronouns"), str)]
    if len(held) == 1:
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            "request.submitted: a lab-create row holds one pronoun field; hold both or neither",
        )
    if not held:
        old = [
            member
            for member in members
            if isinstance(names.get(member), str) and ("(" in names[member] or ")" in names[member])
        ]
        if old:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"request.submitted: names.{old[0]} holds the old `Name (pronouns)` shape; "
                "resend the lab-create",
            )
        return replace(request, carry_pronouns=False)
    bare = {key: name_of(value) for key, value in names.items()}
    for member in members:
        bare[member] = {"name": bare[member], "pronouns": fields[f"{member}_pronouns"].strip()}
    return replace(request, names=bare)
