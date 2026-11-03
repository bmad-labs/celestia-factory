"""AD-6's build result: `in-review` only when the files say the build flipped the Story.

The runner reads the result from files — the spec's `status:` line, `git status` and `HEAD` against the
claim's `sha` — and never from the model's text, `FACTORY_RESULT` included (AD-6 `:236`). This module is
the pure decision over those facts; `ReadBuildResultUseCase` does the reads and the writes.
"""

import fnmatch
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from celestia.shared.domain.entities.record import Record

STATE_CHANGED = "run.state-changed"
BUILD_RESULT = "run.build-result"
CLAIMED = "claimed"
IN_REVIEW = "in-review"
BLOCKED = "blocked"
# AD-6 `:228`: a Story PR carries only that Story's own spec, and never one of these four paths.
TICKET_TREE = ("sprint-status.yaml", "epics.md", "epic-*-context.md", "factory-plan.yaml")


@dataclass(frozen=True)
class BuildOutcome:
    """What one read of a Lab run says: `in-review`, or `blocked` with a reason an Agent can act on."""

    status: str
    reason: str | None = None


def baseline_revision(records: Iterable[Record]) -> str | None:
    """The `sha` of the run's last claim: the revision HEAD is compared with (Gap G22).

    `Run.from_records` answers the last SHA any move recorded, so a later move that names its own would
    stand in for the claim's; this reads the claim's own record.
    """
    sha = None
    for record in records:
        if record.kind == STATE_CHANGED and record.fields.get("to") == CLAIMED:
            named = record.fields.get("sha")
            sha = named if isinstance(named, str) and named else sha
    return sha


def has_result(records: Iterable[Record]) -> bool:
    """True when the run's last claim is followed by a `run.build-result`: this attempt is already read.

    A claim after a result starts a new attempt, so the send-back of a `blocked` build reads the new
    build and never the record of the one it replaced.
    """
    claimed, result = False, False
    for record in records:
        if record.kind == STATE_CHANGED and record.fields.get("to") == CLAIMED:
            claimed, result = True, False
        elif record.kind == BUILD_RESULT and claimed:
            result = True
    return result


def build_outcome(
    spec_status: str | None,
    head: str | None,
    baseline: str | None,
    changed: tuple[str, ...],
    spec_paths: tuple[str, ...],
    story_id: str,
) -> BuildOutcome:
    """The result five facts give: one spec of this Story, flipped, committed, with no Ticket Tree path.

    `spec_status` is None when the branch holds no readable spec; `changed` is the branch's changed
    paths against `baseline`, and `spec_paths` the specs the worktree holds for this Story, relative to
    its root. `dirty` is not a fact here: AD-6 makes the missed flip the reason, and a tree with
    uncommitted work reaches the DM as `in-review, dirty`.
    """
    if head is None or head == baseline:
        return BuildOutcome(BLOCKED, "no commit since the claim: HEAD never moved")
    if spec_status != IN_REVIEW:
        return BuildOutcome(BLOCKED, f"status stayed {spec_status or 'unreadable'}: no flip to in-review")
    if len(spec_paths) > 1:
        found = ", ".join(spec_paths)
        return BuildOutcome(BLOCKED, f"Story {story_id} has more than one spec file, {found}; keep one")
    ticket = next((path for path in changed if _ticket_tree(path)), None)
    if ticket is not None:
        return BuildOutcome(
            BLOCKED,
            f"the branch changes the Ticket Tree file {ticket}; a Story PR carries only its own spec",
        )
    return BuildOutcome(IN_REVIEW)


def _ticket_tree(path: str) -> bool:
    """True for one of AD-6's four Ticket Tree files, whichever folder the branch changes it in."""
    name = Path(path).name
    return any(fnmatch.fnmatch(name, pattern) for pattern in TICKET_TREE)
