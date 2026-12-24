"""D23: one session's active-compaction step, `meter/<session_id>.state.json`.

The runner writes it and the `PostToolUse` hook reads it (05-claude-code-integration/compaction.md).
Shape: `05-claude-code-integration/compaction-state.schema.json`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.enums.compaction_phase import CompactionPhase


@dataclass(frozen=True)
class CompactionState:
    """Where one session's compaction stands, with the facts every step reads.

    `written_at` is the moment the current step began: the phase entry for a wait, and in phase `normal`
    the last tick that saw the session not idle. The file is rewritten only when another field changes, so
    this one value is the clock a wait and the idle trigger read.
    """

    session_id: str
    phase: CompactionPhase
    checkpoint_due: bool
    written_at: datetime
    context_pct: float = 0.0
    last_checkpoint_id: str | None = None
    quiet_baseline_cost_usd: float | None = None

    def to_document(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "session_id": self.session_id,
            "context_pct": round(self.context_pct, 1),
            "phase": str(self.phase),
            "checkpoint_due": self.checkpoint_due,
            "written_at": _date(self.written_at),
        }
        if self.last_checkpoint_id is not None:
            document["last_checkpoint_id"] = self.last_checkpoint_id
        if self.quiet_baseline_cost_usd is not None:
            document["quiet_baseline_cost_usd"] = self.quiet_baseline_cost_usd
        return document

    @classmethod
    def from_document(cls, document: Any) -> CompactionState | None:
        """The state, or None when the file is not one: a half-written file, a foreign document."""
        if not isinstance(document, Mapping):
            return None
        session_id = document.get("session_id")
        written_at = moment_of(document.get("written_at"))
        context_pct = _number(document.get("context_pct"))
        due = document.get("checkpoint_due")
        phase = _phase(document.get("phase"))
        if not isinstance(session_id, str) or not session_id or written_at is None:
            return None
        if context_pct is None or not isinstance(due, bool) or phase is None:
            return None
        checkpoint_id = document.get("last_checkpoint_id")
        return cls(
            session_id=session_id,
            phase=phase,
            checkpoint_due=due,
            written_at=written_at,
            context_pct=context_pct,
            last_checkpoint_id=checkpoint_id if isinstance(checkpoint_id, str) else None,
            quiet_baseline_cost_usd=_number(document.get("quiet_baseline_cost_usd")),
        )


def _phase(value: Any) -> CompactionPhase | None:
    try:
        return CompactionPhase(value)
    except ValueError:
        return None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def moment_of(value: Any) -> datetime | None:
    """An ISO-8601 date with its zone; None for anything else."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
