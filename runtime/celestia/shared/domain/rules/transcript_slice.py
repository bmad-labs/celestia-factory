"""AD-5, AD-11: the Story slice of one Claude Code transcript, and the run-state windows it is cut to.

A Story holds a Lab from the move into a running state until the move out of it, so its sessions are
read in windows `[t_state, t_next_state)` (R54). Inside a window the slice keeps only `user`,
`assistant` and `system` entries: `attachment` and `api-request-*` entries are about 90 % of a
transcript's bytes and say nothing about the work. A `compact_boundary` inside a window marks the slice
`compacted` and keeps the summary it wrote, because the turns before it exist only as raw entries.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.run_state import RUNNING_STATES, RunState

STATE_CHANGED = "run.state-changed"
KEPT_TYPES = frozenset({"user", "assistant", "system"})
BOUNDARY_TYPE = "system"
BOUNDARY_SUBTYPE = "compact_boundary"
SUMMARY_FLAG = "isCompactSummary"
TOOL_USE = "tool_use"
ASSISTANT = "assistant"
# A slice file marks each subagent file with one line of this type before that file's own entries.
SUBAGENT_ENTRY = "subagent"


@dataclass(frozen=True)
class Window:
    """One stretch of a Story's run: `start` included, `end` excluded; `None` is open at that side."""

    start: datetime | None
    end: datetime | None


WHOLE = Window(None, None)


def run_windows(records: Iterable[Record]) -> tuple[Window, ...]:
    """The stretches a Story held a Lab (AD-11): a move into a running state opens one, a move out closes it.

    A Story parked and claimed again has two windows, so a review reads the work of both and skips the
    days it waited. The last window stays open: a Story still running has no closing move yet.
    """
    moves = sorted(
        (
            (moment, state)
            for record in records
            if record.kind == STATE_CHANGED
            and (moment := moment_of(record.time)) is not None
            and (state := _state(record.fields.get("to"))) is not None
        ),
        key=lambda move: move[0],
    )
    windows: list[Window] = []
    opened: datetime | None = None
    for moment, state in moves:
        if state in RUNNING_STATES and opened is None:
            opened = moment
        elif state not in RUNNING_STATES and opened is not None:
            windows.append(Window(opened, moment))
            opened = None
    if opened is not None:
        windows.append(Window(opened, None))
    return tuple(windows)


def in_window(moment: datetime, windows: Sequence[Window]) -> bool:
    """True when `moment` falls inside a window: the start belongs to it, the end does not."""
    return any(
        (window.start is None or moment >= window.start) and (window.end is None or moment < window.end)
        for window in windows
    )


def kept_entries(
    entries: Iterable[Mapping[str, Any]], windows: Sequence[Window]
) -> tuple[dict[str, Any], ...]:
    """The entries a slice keeps: a kept kind inside a window, and any summary a compaction wrote."""
    every = [dict(entry) for entry in entries]
    kept = {index for index, entry in enumerate(every) if _kept(entry, windows)}
    if any(is_boundary(every[index]) for index in kept):
        # The summary carries the context of the turns a compaction folded away, so a kept boundary
        # keeps it even when its own timestamp sits just outside the window.
        kept |= {index for index, entry in enumerate(every) if is_summary(entry)}
    return tuple(every[index] for index in sorted(kept))


def crosses_compaction(entries: Iterable[Mapping[str, Any]]) -> bool:
    """True when the slice holds a `compact_boundary`, so it was cut across a compaction."""
    return any(is_boundary(entry) for entry in entries)


def started_tool_ids(entries: Iterable[Mapping[str, Any]]) -> frozenset[str]:
    """The tool calls the kept assistant turns made: the ids that link a subagent file to its parent."""
    found: set[str] = set()
    for entry in entries:
        if entry.get("type") != ASSISTANT:
            continue
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != TOOL_USE:
                continue
            call_id = block.get("id")
            if isinstance(call_id, str):
                found.add(call_id)
    return frozenset(found)


def entry_count(entries: Iterable[Mapping[str, Any]]) -> int:
    """How many transcript entries a slice holds: the marker lines of its subagent files do not count."""
    return sum(1 for entry in entries if entry.get("type") != SUBAGENT_ENTRY)


def is_boundary(entry: Mapping[str, Any]) -> bool:
    return entry.get("type") == BOUNDARY_TYPE and entry.get("subtype") == BOUNDARY_SUBTYPE


def is_summary(entry: Mapping[str, Any]) -> bool:
    return entry.get(SUMMARY_FLAG) is True


def moment_of(value: Any) -> datetime | None:
    """An ISO-8601 timestamp with its zone; None for anything else."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _kept(entry: Mapping[str, Any], windows: Sequence[Window]) -> bool:
    if entry.get("type") not in KEPT_TYPES:
        return False
    moment = moment_of(entry.get("timestamp"))
    return moment is not None and in_window(moment, windows)


def _state(value: Any) -> RunState | None:
    try:
        return RunState(value)
    except ValueError:
        return None
