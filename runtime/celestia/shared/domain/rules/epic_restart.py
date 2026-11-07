"""FR-35: the two shared Roles that start each Epic fresh, and what the runner can observe about them.

An Epic ends with a Retro PR; the Delivery Manager and the Review Lead then write a Handover Note, do
their final save and restart, so neither carries a full, stale context into the next Epic. The stop order
reads the save only (AD-1), so the handover is not enforced: the notice asks for it first, and
`ConfirmFinalSaveUseCase` logs a missed one when a save arrives with no `epic` note since its notice.
"""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

from celestia.shared.domain.entities.compaction_state import moment_of
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.rules.plan_lookahead import unit_digest
from celestia.shared.domain.rules.shutdown_notice import SAVE
from celestia.shared.domain.types.session_verdict import EndReason

HANDOVER = "handover.written"
SESSION_ENDED = "session.ended"
EPIC = "epic"
EPIC_RESTART: EndReason = "epic-restart"
NOTICE_PREFIX = "runner:notice:epic-restart"
# A unit has ended when every one of its Stories reached one of these.
ENDED = frozenset({RunState.MERGED, RunState.PARKED})
# The states in which the Review Lead is reading a PR or an app; an Epic restart waits for them to clear.
IN_REVIEW = frozenset({RunState.REVIEWING, RunState.VALIDATING})

# AD-1: the two long-lived Roles whose context must not cross an Epic edge.
EPIC_RESTART_ROLES: tuple[Role, ...] = (Role.DELIVERY_MANAGER, Role.REVIEW_LEAD)


def epic_restart_notice(work_unit: str) -> str:
    """One line for an Epic restart: the Handover Note command first, then the save.

    The line is longest for a quick unit, `spec-` plus twenty characters: the command and the save alone
    fill it then, so the fixed prose is nothing and the save is never cut.
    """
    return f"`{handover_command(work_unit)}`. {SAVE}"


def handover_command(work_unit: str) -> str:
    """The one command that writes the note, with the unit and the request id its schema requires."""
    return f"celestia handover write --scope epic --work-unit {work_unit} --request-id <id> --text <note>"


def epic_restart_key(unit: WorkUnit, story_id: str | None, role: str) -> str:
    """One Role's item key for one ending of a unit.

    The unit's last Story marks the ending: a re-planned unit gains Stories, so its next ending answers a
    new key and the Role restarts again. A plan that names no Story falls back to the path digest that
    `unit_key` uses (`plan_lookahead`), so a key still differs between one plan of the unit and the next.
    """
    marker = story_id if story_id is not None else unit_digest(unit)
    return f"{NOTICE_PREFIX}:{unit.id}:{marker}:{role}"


def unit_last_story(unit: str, stories: Sequence[Story]) -> str | None:
    """The plan's last Story of this unit, or None when the plan holds no Story of it."""
    return next((story.id for story in reversed(stories) if story.unit == unit), None)


def unit_still_running(unit: str, stories: Sequence[Story], runs: Iterable[Run]) -> str | None:
    """The id of a Story of this unit that has not ended, or None when every one is merged or parked.

    A Story with no run state counts as not ended: a state that did not read is not a merge, and a
    re-planned unit can gain work after its Retro PR merged. A restart that walks past either loses the
    Story it was running.
    """
    ended = {run.story_id for run in runs if run.state in ENDED}
    return next((story.id for story in stories if story.unit == unit and story.id not in ended), None)


def review_in_flight(runs: Iterable[Run]) -> str | None:
    """The Story the Review Lead still reviews or validates, of any unit, or None when it is free.

    The Review Lead ends with the Epic like the Delivery Manager; a restart that lands mid-review kills
    that review, so it waits for the run to leave the review states.
    """
    return next((run.story_id for run in runs if run.state in IN_REVIEW), None)


def epic_handover_written(records: Iterable[Record], noticed_at: datetime) -> bool:
    """True when an `epic` Handover Note was written at or after the step's notice."""
    return any(
        record.kind == HANDOVER
        and record.fields.get("scope") == EPIC
        and _at_or_after(record.time, noticed_at)
        for record in records
    )


def epic_session_ended(records: Iterable[Record], requested_at: datetime) -> bool:
    """True when a launch of this Role ended with `epic-restart` at or after the ask.

    A notice and an inbox key prove that a request was written, not that the session ended: only this
    record, or the step it left in the stop order, proves the restart happened.
    """
    return any(
        record.kind == SESSION_ENDED
        and record.fields.get("end_reason") == EPIC_RESTART
        and _at_or_after(record.time, requested_at)
        for record in records
    )


def _at_or_after(value: object, moment: datetime) -> bool:
    """A record's time against a notice; a time that does not read counts as not after it."""
    written = moment_of(value)
    if written is None:
        return False
    return _aware(written) >= _aware(moment)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
