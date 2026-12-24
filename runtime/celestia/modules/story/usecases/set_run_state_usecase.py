import hashlib
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.modules.delivery.commands.announce_retro_command import (
    RETRO_EDGE_FAILURES,
    AnnounceRetroCommand,
)
from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.commands.park_story_command import ParkStoryCommand
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.story.models.presenters.run_state_presenter import RunStatePresenter
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run, RunMoveRefused
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.epic_restart_repository import EpicRestartRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.can_claim import can_claim
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log, notice, summary
from celestia.shared.domain.rules.plan_lookahead import last_story_of_unit, next_unit_request_id
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.refused_park import park_move, park_notice, park_reason
from celestia.shared.domain.rules.review_packet import review_packet, review_refusal
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUN_STATE = "run-state"
RUN_STATES = "runs/*/state.jsonl"
STATE_CHANGED = "run.state-changed"
HOLDOUTS = "holdouts"
CONTROL = "control.json"
BUDGET = "budget.json"
PO = "po"
DELIVERY_MANAGER = "delivery-manager"
INBOX_ITEM = "inbox.item"
HEALTH = "health"
RUNNER = "runner"
# `inbox.item.detail` carries the check's summary and tail; the schema caps it at 4000 characters.
DETAIL_LIMIT = 4000
CLAIM = RunState.CLAIMED
SETUP = "setup"
PARKED = RunState.PARKED
REVIEWING = RunState.REVIEWING
VALIDATING = RunState.VALIDATING
# The moves that clear a Story out of a Lab without starting work: they never need the plan.
CLEARING_MOVES = (RunState.PARKED, RunState.MERGED)
# The codes the pure rules answer, mapped to the ErrorCode the runner refuses with.
CODES = {
    "CF302": ErrorCode.STATE_MOVE_INVALID,
    "CF303": ErrorCode.NOT_OWNER,
    "CF408": ErrorCode.BUDGET_LIMIT,
    "CF409": ErrorCode.PLAN_LIMIT,
    "CF410": ErrorCode.PAUSED,
    "CF411": ErrorCode.UNKNOWN_STORY,
    "CF413": ErrorCode.STORY_NOT_READY,
}


class SetRunStateUseCase:
    """`agent.run.set`: one canon move of one Story's run (AD-11, `modules.md`).

    A `claimed` move runs every `can_claim` check before anything is written, and records the
    `origin/staging` commit the Story worktree will start from; after the record it sends the Story's
    dispatch and rings the PO when that Story is the last of its work unit. A `reviewing` move reads the
    SHA's check runs and the Story's Holdout Scenarios once, and refuses `CF304` unless CI is green and
    the App Validator took that same SHA (`review_packet`); its answer carries the packet, because the
    Review Lead holds no GitHub token (AD-14). The plan and that commit come from the gate clone, which
    the board sync and the merge path move, so a Story merged less than one loop ago can answer `CF411`
    until the next sync runs.
    """

    def __init__(
        self,
        git: GitApi,
        gate: Path,
        plan: PlanRepository,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        bus: CommandBus,
        github: GitHubApi,
        pending: EpicRestartRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        main_branch: MainBranch,
    ) -> None:
        self._git = git
        self._gate = gate
        self._plan = plan
        self._records = records
        self._snapshots = snapshots
        self._bus = bus
        self._github = github
        self._pending = pending
        self._now = now
        self._main_branch = main_branch

    def execute(self, request: SetRunStateRequest) -> RunStatePresenter:
        path = record_source(RUN_STATE, story_id=request.story_id)
        self._check_inputs(request)
        earlier = self._records.find_by_request_id(path, request.request_id)
        if earlier is not None:
            return self._answer_again(earlier, request)
        before = Run.from_records(self._records.records(path))
        after, packet, story = self._moved(before, request)
        record = self._records.append(
            path,
            Record.create(
                request.agent_id,
                STATE_CHANGED,
                request.request_id,
                self._fields(before, after, request, story),
                self._now(),
            ),
        )
        self._cost(request, record)
        if request.to is CLAIM:
            self._look_ahead(request.story_id)
            self._dispatch(request, record.id)
        elif request.to is PARKED:
            if after.lab_id is not None:
                self._park(request.story_id, after.lab_id)
            self._retro(request.story_id, str(PARKED))
        return RunStatePresenter(record.id, record.fields.get("from"), str(record.fields["to"]), packet)

    def _look_ahead(self, story_id: str) -> None:
        """Ring the PO when the claimed Story is its unit's last, so the next plan starts early (AD-20).

        One `index()` answers both the build order and the unit, so a Plan PR merged after the claim
        record cannot make the notice name a unit from a plan the caller never held. The plan is read
        after the record, so a plan that cannot be read writes nothing and refuses nothing: the claim
        already happened. The key names the unit and a digest of its path, so a repeat claim of that
        Story finds the item and writes no second one, while a re-planned unit gets its own item.
        """
        try:
            units, stories = self._plan.index()
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("%s: the plan cannot be read for the look-ahead: %s", story_id, error)
            return
        story = next((entry for entry in stories if entry.id == story_id), None)
        if story is None or not last_story_of_unit(story_id, stories):
            return
        unit = next((entry for entry in units if entry.id == story.unit), None)
        if unit is None:
            logger.warning(
                "%s: work unit %s is not in the plan read; no next-unit notice", story_id, story.unit
            )
            return
        request_id = next_unit_request_id(unit)
        log = inbox_log(PO)
        if self._records.find_by_request_id(log, request_id) is not None:
            return
        text = (
            f"The last Story of {unit.id} is claimed; the next unit's plan is due. "
            "Read the plan and open its Plan PR."
        )
        item = notice(PO, request_id, unit.path, summary(text), self._now())
        try:
            written = self._records.append(log, item)
        except Exception as error:  # noqa: BLE001 -- the claim is a fact; its next claim writes the item
            logger.warning("%s: the next-unit notice %s was not written: %r", story_id, request_id, error)
            return
        # The store answers the record a repeated id already wrote; the lookup above is the fast path, so
        # this keeps a write that beat the lookup from ringing the PO a second time.
        if written.id != item.id:
            return
        try:
            self._bus.execute(WakeAgentCommand(PO, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the re-wake check rings again
            logger.warning("%s: the next-unit wake failed: %r", story_id, error)

    def _cost(self, request: SetRunStateRequest, record: Record) -> None:
        """AD-13: take the Story's cost reading after the move; a failed write never fails the move.

        The reading is keyed by the move's own request id, so a replay of this move writes nothing. A
        handler that is not registered counts as a failed write: the move already happened.
        """
        state = str(record.fields["to"])
        try:
            self._bus.execute(RecordRunCostCommand(request.story_id, state, record.request_id))
        except (FactoryError, OSError, LookupError) as error:
            logger.warning(
                "%s: the cost reading after the %s move was not taken: %s", request.story_id, state, error
            )

    def _dispatch(self, request: SetRunStateRequest, claim_id: str) -> None:
        """Send the Story's dispatch after its claim record; a refusal is the loop's to retry (D2).

        The record is written first, so the claim is a fact the Delivery Manager can see; answering an
        error for a move that happened would be a lie, and `ReconcileRunsUseCase` retries the dispatch. A
        refusal because another Story's live Dev holds the Lab answers the holder's name, and the runner
        parks the claim (D31); every other refusal leaves it for the deadline.
        """
        try:
            answer = self._bus.execute(DispatchStoryCommand(request.story_id, str(request.lab_id)))
        except (FactoryError, OSError, LookupError) as error:
            logger.warning("%s: the dispatch after the claim was refused: %s", request.story_id, error)
            return
        refused = getattr(answer, "refused", None)
        if refused:
            self._park_refused_claim(request, claim_id, str(refused))

    def _park_refused_claim(self, request: SetRunStateRequest, claim_id: str, refused: str) -> None:
        """Write the runner's `claimed` → `parked` move, the DM notice and the wake, once per claim.

        The park is a fact AD-6 already gives the runner, and the Delivery Manager decides the next step
        (AD-26, no routing). Every write is keyed by this claim, so a replay writes nothing twice; a run
        that has already moved needs no park.
        """
        path = record_source(RUN_STATE, story_id=request.story_id)
        try:
            run = Run.from_records(self._records.records(path))
        except (FactoryError, OSError) as error:
            logger.warning("%s: the run did not read for the park: %s", request.story_id, error)
            return
        if run.state is not CLAIM:
            return
        try:
            after = run.move(PARKED, RUNNER)
        except RunMoveRefused as error:
            logger.warning("%s: the park move was refused: %s", request.story_id, error)
            return
        reason = park_reason(refused)
        if not self._ring_park(request.story_id, claim_id, reason):
            # The ring is half of AC 2; a store that cannot write it leaves the claim so the next
            # reconcile dispatches again and parks with it.
            return
        move = park_move(run, after, request.story_id, claim_id, reason, self._now())
        try:
            known = self._records.find_by_request_id(path, move.request_id) is not None
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: the park record did not read; the claim stays for the retry: %s",
                request.story_id,
                error,
            )
            return
        if not known:
            try:
                self._records.append(path, move)
            except (FactoryError, OSError) as error:
                logger.warning(
                    "%s: the park move was not written; the claim stays for the retry: %s",
                    request.story_id,
                    error,
                )
                return
        if after.lab_id is not None:
            self._park(request.story_id, after.lab_id)

    def _ring_park(self, story_id: str, claim_id: str, reason: str) -> bool:
        """One DM `notice` naming the holder, keyed by the claim; False when it was not written."""
        item = park_notice(story_id, claim_id, reason, self._now())
        log = inbox_log(DELIVERY_MANAGER)
        try:
            if self._records.find_by_request_id(log, item.request_id) is not None:
                return True
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: the park notice did not read; the claim stays for the retry: %s",
                story_id,
                error,
            )
            return False
        try:
            written = self._records.append(log, item)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the park notice was not written: %s", story_id, error)
            return False
        if written.id != item.id:
            return True
        try:
            self._bus.execute(WakeAgentCommand(DELIVERY_MANAGER, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the re-wake check rings again
            logger.warning("%s: the park wake failed: %r", story_id, error)
        return True

    def _park(self, story_id: str, lab_id: str) -> None:
        """Send the park after its record; a refusal is logged and never raised (D2).

        The record is written first, so the park is a fact the Delivery Manager can see; answering an
        error for a move that happened would be a lie. Nothing retries a lost park, which is the third
        `deferred:` entry in the spec.
        """
        try:
            self._bus.execute(ParkStoryCommand(story_id, lab_id))
        except (FactoryError, OSError, LookupError) as error:
            logger.warning("%s: the park after the record was refused: %s", story_id, error)

    def _retro(self, story_id: str, ending: str) -> None:
        """Ring the DM when this Story ends its work unit, so the retrospective runs (FR-31).

        The notice is the delivery module's to write, and it decides whether the Story ends its unit: the
        story module sends no plan read of its own. The move is already a fact, so a refusal here is logged
        and never raised.
        """
        try:
            self._bus.execute(AnnounceRetroCommand(story_id, ending))
        except RETRO_EDGE_FAILURES as error:
            logger.warning("%s: the retrospective notice after the move was refused: %s", story_id, error)

    def _check_inputs(self, request: SetRunStateRequest) -> None:
        """A claim names the Lab that holds the Story; a review names the SHA it is about."""
        if request.to is CLAIM and request.lab_id is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "lab_id: a claim names the Lab that holds the Story")
        if request.to is REVIEWING and request.sha is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "sha: a `reviewing` move names the SHA under review")

    def _moved(self, before: Run, request: SetRunStateRequest) -> tuple[Run, str | None, Story | None]:
        """This Story's run after the move, the review packet, and the plan Story a claim read."""
        self._check_lab(before, request)
        story = self._plan_check(request)
        try:
            after = before.move(request.to, request.role, request.lab_id)
        except RunMoveRefused as refused:
            raise FactoryError(CODES[refused.code]) from None
        if story is not None:
            self._check_claim(story, request)
            return after, None, story
        if request.to is REVIEWING:
            return after, self._review(before, request), None
        return after, None, None

    def _plan_check(self, request: SetRunStateRequest) -> Story | None:
        """The plan read one move needs: the Story for a claim, and none for a clearing move.

        A claim's first check is plan membership (`epics.md:1256`), and its Story goes on to `can_claim`.
        `parked` and `merged` read the run log and the canon table only: a Story the plan no longer holds
        must stay clearable, or one stale run log would block every claim and could never be cleared.
        Every other move needs plan membership too (`CF411`), so no Session drives a Story the plan lacks.
        """
        if request.to in CLEARING_MOVES:
            return None
        story = self._plan.story(request.story_id)
        return story if request.to is CLAIM else None

    def _check_lab(self, before: Run, request: SetRunStateRequest) -> None:
        """Only a claim names the Lab; no other move re-homes a Story another Lab holds."""
        if request.to is CLAIM or request.lab_id is None or request.lab_id == before.lab_id:
            return
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            f"lab_id: only a claim names the Lab; Story {request.story_id} is held by "
            f"{before.lab_id or 'no Lab'}",
        )

    def _check_claim(self, story: Story, request: SetRunStateRequest) -> None:
        """Every readiness check, then the pause and the two guards, in the criterion's order.

        `self._budget` is passed as a callable: `can_claim` reads the file only after the pause, so a
        corrupt `budget.json` cannot answer before a readiness check or before `CF410`. `self._escalations`
        is passed the same way: only a parked Story at the Review Cycle cap reads that log.
        """
        refusal = can_claim(
            story,
            self._unit(story.unit),
            self._plan.stories(),
            self._runs(),
            self._escalations,
            self._budget,
            self._paused,
            self._restart_pending,
            str(request.lab_id),
        )
        if refusal is not None:
            raise FactoryError(CODES[refusal.code], refusal.detail)

    def _review(self, before: Run, request: SetRunStateRequest) -> str:
        """The review packet, after `CF304` proves CI and the App Validator passed at this SHA.

        The checks and the Story's Holdout results are read once, together, because the gate decides on
        both and the packet reports both. `before.validated_sha` is the SHA the last `validating` move
        itself recorded: a claim SHA that no Validator named is not a validation, and a move of another
        commit is not a review of this PR.
        """
        sha = str(request.sha)
        checks, holdouts = self._review_inputs(sha, request.story_id)
        refusal = review_refusal(checks, holdouts, sha, before.validated_sha)
        if refusal is not None:
            self._blocked(request, sha, refusal)
            raise FactoryError(ErrorCode.REVIEW_NOT_READY, refusal)
        return review_packet(sha, checks, holdouts, self._github.repo_check_runs(sha))

    def _blocked(self, request: SetRunStateRequest, sha: str, refusal: str) -> None:
        """One `health` item for the Delivery Manager, keyed on the Story and the SHA.

        A red check is a fact the DM acts on, and the refusal is also the item's `detail`: the check's
        summary and the last lines of its output, plus the PR and the SHA. A repeated review at the same
        head finds the item and writes no second one. The item never hides the `CF304` refusal.
        """
        try:
            digest = hashlib.sha256(refusal.encode("utf-8")).hexdigest()[:12]
            request_id = f"runner:review-blocked:{request.story_id}:{sha}:{digest}"
            log = inbox_log(DELIVERY_MANAGER)
            if self._records.find_by_request_id(log, request_id) is not None:
                return
            pr = f"PR {request.pr} at " if request.pr is not None else ""
            detail = f"{pr}{sha}:\n{refusal}"[:DETAIL_LIMIT]
            fields = {
                "to": DELIVERY_MANAGER,
                "item": HEALTH,
                "ref": f"pr:{request.pr}:sha:{sha}" if request.pr is not None else f"sha:{sha}",
                "summary": summary(f"Review blocked at {sha[:7]}: {refusal}"),
                "detail": detail,
            }
            item = Record.create(RUNNER, INBOX_ITEM, request_id, fields, self._now())
            self._records.append(log, item)
        except Exception as error:  # noqa: BLE001 -- the refusal is the fact; its item is not
            logger.warning("%s: the review-blocked item was not written: %r", request.story_id, error)

    def _review_inputs(self, sha: str, story_id: str) -> tuple[tuple[CheckRun, ...], list[Record]]:
        """The two reads the gate and the packet share: the SHA's checks and the Story's results."""
        return self._github.check_runs(sha), self._records.records(record_source(HOLDOUTS, story_id=story_id))

    def _unit(self, unit_id: str) -> WorkUnit:
        return next(unit for unit in self._plan.work_units() if unit.id == unit_id)

    def _runs(self) -> list[Run]:
        """Every Story's live run, which `can_claim` reads for `touches` and for the Lab that holds it."""
        return [Run.from_records(self._records.records(path)) for path in self._records.log_paths(RUN_STATES)]

    def _escalations(self) -> tuple[Escalation, ...]:
        """The Escalations log, read only when a claim reaches the capped resume (FR-11).

        A log that cannot be read refuses the claim as `CF413` naming the rescue, so a damaged store never
        crashes a claim and the DM still learns what to do. A line that does not read into an Escalation is
        dropped by `escalations_from`, so one bad record leaves the same refusal.
        """
        try:
            return escalations_from(self._records.records(ESCALATION_LOG))
        except (OSError, ValueError) as error:
            raise FactoryError(
                ErrorCode.STORY_NOT_READY,
                f"`review_cycle`: {ESCALATION_LOG} cannot be read ({error}), so a capped resume cannot be "
                "cleared; raise a `rescue` Escalation and wait for the User's answer, or fix the log",
            ) from None

    def _budget(self) -> Budget | None:
        """Today's `budget.json`, read when the claim order reaches the guards, not before.

        Three cases: no file means nothing is spent yet (`None`); a file that cannot be read, or holds no
        budget, refuses the claim as `CF408` naming the file, so a broken meter or a cut write cannot
        spend past the line; any other file answers the values the guard reads.
        """
        try:
            document = self._snapshots.read(BUDGET)
        except (OSError, ValueError) as error:
            raise FactoryError(
                ErrorCode.BUDGET_LIMIT,
                f"{BUDGET} cannot be read ({error}); delete it or let the meter write it again, then claim",
            ) from None
        if document is None:
            return None
        budget = Budget.from_document(document)
        if budget is None:
            raise FactoryError(
                ErrorCode.BUDGET_LIMIT,
                f"{BUDGET} holds no budget the guard can read; let the meter write it again, then claim",
            )
        return budget

    def _restart_pending(self) -> tuple[str, ...]:
        """The units an Epic restart ask still holds, read when the claim order reaches it.

        A snapshot that does not read refuses the claim as `CF413` naming the restart, so a damaged store
        never lets the Delivery Manager start the next unit while its own restart waits. The runner's own
        `loop` entry has already opened `epic-restart:registry` for it.
        """
        try:
            return tuple(ask.work_unit for ask in self._pending.read())
        except (OSError, TypeError, ValueError) as error:
            raise FactoryError(
                ErrorCode.STORY_NOT_READY,
                f"`epic-restart`: registry/epic-restart.json cannot be read ({error}); fix or delete it, "
                "then claim",
            ) from None

    def _paused(self) -> bool:
        """Whether the Factory is paused, read when the claim order reaches the pause.

        `ControlState.from_document` fails closed, so a `control.json` that cannot be read, is not a JSON
        object, or whose `paused` is not a boolean refuses as paused (`CF410`) naming the file. An absent
        file is a running Factory with no Agent held.

        A `null` body is the one shape this read cannot see: `SnapshotRepository.read` answers None for it
        and for an absent file alike, so refusing it would refuse every claim on a fresh repo.
        """
        try:
            return ControlState.from_document(self._snapshots.read(CONTROL)).paused
        except (OSError, ValueError) as error:
            raise FactoryError(
                ErrorCode.PAUSED,
                f"{CONTROL} cannot be read ({error}); fix it or let `celestia resume` write it, then claim",
            ) from None

    def _fields(
        self, before: Run, after: Run, request: SetRunStateRequest, story: Story | None = None
    ) -> dict[str, Any]:
        """The record's kind fields: the move, the Lab and SHA it is about, and both counters."""
        fields: dict[str, Any] = {
            "story_id": request.story_id,
            "from": None if before.state is None else str(before.state),
            "to": str(after.state),
            "lab_loop": after.lab_loop,
            "review_cycle": after.review_cycle,
        }
        if request.lab_id is not None:
            fields["lab_id"] = request.lab_id
        elif request.to is VALIDATING and before.lab_id is not None:
            # The Delivery Manager reads this record to find the Lab whose Validator owns the run, so
            # the take keeps the Lab even when the Validator names none (Story 4.7).
            fields["lab_id"] = before.lab_id
        if request.to is CLAIM:
            fields["sha"] = self._claim_sha(story)
        elif request.sha is not None:
            fields["sha"] = request.sha
        if request.pr is not None:
            fields["pr"] = request.pr
        if request.reason is not None:
            fields["reason"] = request.reason
        return fields

    def _claim_sha(self, story: Story | None) -> str:
        """A claim records `origin/<main_branch>` for a setup Story, else `origin/staging` (AD-23)."""
        if story is not None and story.kind == SETUP:
            return self._ref_sha(self._main_branch.remote)
        return self._staging_sha()

    def _staging_sha(self) -> str:
        """The `origin/staging` commit a claim records: the one the Story worktree will start from."""
        return self._ref_sha(REMOTE_STAGING_BRANCH)

    def _ref_sha(self, ref: str) -> str:
        sha = self._git.ref_sha(self._gate, ref)
        if sha is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"the gate clone has no `{ref}`; start the Factory again, then claim",
            )
        return sha

    def _answer_again(self, earlier: Record, request: SetRunStateRequest) -> RunStatePresenter:
        """The first record of this request id; the same id from another caller or input is `CF104`."""
        asked: dict[str, Any] = {
            "agent_id": request.agent_id,
            "story_id": request.story_id,
            "to": str(request.to),
        }
        for name in ("lab_id", "pr", "sha", "reason"):
            value = getattr(request, name)
            if value is not None:
                asked[name] = value
        recorded = {name: earlier.fields.get(name) for name in asked}
        recorded["agent_id"] = earlier.agent
        if recorded != asked:
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"request_id: {request.request_id} was used with other input; use a new request id",
            )
        return RunStatePresenter(
            earlier.id,
            earlier.fields.get("from"),
            str(earlier.fields["to"]),
            self._answer_packet(earlier, request),
        )

    def _answer_packet(self, earlier: Record, request: SetRunStateRequest) -> str | None:
        """The packet a repeated `reviewing` call answers with, from a fresh read of the same SHA.

        A cut call retried must still reach the reviewer with the CI and Scenario lines, and the move is
        already a fact, so a read that fails answers no packet instead of an error for a move that
        happened.
        """
        if earlier.fields.get("to") != str(REVIEWING) or request.sha is None:
            return None
        try:
            checks, holdouts = self._review_inputs(str(request.sha), request.story_id)
            repo_checks = self._github.repo_check_runs(str(request.sha))
        except (FactoryError, OSError) as error:
            logger.warning("%s: the packet of a repeated review was not read: %s", request.story_id, error)
            return None
        return review_packet(str(request.sha), checks, holdouts, repo_checks)
