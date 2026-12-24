"""`runs/<story-id>/state.jsonl` as one Story's run: its last state, its Lab and its loop counters.

The canon Status transitions table (`designs/README.md`) decides every move and names the writer that
owns the target state (AD-11). A move outside the table is `CF302`; a move by a writer that owns another
state is `CF303`. The codes travel as strings because `shared/domain/` owns no error-code type.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.run_state import RUNNING_STATES, RunState

STATE_CHANGED = "run.state-changed"
RUNNER = "runner"
STATE_MOVE_INVALID = "CF302"
NOT_OWNER = "CF303"

# AD-11: the writers of each target state, Role values or the runner. A key is `(from, to)`, and `None`
# is a Story with no run yet. A target two writers own names both: the Dev Agent boots `building`, and
# the runner writes it for a fix-loop head the Dev pushed without the move (AD-6 `:236`, R21).
RUN_STATE_MOVES: dict[tuple[RunState | None, RunState], frozenset[str]] = {
    (None, RunState.CLAIMED): frozenset({"delivery-manager"}),
    (RunState.CLAIMED, RunState.BUILDING): frozenset({"dev", RUNNER}),
    (RunState.CLAIMED, RunState.PARKED): frozenset({"delivery-manager", RUNNER}),
    (RunState.BUILDING, RunState.VALIDATING): frozenset({"validator"}),
    (RunState.BUILDING, RunState.PARKED): frozenset({"delivery-manager"}),
    (RunState.BUILDING, RunState.CLAIMED): frozenset({"delivery-manager"}),
    (RunState.VALIDATING, RunState.REVIEWING): frozenset({"review-lead"}),
    (RunState.VALIDATING, RunState.PARKED): frozenset({"delivery-manager"}),
    (RunState.VALIDATING, RunState.CLAIMED): frozenset({"delivery-manager"}),
    (RunState.REVIEWING, RunState.GRADING): frozenset({RUNNER}),
    (RunState.REVIEWING, RunState.PARKED): frozenset({"delivery-manager"}),
    (RunState.REVIEWING, RunState.CLAIMED): frozenset({"delivery-manager"}),
    (RunState.GRADING, RunState.MERGING): frozenset({RUNNER}),
    (RunState.GRADING, RunState.PARKED): frozenset({"delivery-manager"}),
    (RunState.GRADING, RunState.CLAIMED): frozenset({"delivery-manager"}),
    (RunState.PARKED, RunState.CLAIMED): frozenset({"delivery-manager"}),
    (RunState.PARKED, RunState.MERGING): frozenset({RUNNER}),
    (RunState.MERGING, RunState.MERGED): frozenset({RUNNER}),
    (RunState.CLAIMED, RunState.MERGED): frozenset({RUNNER}),
    (RunState.BUILDING, RunState.MERGED): frozenset({RUNNER}),
    (RunState.VALIDATING, RunState.MERGED): frozenset({RUNNER}),
    (RunState.REVIEWING, RunState.MERGED): frozenset({RUNNER}),
    (RunState.GRADING, RunState.MERGED): frozenset({RUNNER}),
    (RunState.PARKED, RunState.MERGED): frozenset({RUNNER}),
    (RunState.MERGING, RunState.CLAIMED): frozenset({"delivery-manager"}),
}

# FR-8: a re-dispatch after a failed build or validation is one Lab loop; a send-back or a Bronze grade
# is one Review Cycle.
LAB_LOOP_MOVES = frozenset({(RunState.BUILDING, RunState.CLAIMED), (RunState.VALIDATING, RunState.CLAIMED)})
REVIEW_CYCLE_MOVES = frozenset({(RunState.REVIEWING, RunState.CLAIMED), (RunState.GRADING, RunState.CLAIMED)})


class RunMoveRefused(Exception):
    """A move the canon table refuses: `CF302` outside the table, `CF303` by the wrong writer."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Run:
    """One Story's run: the state its log ends on, the Lab that holds it and the loop counters."""

    story_id: str
    state: RunState | None
    lab_id: str | None = None
    lab_loop: int = 0
    review_cycle: int = 0
    sha: str | None = None
    validated_sha: str | None = None
    pr: int | None = None

    @classmethod
    def from_records(cls, records: Iterable[Record]) -> Run:
        """The run a Story's state log describes; a log with no move is a Story no Lab has claimed.

        A move that names no `lab_id` keeps the Lab the earlier move named, and a move that names no
        counter keeps the count it reached. `sha` is the last SHA a move recorded: the claim's start
        commit until a later move names its own (Gap G22). `validated_sha` is only the SHA the last
        `validating` move itself recorded, so a stale claim SHA can never stand in for a validation. `pr`
        is the last pull request a move named, which a rescue Escalation without a `story_id` matches.
        """
        run = cls(story_id="", state=None)
        for record in records:
            if record.kind != STATE_CHANGED:
                continue
            fields = record.fields
            named = fields.get("lab_id")
            sha = fields.get("sha")
            state = _state(fields.get("to"))
            if state is RunState.VALIDATING:
                validated_sha = sha if isinstance(sha, str) and sha else None
            else:
                validated_sha = run.validated_sha
            run = cls(
                story_id=str(fields.get("story_id") or run.story_id),
                state=state,
                lab_id=named if isinstance(named, str) and named else run.lab_id,
                lab_loop=_count(fields.get("lab_loop"), run.lab_loop),
                review_cycle=_count(fields.get("review_cycle"), run.review_cycle),
                sha=sha if isinstance(sha, str) and sha else run.sha,
                validated_sha=validated_sha,
                pr=_pr(fields.get("pr"), run.pr),
            )
        return run

    def move(self, to: RunState, role: str, lab_id: str | None = None) -> Run:
        """This run after the move; the canon table decides the move and the writer that owns it."""
        writers = RUN_STATE_MOVES.get((self.state, to))
        if writers is None:
            raise RunMoveRefused(STATE_MOVE_INVALID)
        if str(role) not in writers:
            raise RunMoveRefused(NOT_OWNER)
        lab_loop, review_cycle = self.cycles()
        return replace(
            self,
            state=to,
            lab_id=lab_id or self.lab_id,
            lab_loop=lab_loop + 1 if (self.state, to) in LAB_LOOP_MOVES else lab_loop,
            review_cycle=review_cycle + 1 if (self.state, to) in REVIEW_CYCLE_MOVES else review_cycle,
        )

    def cycles(self) -> tuple[int, int]:
        """The Lab loops and the Review Cycles this run has counted (FR-8)."""
        return self.lab_loop, self.review_cycle

    def running(self) -> bool:
        """True while the Story's last state occupies a Lab, so its `touches` must not clash (AD-20)."""
        return self.state in RUNNING_STATES

    def held_elsewhere(self, lab_id: str | None) -> bool:
        """True when another Lab still holds this Story, so this Lab cannot claim it (`CF413`)."""
        return self.state not in (None, RunState.MERGED) and self.lab_id not in (None, lab_id)


def _state(value: object) -> RunState | None:
    try:
        return RunState(value)
    except ValueError:
        return None


def _count(value: object, earlier: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else earlier


def _pr(value: object, earlier: int | None) -> int | None:
    """The pull request a move named; a value that is not a number keeps the earlier one."""
    return value if isinstance(value, int) and not isinstance(value, bool) else earlier
