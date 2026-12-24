"""FR-35: the Epic restart a merge asked for and a refusal held back, `registry/epic-restart.json`.

The Retro merge asks once, and the runner cannot count on a replay: a stop record, a Role that is not
idle, a Story that still runs or a plan that does not read all make the restart wait. The ask is written
before the refusal and dropped when the steps land, so a `loop` entry retries it until it does.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.entities.compaction_state import moment_of


@dataclass(frozen=True)
class EpicRestartAsk:
    """One waiting Epic restart: the unit, the Story that marks this ending of it, and the attempt count.

    `story_id` is the plan's last Story of the unit, and it is None while the plan has not read: the
    retry then keeps whatever marker the first ask found.
    """

    work_unit: str
    story_id: str | None
    requested_at: datetime
    attempts: int = 1

    def to_document(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "work_unit": self.work_unit,
            "requested_at": _date(self.requested_at),
            "attempts": self.attempts,
        }
        if self.story_id is not None:
            document["story_id"] = self.story_id
        return document

    @classmethod
    def from_document(cls, document: Any) -> EpicRestartAsk | None:
        """The ask, or None when the document is not one: a half-written file, a foreign document."""
        if not isinstance(document, Mapping):
            return None
        work_unit = document.get("work_unit")
        requested_at = moment_of(document.get("requested_at"))
        story_id = document.get("story_id")
        if not isinstance(work_unit, str) or not work_unit or requested_at is None:
            return None
        if story_id is not None and not isinstance(story_id, str):
            return None
        attempts = document.get("attempts")
        return cls(
            work_unit=work_unit,
            story_id=story_id,
            requested_at=requested_at,
            attempts=attempts if isinstance(attempts, int) and not isinstance(attempts, bool) else 1,
        )


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
