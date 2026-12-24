"""FR-7, FR-8, AD-13, AD-20: whether a Lab may claim a Story now, and which check refuses it.

The order is the acceptance criterion's (`epics.md:1256`): plan membership (`CF411`), the four readiness
checks (`CF413`), then the pause, the daily budget and the plan window `claim_refusal` answers
(`CF410`, `CF408`, `CF409`). The Lab-loop cap, the Review Cycle cap and the parked-Stories cap join the
readiness checks after the holder check, because each is a fact about the Story or its Lab, not about the
Factory's money or its pause. An open Epic restart ask joins them: the Delivery Manager must not claim
another unit's Story while it is about to end its session. The budget is a callable, so it is read only
when the order reaches the guards: a `budget.json` that cannot be read refuses the claim, and that refusal
may not jump a check that comes first. Codes travel as strings because `shared/domain/` owns no error-code
type.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from celestia.shared.domain.constants.timings import (
    LAB_LOOP_CAP,
    LAB_REPLAN_CAP,
    PARKED_STORIES_PER_LAB,
    REVIEW_CYCLE_CAP,
)
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.run import REVIEW_CYCLE_MOVES, Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.rules.budget_guard import PAUSED, claim_refusal
from celestia.shared.domain.rules.touches_overlap import any_overlap

UNKNOWN_STORY = "CF411"
STORY_NOT_READY = "CF413"
DONE = "done"
ANY_PATH = "**"
RESCUE = "rescue"
# FR-8: a re-dispatch from either state is one Lab loop, so only these two spend the cap.
LOOP_STATES = (RunState.BUILDING, RunState.VALIDATING)
LAB_LOOP_LIMIT = LAB_LOOP_CAP + LAB_REPLAN_CAP
# FR-11: only a send-back or a Bronze grade spends a Review Cycle, so only their two states are capped.
REVIEW_STATES = tuple(
    state
    for state in (RunState.REVIEWING, RunState.GRADING)
    if (state, RunState.CLAIMED) in REVIEW_CYCLE_MOVES
)


@dataclass(frozen=True)
class ClaimRefusal:
    """Why a claim is refused: its code, and for `CF413` the check the message names."""

    code: str
    detail: str | None = None


def can_claim(
    story: Story,
    unit: WorkUnit,
    stories: Sequence[Story],
    runs: Sequence[Run],
    escalations: Callable[[], Sequence[Escalation]],
    budget: Callable[[], Budget | None],
    paused: Callable[[], bool],
    restart_pending: Callable[[], Sequence[str]],
    lab_id: str,
) -> ClaimRefusal | None:
    """None when the Lab may claim the Story, else the refusing code in the criterion's order.

    `paused`, `budget`, `escalations` and `restart_pending` are callables, so each is read only when the
    order reaches its check: a `control.json`, a `budget.json`, an Escalation log or the Epic restart
    snapshot that cannot be read refuses the claim, and a refusal from any may not jump a check the
    criterion puts first. `budget` answers None until a meter pass has written `budget.json`, which
    spends nothing. `escalations` is read only for a parked Story at the Review Cycle cap, which is the
    one claim the log decides (FR-11). `restart_pending` names the units an Epic restart ask still holds:
    the Delivery Manager must not start the next unit while it is about to end its session (FR-35).
    """
    plan = {entry.id: entry for entry in stories}
    if story.id not in plan:
        return ClaimRefusal(UNKNOWN_STORY)
    if not unit.approved_by:
        return ClaimRefusal(
            STORY_NOT_READY,
            f"`approved_by`: work unit {unit.id} has no `approved_by` line yet; merge its Plan PR first",
        )
    open_dependency = next((needed for needed in story.depends_on if _status(plan.get(needed)) != DONE), None)
    if open_dependency is not None:
        return ClaimRefusal(
            STORY_NOT_READY,
            f"`depends_on`: Story {open_dependency} is not `done` yet; claim this Story after its `done`",
        )
    running = [run for run in runs if run.running() and run.story_id != story.id]
    clashing = next(
        (run.story_id for run in running if any_overlap(story.touches, _touches(plan, run.story_id))),
        None,
    )
    if clashing is not None:
        return ClaimRefusal(
            STORY_NOT_READY,
            f"`touches`: Story {clashing} runs now and its globs overlap this Story's; wait for it to end",
        )
    holder = next((run for run in runs if run.story_id == story.id and run.held_elsewhere(lab_id)), None)
    if holder is not None:
        return ClaimRefusal(
            STORY_NOT_READY,
            f"Lab {holder.lab_id} still holds Story {story.id}; claim it in {holder.lab_id}, or park it "
            "there first",
        )
    loops = next(
        (run.lab_loop for run in runs if run.story_id == story.id and run.state in LOOP_STATES),
        None,
    )
    if loops is not None and loops >= LAB_LOOP_LIMIT:
        return ClaimRefusal(
            STORY_NOT_READY,
            f"`lab_loop`: Story {story.id} has spent {loops} Lab loops, so the {LAB_LOOP_CAP} loops and "
            f"the one replan are spent; raise a `rescue` Escalation and wait for the User's answer",
        )
    held = next((run for run in runs if run.story_id == story.id), None)
    at_cap = held is not None and held.review_cycle >= REVIEW_CYCLE_CAP
    if at_cap and held.state in REVIEW_STATES:
        return _cycle_refusal(story.id, held.review_cycle)
    # A park and a resume spend no cycle, so a parked Story at the cap would go round the review loop
    # forever. It resumes only once a `rescue` Escalation shows the User was pulled in; the log is read
    # here and nowhere else, so no other claim pays for it (FR-11).
    if at_cap and held.state is RunState.PARKED and not _rescued(escalations(), story.id, held.pr):
        return _cycle_refusal(story.id, held.review_cycle)
    # A parked Story the plan dropped can neither resume (`CF411`) nor be destroyed (`CF405`), so it must
    # not fill the cap: only a Story the plan still holds can be resumed to clear the Lab.
    parked = [
        run
        for run in runs
        if run.state is RunState.PARKED
        and run.lab_id == lab_id
        and run.story_id != story.id
        and run.story_id in plan
    ]
    if len(parked) >= PARKED_STORIES_PER_LAB:
        return ClaimRefusal(
            STORY_NOT_READY,
            f"`parked`: Lab {lab_id} holds {len(parked)} parked Stories, the cap of "
            f"{PARKED_STORIES_PER_LAB}; resume one of them with `to: claimed` before it claims another",
        )
    restarting = next((held for held in restart_pending() if held != story.unit), None)
    if restarting is not None:
        return ClaimRefusal(
            STORY_NOT_READY,
            f"`epic-restart`: the Delivery Manager restarts after {restarting}; claim a Story of "
            f"{restarting} or wait for the restart to land",
        )
    if paused():
        return ClaimRefusal(PAUSED)
    today = budget()
    if today is None:
        return None
    refusal = claim_refusal(today, paused=False)
    return None if refusal is None else ClaimRefusal(refusal)


def _status(story: Story | None) -> str | None:
    return None if story is None else story.status


def _rescued(escalations: Sequence[Escalation], story_id: str, pr: int | None) -> bool:
    """True when a `rescue` Escalation that the User has answered covers this Story (FR-11).

    An `open` rescue does not unlock the resume: the canon parks a Story while its Escalation is open
    (AD-20, `designs/README.md:180`), so the claim that follows the park must still wait for the User. The
    answer turns the record `answered`, the deadline turns it `default-used`, and the DM's close turns it
    `closed`; each of those is an answer, and each unlocks the resume the canon allows
    (`designs/README.md:182`). `story_id` is optional on `agent.escalation.open`, so a rescue that names
    none is matched by the pull request the run recorded instead.
    """
    return any(
        escalation.escalation_kind == RESCUE
        and not escalation.is_open
        and (
            escalation.story_id == story_id
            or (escalation.story_id is None and pr is not None and escalation.pr == pr)
        )
        for escalation in escalations
    )


def _cycle_refusal(story_id: str, cycles: int) -> ClaimRefusal:
    """`CF413` for a claim that would spend a Review Cycle past the cap; its words are the DM's trigger."""
    return ClaimRefusal(
        STORY_NOT_READY,
        f"`review_cycle`: Story {story_id} has spent {cycles} Review Cycles, the cap of "
        f"{REVIEW_CYCLE_CAP}; raise a `rescue` Escalation and wait for the User's answer",
    )


def _touches(plan: dict[str, Story], story_id: str) -> tuple[str, ...]:
    """The Story's globs; a running Story the plan does not hold is read as touching every path.

    A plan and a run log that disagree must stop two Labs writing one file, and the plan is the only
    place a glob list comes from: no list here means the claim cannot prove the two do not meet.
    """
    story = plan.get(story_id)
    return story.touches if story is not None else (ANY_PATH,)
