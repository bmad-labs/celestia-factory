"""D23: the two active-compaction triggers and the two texts of one compaction.

`active_compact_at` and `late_checkpoint_at` are shares of the Profile's `autocompact_window`; the idle
trigger also needs `active_compact_idle_min` minutes, `active_compact_idle_min_tokens` tokens and activity
since the last compaction (D27). Texts: `05-claude-code-integration/compaction.md`.
"""

import re
from collections.abc import Iterable
from datetime import UTC, datetime

from celestia.shared.domain.entities.compaction_state import moment_of
from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.prompt_draft import prompt_line_text

# A share below this is no share of a window: no reading answers a trigger.
NO_WINDOW = 0
# The record a checkpoint is, and the scope it carries (02-factory-records/handover.written.md).
KIND = "handover.written"
CHECKPOINT = "checkpoint"
COMPACT_COMMAND = "/compact"
# The start of the checkpoint id behind `--id`, once the spaces of a focus note are gone.
FOCUS_NOTE_ID = re.compile(r"--id[0-9a-f-]{8}")
ID_CHARACTERS = frozenset("0123456789abcdef-")
ID_LENGTH = 36
# Stands for one character of an id in the pattern of a note.
ANY_ID = "|"


def context_pct(context_tokens: int, autocompact_window: int) -> float | None:
    """The context as a share of the window in percent; None when the Profile has no window."""
    if autocompact_window <= NO_WINDOW:
        return None
    return 100 * context_tokens / autocompact_window


def context_due(context_tokens: int | None, profile: Profile) -> bool:
    """True when the context reached `active_compact_at` × the window; this trigger needs no baseline."""
    if context_tokens is None:
        return False
    return context_tokens >= profile.active_compact_at * profile.autocompact_window


def idle_due(
    idle_seconds: float | None,
    context_tokens: int | None,
    cost_usd: float | None,
    baseline_usd: float | None,
    profile: Profile,
) -> bool:
    """True when a quiet-enough session waited long enough to compact (D27).

    The baseline is the meter cost at the first idle tick after a restore; a session with no baseline never
    compacted, so its idle time counts. A cost equal to the baseline means no new turn yet.
    """
    if idle_seconds is None or context_tokens is None or cost_usd is None:
        return False
    if idle_seconds < profile.active_compact_idle_min * 60:
        return False
    if context_tokens < profile.active_compact_idle_min_tokens:
        return False
    return baseline_usd is None or cost_usd > baseline_usd


def checkpoint_due(context_pct_share: float | None, profile: Profile) -> bool:
    """True when a busy session is past `late_checkpoint_at` and must be told to save a checkpoint."""
    if context_pct_share is None:
        return False
    return context_pct_share >= profile.late_checkpoint_at * 100


def focus_note(checkpoint_id: str) -> str:
    """The `/compact` line, exactly: the state the compaction must keep."""
    return (
        "/compact Keep the current task, open threads and decisions in progress. "
        f"The full state is in checkpoint {checkpoint_id} "
        f"(celestia records show --record handover --id {checkpoint_id})."
    )


def shows_focus_note(captured: str) -> bool:
    """True when the prompt holds a typed and unsent focus note, or its bare command, and nothing else.

    A low, narrow pane shows only some lines of a long draft, so `/compact` and the end can both be out of
    view: all the visible text must be one part of a note, word for word, and it must hold the command or the
    id behind `--id`, because the User can type the other words too. The note may name an older checkpoint than
    the state does. A clear that stopped halfway leaves the start of the note, so that counts too. Spaces are
    left out, because the pane wraps the line at any width. The conversation above the prompt never counts.
    """
    draft = "".join((prompt_line_text(captured) or "").split())
    if not draft.startswith(COMPACT_COMMAND) and FOCUS_NOTE_ID.search(draft) is None:
        return False
    note = "".join(focus_note(ANY_ID * ID_LENGTH).split())
    return any(_same_words(note[start:], draft) for start in range(len(note) - len(draft) + 1))


def _same_words(note: str, draft: str) -> bool:
    """True when `note` starts with `draft`; the ids may differ."""
    return all(
        character in ID_CHARACTERS if expected == ANY_ID else character == expected
        for expected, character in zip(note, draft, strict=False)
    )


def checkpoint_note(context_pct_share: float) -> str:
    """The `PostToolUse` note, exactly; it is a statement, not a command (hooks.md)."""
    return (
        f"Context is at {int(context_pct_share)} % of its compaction point and no state checkpoint exists "
        "yet. The checkpoint command is celestia handover write --scope checkpoint."
    )


def latest_checkpoint(
    records: Iterable[Record], started_at: datetime, excluding: str | None = None
) -> Record | None:
    """The newest `handover.written` with `scope: checkpoint` of this session, or None.

    A note older than the session's start belongs to another session. A note whose id is `excluding` is
    the one the last compaction already consumed, and nothing older counts: the newest note decides.
    """
    for record in reversed(list(records)):
        if record.kind != KIND or record.fields.get("scope") != CHECKPOINT:
            continue
        moment = moment_of(record.time)
        if moment is not None and _aware(moment) < _aware(started_at):
            continue
        return None if record.id == excluding else record
    return None


def _aware(moment: datetime) -> datetime:
    """A time from a record or a registry entry; a value without a zone counts as UTC."""
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
