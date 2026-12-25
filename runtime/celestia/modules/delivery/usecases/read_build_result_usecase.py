import logging
import shutil
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.delivery.models.responses.build_result_response import BuildResultResponse
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run, RunMoveRefused
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.build_result import (
    BUILD_RESULT,
    CLAIMED,
    EVIDENCE,
    IN_REVIEW,
    UNKNOWN_COMMIT,
    BuildOutcome,
    PrProof,
    baseline_revision,
    build_outcome,
    has_result,
    pr_wait_outcome,
    repeats_earlier_attempt,
    result_for_head,
)
from celestia.shared.domain.rules.inbox import ITEM, inbox_log, summary
from celestia.shared.domain.rules.live_session import live_dev_session, live_story_dev
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.setup_worktree import (
    SETUP,
    load_worktrees,
    recorded_setup_branch,
    recorded_worktree_branch,
)
from celestia.shared.domain.rules.story_spec import (
    spec_folder_hint,
    spec_paths,
    spec_status,
)
from celestia.shared.domain.rules.story_worktree import branch_is_ours, story_worktree
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUN_STATES = "runs/*/state.jsonl"
RUN_STATE = "run-state"
PUSHES = "pushes"
STATE_CHANGED = "run.state-changed"
BRANCH_PUSHED = "branch.pushed"
RUNNER = "runner"
HEAD = "HEAD"
RUNS = "runs"
DEV_AGENT = Role.DEV.value
SESSIONS = "sessions"
SESSION_STARTED = "session.started"
SESSION_ID = "session_id"
DM = Role.DELIVERY_MANAGER.value
VALIDATOR = Role.VALIDATOR.value
BUILD_RESULT_ITEM = "build-result"
STORY_END = "story-end"
OPEN = "OPEN"
SETUP_PREFIX = f"{SETUP}/"


def _pr_number(value: object) -> int | None:
    """The PR number a field holds; `bool` is not one, because `True` would print as `#True`."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


class ReadBuildResultUseCase:
    """`hook.stop` and `loop`: read one Story's build result from its worktree (AD-6, `modules.md:154`).

    Only files answer: the spec's `status:` line, `HEAD` against the claim's `sha`, `git status`, and the
    branch's changed paths. The spec is the text of the commit `HEAD` names, so the result describes what
    the branch pushes and an uncommitted flip stays `blocked`; a setup Story is the one exception, because
    its spec never exists on `main` and the flip stays uncommitted in its worktree (AD-23, J13). The
    model's text is never read, `FACTORY_RESULT` included (AD-6 `:236`). A result is written once per
    attempt and per HEAD: a repeat read of the same HEAD writes nothing, so the loop that follows cannot
    turn one build into two records, and a commit made after the read is read again.

    Run evidence moves to `runs/<story-id>/` before `git status` is read, so `dirty` means "work the Story
    PR would miss" and not "the files the runner is about to take away" (AD-6 `:237`, D3). The one move
    here is a fix-loop head's `claimed → building`, written because the Dev pushed without it (AD-6
    `:236`); nothing here writes `done`, and `validating` is the App Validator's and `reviewing` is the
    Review Lead's (AD-11 `:341-342`).

    An `in-review` result waits for its PR: the remote branch must hold `HEAD` and an open Story PR must
    have that head before the result is written and the session ends. The wait belongs to the Dev session
    that owns the attempt, so a re-dispatch at the same `HEAD` waits its own time (Story 9.3 G1). Its
    first sighting lives in this use case's memory, so a runner restart restarts it.
    """

    def __init__(
        self,
        records: RecordRepository,
        registry: RegistryRepository,
        git: GitApi,
        github: GitHubApi,
        app_token: AppTokenApi,
        config: ConfigRepository,
        locks: SessionLockApi,
        process: ProcessApi,
        bus: CommandBus,
        home: FactoryHome,
        clock: ClockApi,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        snapshots: SnapshotRepository | None = None,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._records = records
        self._registry = registry
        self._git = git
        self._github = github
        self._app_token = app_token
        self._config = config
        self._locks = locks
        self._process = process
        self._bus = bus
        self._home = home
        self._clock = clock
        self._now = now
        self._snapshots = snapshots
        # One guarded `worktrees.json` read per pass, so a malformed file logs once and loses no Story.
        self._worktrees: dict | None = None
        self._worktrees_transient = False
        self._worktrees_read = False
        # The first sighting of each Dev session's attempt in `in-review` with no PR; a restart loses it
        # (G1).
        self._first_seen: dict[tuple[str, str], datetime] = {}
        # Evidence moved out of the worktree before the verdict, kept per Dev session's attempt for the
        # read that writes the result.
        self._evidence: dict[tuple[str, str], list[str]] = {}
        # One warning per skipped fact, so a stalled run is explained without one line per tick.
        self._warned: set[tuple[str, ...]] = set()

    def execute(self, session_id: str) -> BuildResultResponse:
        """`hook.stop`: a turn ended, so read the build of the Dev Agent session that ended.

        A session of any other Role answers nothing: `hooks.md:35` gives the `Stop` event to the Dev
        Agent, and the six other Roles share the same registered hook. Every written result ends the
        session with `story-end`: an `in-review` build has no more work for it (FR-36), and a `blocked`
        build must release the Story before the Delivery Manager can re-dispatch it, because
        `DispatchStoryUseCase` answers `CF602` while a live Dev Agent holds it (AD-1 `:125`,
        `epics.md:1328-1329`). The DM's claim is written first, so `ReconcileRunsUseCase` retries the
        dispatch once the shutdown finishes and no Lab loop is lost (Story 4.8).

        An `in-review` spec with no PR at `HEAD` writes nothing and this returns, so the session keeps
        running until the wait ends or the PR appears (Story 9.3 AC1). The hook does no network call: the
        proof and the stop are the loop's, because `hooks.md:14` budgets `Stop` at 2 s.
        """
        self._worktrees_read = False
        session = self._session(session_id)
        if session.role is not Role.DEV or session.story_id is None:
            return BuildResultResponse()
        records = self._records.records(record_source(RUN_STATE, story_id=session.story_id))
        # Only a `claimed` read uses the push records, so a `building` turn end never pays their read (R1-15-5).
        pushes = self._pushes() if Run.from_records(records).state is RunState.CLAIMED else ()
        outcome = self._read(
            session.story_id,
            records,
            prove=False,
            attempt=session.session_id,
            live=True,
            pushes=pushes,
        )
        if outcome is not None:
            self._bus.execute(StopSessionCommand(session.agent_id, STORY_END))
        return BuildResultResponse()

    def execute_loop(self) -> BuildResultResponse:
        """`loop`: read every `building` run, and a `claimed` run whose Dev is live, and retry a lost
        `story-end` stop.

        This runs before the reconcile pass, so the record a killed Dev Agent never wrote is in the log
        the reconcile reads in the same loop. A run whose Dev lives is read too: only the loop calls `gh`,
        so the `Stop` hook alone could never prove the PR (T1). A live Dev Agent whose run already holds a
        result at its HEAD is stopped again, whatever state the run moved to since (T2).
        """
        self._worktrees_read = False
        sessions = self._sessions()
        if sessions is None:
            return BuildResultResponse()
        pushes = self._pushes()
        for path in self._records.log_paths(RUN_STATES):
            try:
                self._pass(path, sessions, pushes)
            except (FactoryError, OSError) as error:
                # One Story never stops the pass; the next loop reads the same run again.
                logger.warning("%s: the build result was not read: %s", path, error)
        return BuildResultResponse()

    def _pass(self, path: str, sessions: list[Session], pushes: Sequence[Record]) -> None:
        records = self._records.records(path)
        run = Run.from_records(records)
        if run.lab_id is None:
            return
        agent_id = f"{run.lab_id}-{DEV_AGENT}"
        live = live_story_dev(sessions, run.story_id, agent_id, self._locks, self._process) is not None
        claim = self._claim(records)
        head = None
        branch = None
        if run.state is RunState.CLAIMED:
            # A fix-loop Dev may push without the `building` move (R21): the pushed head is the fact.
            # A run with no live Dev waits for the reconcile instead.
            if not live:
                self._warn_unnamed_dev(run.story_id, agent_id, sessions)
                self._forget_story(run.story_id)
                return
            head = self._claimed_head(records, pushes, run)
            branch = self._own_branch(run)
            if head is None:
                self._forget_story(run.story_id)
                return
        elif live:
            # The lost-stop retry needs the head whatever state the run moved to since.
            head = self._head(run)
        if live and has_result(records, head):
            self._bus.execute(StopSessionCommand(agent_id, STORY_END))
        if run.state is RunState.CLAIMED:
            self._write_building(run, head, claim)
            records = self._records.records(path)
        elif run.state is not RunState.BUILDING:
            self._forget_story(run.story_id)
            return
        if head is None:
            head = self._head(run)
        outcome = self._read(
            run.story_id,
            records,
            prove=True,
            live=live,
            pushes=pushes,
            head=head,
            claim=claim,
            branch=branch,
        )
        if outcome is not None:
            self._bus.execute(StopSessionCommand(agent_id, STORY_END))

    def _claim(self, records: Sequence[Record]) -> Record | None:
        """The newest `claimed` move: one record per attempt, and its id keys the runner's own writes.

        The pair `(head, claim id)` is what makes a re-claim at an unchanged head a new attempt: a
        `parked → claimed` or `merging → claimed` move raises neither counter, so only the claim record
        separates the attempt from the one before it (R2-15-2).
        """
        claim = None
        for record in records:
            if record.kind == STATE_CHANGED and record.fields.get("to") == CLAIMED:
                claim = record
        return claim

    def _claimed_head(self, records: Sequence[Record], pushes: Sequence[Record], run: Run) -> str | None:
        """The newest push of this Story's own branch after its newest claim, or None.

        `git` HEAD can name a commit the Dev never pushed, and a push before the claim belongs to the
        attempt before it, so only a push in this attempt names the head the PR can carry (R21). A push
        of another branch that happens to carry the Story id is not that branch either (R1-15-2), so the
        record's branch must name the worktree's own branch.
        """
        own = self._own_branch(run)
        if own is None:
            return None
        claimed_at = None
        for record in records:
            if record.kind == STATE_CHANGED and record.fields.get("to") == CLAIMED:
                claimed_at = record.time
        if claimed_at is None:
            return None
        newest = None
        for record in pushes:
            if record.kind != BRANCH_PUSHED or record.fields.get("story_id") != run.story_id:
                continue
            sha = record.fields.get("sha")
            if not isinstance(sha, str) or not sha or record.time <= claimed_at:
                continue
            branch = record.fields.get("branch")
            if branch != own:
                # The Dev's push was seen and cannot be this Story's PR: say so once, or it looks lost.
                self._warn_once(
                    ("branch", run.story_id, sha, str(branch)),
                    "%s: the push of %s at %s is not the Story's branch %s; this push is not read",
                    run.story_id,
                    branch,
                    sha[:12],
                    own,
                )
                continue
            if newest is None or record.time > newest.time:
                newest = record
        return None if newest is None else str(newest.fields["sha"])

    def _own_branch(self, run: Run) -> str | None:
        """The branch `worktrees.json` recorded for this Story's worktree, or the live one when none does.

        The record is written at dispatch, before the Dev starts, and the refresh never changes it. The
        live checkout is only where the Dev happens to be: a Dev that switched to `story/<id>-alt` still
        has the recorded branch as its PR branch (R2-15-1). An absent or entry-less record is a stall
        nobody can explain, so it warns once and falls back to the live checkout (R3). A feature Story
        owns `story/<id>-…`; a setup Story owns only the `setup/<slug>` branch its entry records.
        """
        worktree = story_worktree(self._home.work, run.lab_id, run.story_id)
        document, _ = self._worktrees_document()
        branch = recorded_worktree_branch(document, worktree)
        if branch is None:
            self._warn_once(
                ("branch-record", run.story_id, str(worktree)),
                "%s: worktrees.json names no branch for %s; the live checkout answers this pass",
                run.story_id,
                worktree,
            )
            branch = self._git.current_branch(worktree)
        if branch is None:
            return None
        setup = recorded_setup_branch(document, worktree)
        return branch if branch_is_ours(run.story_id, branch, setup) else None

    def _warn_unnamed_dev(self, story_id: str, agent_id: str, sessions: list[Session]) -> None:
        """Say once that the Lab's Dev entry names no Story, so a claimed run waits with a reason.

        `live_story_dev` requires the entry to name this Story (R1-15-3); the wider rule still answers
        the entry as live, so the reconcile will not re-dispatch while it runs. Naming that limit is the
        only signal the run leaves until the session ends (R2-15-5).
        """
        entry = live_dev_session(sessions, story_id, agent_id, self._locks, self._process)
        if entry is None or entry.story_id is not None:
            return
        self._warn_once(
            ("dev", story_id, agent_id),
            "%s: %s is live but names no Story; this claimed run waits for that session to end",
            story_id,
            agent_id,
        )

    def _warn_once(self, key: tuple[str, ...], text: str, *arguments: object) -> None:
        """One warning per fact: a stalled run is explained without one line per tick."""
        if key in self._warned:
            return
        self._warned.add(key)
        logger.warning(text, *arguments)

    def _write_building(self, run: Run, head: str, claim: Record | None) -> None:
        """Record the `claimed → building` move a live Dev's push proves but the Dev never wrote (R21).

        The move is keyed on the head and the claim's own id, so a replayed loop writes it once while a
        re-claim at the same head — even `parked → claimed` or `merging → claimed`, which raise neither
        counter — writes its own move instead of hitting the earlier attempt's id (R2-15-2). A refusal or
        a failed append is logged and the read continues, because a missing move must not hide a result.
        """
        try:
            moved = run.move(RunState.BUILDING, RUNNER, lab_id=run.lab_id)
        except RunMoveRefused as error:
            logger.warning(
                "%s: the building move was refused (%s); the read continues", run.story_id, error.code
            )
            return
        fields: dict[str, object] = {
            "story_id": run.story_id,
            "from": str(run.state),
            "to": str(moved.state),
            "lab_id": moved.lab_id,
            "sha": head,
            "lab_loop": moved.lab_loop,
            "review_cycle": moved.review_cycle,
        }
        path = record_source(RUN_STATE, story_id=run.story_id)
        assert path is not None
        claim_id = claim.id if claim is not None else "claim"
        request_id = f"{RUNNER}:building:{run.story_id}:{head}:{claim_id}"
        record = Record.create(RUNNER, STATE_CHANGED, request_id, fields, self._now())
        try:
            self._records.append(path, record)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the building move did not write; the read continues: %s", run.story_id, error)
            return
        # AD-13: the runner's own state takes a reading, as every move does; a refusal never hides it.
        try:
            self._bus.execute(RecordRunCostCommand(run.story_id, str(moved.state), request_id))
        except (FactoryError, OSError, LookupError) as error:
            logger.warning(
                "%s: the cost reading after the building move was not taken: %s", run.story_id, error
            )

    def _pushes(self) -> list[Record]:
        """The `branch.pushed` records of the pass; a read fault answers none and logs once."""
        path = record_source(PUSHES)
        if path is None:
            return []
        try:
            return list(self._records.records(path))
        except (FactoryError, OSError) as error:
            logger.warning("pushes.jsonl did not read; no claimed head is read: %s", error)
            return []

    def _head(self, run: Run) -> str | None:
        """The HEAD of this Story's worktree, or None when the pass cannot read one."""
        return self._git.ref_sha(story_worktree(self._home.work, run.lab_id, run.story_id), HEAD)

    def _read(
        self,
        story_id: str,
        records: list[Record],
        prove: bool,
        attempt: str | None = None,
        live: bool = False,
        pushes: Sequence[Record] = (),
        head: str | None = None,
        claim: Record | None = None,
        branch: str | None = None,
    ) -> BuildOutcome | None:
        """One run's result, written and reported; None when this attempt is read already, not building,
        waiting for its PR, or a turn that ended before a build verdict.

        `prove` is True only on the loop path: the hook answers in 2 s and never fetches or calls `gh`
        (`hooks.md:14`). `attempt` is the hook's own `session_id`; the loop names this Story's newest Dev
        launch when the caller leaves it out (G1, H2). A `claimed` run is read only while its Dev is live,
        and its head comes from the push records, not from `git`: HEAD can name a commit the Dev never
        pushed, which would then wait for a PR that cannot exist (R21).
        """
        run = Run.from_records(records)
        if run.lab_id is None:
            return None
        if run.state is not RunState.BUILDING and not (run.state is RunState.CLAIMED and live):
            return None
        if head is None:
            if run.state is RunState.CLAIMED:
                head = self._claimed_head(records, pushes, run)
                branch = self._own_branch(run)
            else:
                head = self._head(run)
        if run.state is RunState.CLAIMED and head is None:
            # No push after the claim names a head: the reconcile re-dispatches the run.
            self._forget_story(story_id)
            return None
        if attempt is None:
            attempt = self._attempt(story_id, run.lab_id, run.lab_loop)
            # A newer Dev session is the attempt now: every older key of this Story is stale (L1).
            self._forget_story(story_id, keep=attempt)
        if claim is None:
            claim = self._claim(records)
        baseline = baseline_revision(records)
        worktree = story_worktree(self._home.work, run.lab_id, story_id)
        if has_result(records, head):
            # The head's result is written: only a PR that arrived late is news.
            if prove:
                self._ring_late(story_id, run.lab_id, records, worktree, head)
            return None
        moved = self._keep_evidence(worktree, story_id)
        self._kept_evidence(story_id, attempt, moved)
        specs = (
            self._worktree_specs(worktree, story_id)
            if self._setup_worktree(worktree)
            else self._committed_specs(worktree, head, story_id)
        )
        paths = tuple(path for path, _ in specs)
        # A helper file can take the Story's prefix too; only the spec holds a `status:` line.
        spec_path, status = next(
            ((path, found) for path, text in specs if (found := spec_status(text)) is not None),
            (paths[0] if paths else spec_folder_hint(story_id, self._layout), None),
        )
        outcome = build_outcome(
            status,
            head,
            baseline,
            self._git.changed_paths(worktree, baseline, head)
            if head is not None and baseline is not None
            else (),
            paths,
            story_id,
            live,
            self._layout,
        )
        if outcome is None:
            # A turn that ended before a verdict leaves no wait behind (G3).
            self._forget_wait(story_id, attempt)
            return None
        if outcome.status == IN_REVIEW and not prove:
            return None
        if prove and live and repeats_earlier_attempt(records, head, outcome):
            # The files still describe the build before the re-dispatch: the Dev has not committed yet.
            return None
        outcome = self._await_pr(story_id, worktree, head, outcome, attempt, branch)
        if outcome is None:
            return None
        # A worktree this read cannot inspect counts as uncommitted work: no HEAD means no commit to read.
        dirty = True if head is None else bool(self._git.status(worktree))
        evidence = self._kept_evidence(story_id, attempt, [])
        record = self._write(story_id, outcome, spec_path, head, baseline, dirty, evidence, claim)
        self._evidence.pop((story_id, attempt), None)
        if record is None:
            return None
        self._ring(story_id, run.lab_id, record, outcome)
        return outcome

    def _attempt(self, story_id: str, lab_id: str, lab_loop: int) -> str:
        """The Dev session that owns this Story's attempt; the Lab loop count only when none names it.

        A reconcile re-dispatch starts a new Dev session but writes no `run.state-changed`, so the loop
        count stays the same and cannot name the attempt (G1). The Lab serves several Stories, so the
        newest `session.started` counts only when its `story_id` is this Story's (H2).
        """
        path = record_source(SESSIONS, agent_id=f"{lab_id}-{DEV_AGENT}")
        assert path is not None
        started = [
            str(record.fields[SESSION_ID])
            for record in self._records.records(path)
            if record.kind == SESSION_STARTED
            and record.fields.get(SESSION_ID)
            and record.fields.get("story_id") == story_id
        ]
        return started[-1] if started else f"loop:{lab_loop}"

    def _await_pr(
        self,
        story_id: str,
        worktree: Path,
        head: str | None,
        outcome: BuildOutcome,
        attempt: str,
        branch: str | None = None,
    ) -> BuildOutcome | None:
        """The outcome once its PR proof holds, or None while the wait runs.

        Only an `in-review` build needs the proof: a `blocked` build already names its reason and keeps
        its DM ring (Story 9.3 G2). The wait belongs to the Dev session that owns the attempt, so a
        re-dispatch at the same HEAD waits its own time and never inherits the attempt before it (G1). Its
        length is awake time (`ClockApi.awake_since`), so a Mac sleep never expires it (H1). The first
        sighting is set before the proof, so a fault at the first read starts the clock (H3); a read fault
        gives no verdict and leaves the clock running, so a lasting outage still ends in `blocked` at the
        next read that succeeds and finds no PR (T7, G2).
        """
        if head is None or outcome.status != IN_REVIEW:
            self._forget_wait(story_id, attempt)
            return outcome
        key = (story_id, attempt)
        first_seen = self._first_seen.setdefault(key, self._now())
        proof = self._pr_at_head(worktree, story_id, head, branch)
        if proof is None:
            # A read fault is not "no PR": nothing is written and the clock keeps its first sighting.
            return None
        outcome = pr_wait_outcome(
            outcome,
            proof.present,
            self._clock.awake_since(first_seen).total_seconds,
            self._config.load().factory.timeouts.build_pr_wait_min,
            head,
        )
        if outcome is not None:
            if proof.present and proof.number is not None and outcome.status == IN_REVIEW:
                outcome = replace(outcome, pr=proof.number)
            self._forget_wait(story_id, attempt)
        return outcome

    def _forget_wait(self, story_id: str, attempt: str) -> None:
        """Drop one attempt's wait: it wrote its result, left `in-review`, or ended."""
        self._first_seen.pop((story_id, attempt), None)

    def _forget_story(self, story_id: str, keep: str | None = None) -> None:
        """Drop this Story's wait and evidence entries, except `keep`'s attempt (L1).

        A run that leaves `building` or a newer Dev session that takes over leaves no live attempt, so
        neither map keeps a key that no later read can write or reclaim.
        """
        for key in [key for key in self._first_seen if key[0] == story_id and key[1] != keep]:
            self._first_seen.pop(key, None)
        for key in [key for key in self._evidence if key[0] == story_id and key[1] != keep]:
            self._evidence.pop(key, None)

    def _pr_at_head(
        self, worktree: Path, story_id: str, head: str, branch: str | None = None
    ) -> PrProof | None:
        """The proof when the remote Story branch and an open PR both name `head`; `PrProof(False)` when
        absent; None on a failed read.

        `branch` is the branch the claimed read used, from the record; a `building` read names none and
        proves against the live checkout, whose `HEAD` it read. A fetch and two `gh` reads are the honest
        cost of proving it. A failure answers None so the caller waits instead of writing a false `no PR`
        (T7). Only an explicitly open PR at `head` proves the build (T6, T12); its number is the fact the
        record and the Delivery Manager need (D31).
        """
        live = self._git.current_branch(worktree)
        # A detached checkout names no branch to prove; the record's branch still does.
        if live is None and branch is None:
            return PrProof(False)
        branch = branch or live
        assert branch is not None
        if branch.startswith(SETUP_PREFIX):
            document, transient = self._worktrees_document()
            recorded = recorded_setup_branch(document, worktree)
            # An IO fault is unknown: the read waits. A readable file with no record is "never", and a
            # malformed body is replaceable, so the normal wait still ends in `blocked`.
            if transient:
                return None
            if recorded is None or branch != recorded:
                return PrProof(False)
        elif not branch_is_ours(story_id, branch):
            return PrProof(False)
        try:
            self._git.fetch(worktree, self._app_token.current())
            if self._git.ref_sha(worktree, f"origin/{branch}") != head:
                return PrProof(False)
            pull = self._github.find_pr(branch)
            if pull is None:
                return PrProof(False)
            state = self._github.read_pr(pull.number)
        except FactoryError as error:
            logger.warning("%s: the Story PR did not read, the build result waits: %s", story_id, error)
            return None
        if state.state == OPEN and state.head_sha == head:
            return PrProof(True, pull.number)
        return PrProof(False)

    def _worktrees_document(self) -> tuple[dict | None, bool]:
        """The one `worktrees.json` read of this pass; the helper logs a malformed file once."""
        if not self._worktrees_read:
            document, readable, replaceable = load_worktrees(self._snapshots)
            self._worktrees = document
            self._worktrees_transient = not readable and not replaceable
            self._worktrees_read = True
        return self._worktrees, self._worktrees_transient

    def _ring_late(
        self, story_id: str, lab_id: str, records: list[Record], worktree: Path, head: str | None
    ) -> None:
        """Ring once when a PR appears for a recorded `in-review` head (AC5).

        The Validator item is the marker: an item whose `ref` is the result's id means this head was rung
        already, so no second fetch or `gh` read is spent. A recorded `blocked` head is not rung: its DM
        item already names the reason (G2).
        """
        if head is None:
            return
        record = result_for_head(records, head)
        if record is None or record.fields.get("status") != IN_REVIEW:
            return
        validator = f"{lab_id}-{VALIDATOR}"
        if any(item.fields.get("ref") == record.id for item in self._records.records(inbox_log(validator))):
            return
        proof = self._pr_at_head(worktree, story_id, head)
        if proof is None or not proof.present:
            return
        self._ring(story_id, lab_id, record, BuildOutcome(IN_REVIEW), pr=proof.number)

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
        for path in spec_paths(self._git.ls_tree(worktree, head), story_id, self._layout):
            text = self._git.file_at(worktree, head, path)
            if text is not None:
                found.append((path, text))
        return tuple(found)

    def _setup_worktree(self, worktree: Path) -> bool:
        """True when the record says this worktree is a `kind: setup` Story's, else the live prefix.

        A setup Story branches from `main`, where its spec does not exist, so the Dev writes the spec in
        the worktree and leaves the flip uncommitted; the PR carries product files only (AD-23, J13). The
        record decides, so a setup worktree on a side branch still reads its worktree spec.
        """
        document, transient = self._worktrees_document()
        if not transient:
            if recorded_setup_branch(document, worktree) is not None:
                return True
            if recorded_worktree_branch(document, worktree) is not None:
                return False
        branch = self._git.current_branch(worktree)
        # An IO fault or an entry-less record is unknown: the branch prefix still answers.
        return branch is not None and branch.startswith(SETUP_PREFIX)

    def _worktree_specs(self, worktree: Path, story_id: str) -> tuple[tuple[str, str], ...]:
        """This Story's specs in the worktree, including an uncommitted flip, with their text.

        Only a setup Story reads its spec here; every other Story reads the commit `HEAD` names, because
        its PR carries the spec (`_committed_specs`).
        """
        found = []
        for folder in (self._layout.specs, self._layout.implementation_artifacts):
            root = worktree / folder
            if not root.is_dir():
                continue
            found.extend(
                path.relative_to(worktree).as_posix() for path in root.rglob("*.md") if path.is_file()
            )
        return tuple(
            (path, (worktree / path).read_text(encoding="utf-8"))
            for path in spec_paths(found, story_id, self._layout)
        )

    def _keep_evidence(self, worktree: Path, story_id: str) -> list[str]:
        """Move the run's own result file and saved patches out of the worktree, before the PR exists."""
        folder = worktree / self._layout.implementation_artifacts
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

    def _kept_evidence(self, story_id: str, attempt: str, moved: list[str]) -> list[str]:
        """Every path this attempt's earlier reads moved out, plus this read's, in order.

        The hook moves evidence before it knows whether a result is written, so the memory carries the
        paths to the loop pass that writes it (T8). Evidence belongs to the Dev session that owns the
        attempt, not to a commit: the Dev can commit the flip after the move, so a later HEAD of the same
        attempt still carries the paths, and a new session never inherits them (G1).
        """
        key = (story_id, attempt)
        if moved:
            kept = self._evidence.setdefault(key, [])
            kept.extend(path for path in moved if path not in kept)
        return list(self._evidence.get(key, ()))

    def _write(
        self,
        story_id: str,
        outcome: BuildOutcome,
        spec_path: str,
        head: str | None,
        baseline: str | None,
        dirty: bool,
        evidence: list[str],
        claim: Record | None,
    ) -> Record | None:
        """One `run.build-result`, keyed by the attempt's HEAD and claim; None when it has one already.

        The key carries the head and the claim record's id, so a re-claim at the same HEAD writes its own
        result instead of colliding with the attempt before it (`CF104`): the counters alone miss
        `parked → claimed` and `merging → claimed`, which raise neither (R2-15-2). A repeat read of the
        same attempt answers the first record: `append` returns it when the content matches, and a store
        that raises `CF104` for it is answered here with the record it already holds. A run that ends with
        no commit still writes a record, so the reconcile stops re-dispatching it: the schema needs a full
        SHA, so the missing one is git's null id and the `reason` names it.
        """
        head_sha = head or UNKNOWN_COMMIT
        claim_id = claim.id if claim is not None else "claim"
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
        if outcome.status == IN_REVIEW and outcome.pr is not None:
            fields["pr"] = outcome.pr
        if evidence:
            fields["evidence"] = evidence
        path = record_source(RUN_STATE, story_id=story_id)
        record = Record.create(
            RUNNER,
            BUILD_RESULT,
            f"{RUNNER}:build:{story_id}:{head_sha[:12]}:{claim_id}",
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

    def _ring(
        self,
        story_id: str,
        lab_id: str,
        record: Record,
        outcome: BuildOutcome,
        pr: int | None = None,
    ) -> None:
        """One `build-result` item to the DM, and to the Lab's Validator for an `in-review` head.

        A failed wake never hides a written result: the item is written, so the next tick rings again
        (D16). The Validator's summary names the SHA to validate (`01-claim-and-build.puml:108`). `pr` is
        the late ring's proof, for a record written before the field existed.
        """
        text = f"Story {story_id} build result: {outcome.status}"
        named = _pr_number(record.fields.get("pr"))
        if named is None:
            named = _pr_number(pr)
        if named is not None:
            text = f"{text} at PR #{named}"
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
        self._wake(DM)
        if outcome.status != IN_REVIEW:
            return
        validator = f"{lab_id}-{VALIDATOR}"
        sha = record.fields.get("head")
        check = f"Story {story_id} build result: {outcome.status}; validate {str(sha)[:12]}"
        item = Record.create(
            RUNNER,
            ITEM,
            f"{RUNNER}:{BUILD_RESULT_ITEM}:{record.id}",
            {"to": validator, "item": BUILD_RESULT_ITEM, "ref": record.id, "summary": summary(check)},
            self._now(),
        )
        self._records.append(inbox_log(validator), item)
        self._wake(validator)

    def _wake(self, agent_id: str) -> None:
        try:
            self._bus.execute(WakeAgentCommand(agent_id, BUILD_RESULT_ITEM))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the build-result wake failed: %r", agent_id, error)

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
