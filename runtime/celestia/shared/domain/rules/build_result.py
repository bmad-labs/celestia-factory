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
from celestia.shared.domain.types.product_layout import ProductLayout

STATE_CHANGED = "run.state-changed"
BUILD_RESULT = "run.build-result"
CLAIMED = "claimed"
IN_REVIEW = "in-review"
BLOCKED = "blocked"
DONE = "done"
# A turn that ends here is a background subagent still building: it has no build result to report (AC4).
PRE_BUILD_STATUSES = ("draft", "ready-for-dev", "in-progress")
# AD-6 `:237`: the evidence a Lab run leaves behind, which never enters a Story PR.
EVIDENCE = ("bmad-build-auto-result-*.md", "*.patch")
# The schema requires a full commit SHA, and a run can end with none: `git`'s null object id says
# "no commit", so the record keeps its shape and its `reason` names the missing fact.
UNKNOWN_COMMIT = "0" * 40


@dataclass(frozen=True)
class PrProof:
    """The Story PR proof: `present` when an open PR holds the head, and the number `find_pr` named."""

    present: bool
    number: int | None = None


@dataclass(frozen=True)
class BuildOutcome:
    """What one read of a Lab run says: `in-review`, or `blocked` with a reason an Agent can act on."""

    status: str
    reason: str | None = None
    pr: int | None = None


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


def has_result(records: Iterable[Record], head: str | None) -> bool:
    """True when the run's last claim is followed by a `run.build-result` that names `head`.

    A claim after a result starts a new attempt, so the send-back of a `blocked` build reads the new
    build and never the record of the one it replaced. A result that names another commit is stale: the
    branch moved after that read, so the commit it moved to has not been inspected and the read runs
    again. `head` is None when the reader has no commit to name, and then any result of the attempt
    counts: a tree the pass cannot read is no evidence that the recorded result is stale.
    """
    claimed, read = False, False
    for record in records:
        if record.kind == STATE_CHANGED and record.fields.get("to") == CLAIMED:
            claimed, read = True, False
        elif record.kind == BUILD_RESULT and claimed:
            read = read or head is None or _head_of(record) == head
    return read


def _head_of(record: Record) -> str | None:
    """The commit a result names; None for the null id a run with no commit records."""
    head = record.fields.get("head")
    return head if isinstance(head, str) and head != UNKNOWN_COMMIT else None


def result_for_head(records: Iterable[Record], head: str) -> Record | None:
    """The current attempt's last `run.build-result` that names `head`, or None.

    A claim after a result starts a new attempt, so a send-back never reads the record of the attempt it
    replaced. The late ring needs the record itself, because its id keys the inbox items it writes.
    """
    claimed, found = False, None
    for record in records:
        if record.kind == STATE_CHANGED and record.fields.get("to") == CLAIMED:
            claimed, found = True, None
        elif record.kind == BUILD_RESULT and claimed and _head_of(record) == head:
            found = record
    return found


def repeats_earlier_attempt(records: Iterable[Record], head: str | None, outcome: BuildOutcome) -> bool:
    """True when an attempt before the current claim already reported this outcome at this `head`.

    A re-dispatched Story starts at the commit, the spec status and the open PR of the attempt before it,
    so until the Dev commits, those files describe the old build. A `blocked` record that names a missing
    PR does not match an `in-review` outcome, so a Dev that only opens the PR still gets a result.
    """
    earlier: list[Record] = []
    current: list[Record] = []
    for record in records:
        if record.kind == STATE_CHANGED and record.fields.get("to") == CLAIMED:
            earlier, current = earlier + current, []
        elif record.kind == BUILD_RESULT:
            current.append(record)
    return head is not None and any(
        _head_of(record) == head
        and record.fields.get("status") == outcome.status
        and record.fields.get("reason") == outcome.reason
        for record in earlier
    )


def pr_wait_outcome(
    outcome: BuildOutcome | None,
    pr_at_head: bool,
    waited_seconds: float | None,
    wait_min: int,
    head: str,
) -> BuildOutcome | None:
    """What an `in-review` read answers while the PR is missing.

    `in-review` once the remote branch holds `head` and an open Story PR has that head. While the wait
    runs, None: no record, no stop and no ring, so the Dev session keeps running. When `wait_min` of
    awake time has passed since the first sighting, `blocked` with the reason `no PR at <head>`.

    `waited_seconds` is awake time (`ClockApi.awake_since`), so a Mac sleep never expires the wait. It is
    the runner's own memory, so a restart restarts the wait; the caller records the first sighting. Any
    other outcome passes through unchanged, including a `blocked` build.
    """
    if outcome is None or outcome.status != IN_REVIEW or pr_at_head:
        return outcome
    if waited_seconds is not None and waited_seconds >= wait_min * 60:
        return BuildOutcome(BLOCKED, f"no PR at {head[:12]}")
    return None


def build_outcome(
    spec_status: str | None,
    head: str | None,
    baseline: str | None,
    changed: tuple[str, ...],
    spec_paths: tuple[str, ...],
    story_id: str,
    dev_live: bool,
    layout: ProductLayout,
) -> BuildOutcome | None:
    """The result these facts give, or None when the turn did nothing a build result describes.

    `spec_status` is None when that commit holds no spec, or one with no `status:` line; `changed` is the
    branch's changed paths against `baseline`, and `spec_paths` the specs the commit holds for this Story,
    relative to its root. `dirty` is not a fact here: AD-6 makes the missed flip the reason, and a tree
    with uncommitted work reaches the DM as `in-review, dirty`.

    A `Stop` lands at every turn end, so a turn that leaves the spec at `draft`, `ready-for-dev` or
    `in-progress` writes no result: a background subagent is still building, the Dev session stays alive,
    no Lab loop is spent, and the run waits for the reconcile or health path (Story 4.8). A spec at `done`
    while its Dev session is live is the override's first commit, before its flip to `in-review`: it
    writes nothing too (R23). A commit with no spec while the Dev session is live is a new feature Story
    still in its planning: the loop reads it within a minute of `building`, so it writes nothing until the
    session ends. A spec that says `blocked`, or one this read cannot parse, still writes its reason. Two spec
    files write `blocked` at the end of the build, and before it when no session is left to go on.
    """
    if head is None:
        return BuildOutcome(BLOCKED, "the worktree has no HEAD: no commit to read")
    if not spec_paths:
        if dev_live:
            return None
        return BuildOutcome(
            BLOCKED, f"Story {story_id} has no spec at HEAD {head[:12]}: the build wrote none"
        )
    if baseline is None:
        return BuildOutcome(BLOCKED, "the claim recorded no revision: no commit to compare")
    second = (
        BuildOutcome(
            BLOCKED, f"Story {story_id} has more than one spec file, {', '.join(spec_paths)}; keep one"
        )
        if len(spec_paths) > 1
        else None
    )
    if spec_status in PRE_BUILD_STATUSES:
        # With the session gone the build needs a new one, and the dispatch refuses two spec files.
        return None if dev_live else second
    if spec_status == DONE and dev_live:
        return None
    if spec_status != IN_REVIEW:
        return BuildOutcome(BLOCKED, f"status stayed {spec_status or 'unreadable'}: no flip to in-review")
    if second is not None:
        return second
    ticket = next((path for path in changed if _ticket_tree(path, layout)), None)
    if ticket is not None:
        return BuildOutcome(
            BLOCKED,
            f"the branch changes the Ticket Tree file {ticket}; a Story PR carries only its own spec",
        )
    evidence = next((path for path in changed if _evidence(path)), None)
    if evidence is not None:
        return BuildOutcome(
            BLOCKED,
            f"the branch commits the run evidence {evidence}; evidence never enters a Story PR",
        )
    return BuildOutcome(IN_REVIEW)


def _ticket_tree(path: str, layout: ProductLayout) -> bool:
    """True for one of AD-6's four Ticket Tree files, whichever folder the branch changes it in.

    AD-6 `:228`: a Story PR carries only that Story's own spec, and never one of these four.
    """
    files = layout.files
    name = Path(path).name
    return any(
        fnmatch.fnmatch(name, pattern)
        for pattern in (files.sprint_status, files.epics, files.epic_context, files.factory_plan)
    )


def _evidence(path: str) -> bool:
    """True for a Lab run's own result file or a saved patch, whichever folder the branch holds it in."""
    name = Path(path).name
    return any(fnmatch.fnmatch(name, pattern) for pattern in EVIDENCE)
