"""The runner's park of a claim whose dispatch a live session refused (AD-6, D3, D31).

Two callers see the refusal: the claim's own dispatch and the reconcile retry after a restart. Both
write the same two records under the same keys, so a replay of either writes nothing twice.
"""

from datetime import datetime
from typing import Any

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.rules.inbox import notice, summary

RUNNER = "runner"
STATE_CHANGED = "run.state-changed"
DELIVERY_MANAGER = "delivery-manager"


def park_reason(refused: str) -> str:
    """The reason both records carry: the dispatch refusal, verbatim."""
    return f"the dispatch was refused: {refused}"


def park_move_key(story_id: str, claim_id: str) -> str:
    return f"runner:park:{story_id}:{claim_id}"


def park_item_key(story_id: str, claim_id: str) -> str:
    return f"runner:park-item:{story_id}:{claim_id}"


def park_move(run: Run, after: Run, story_id: str, claim_id: str, reason: str, now: datetime) -> Record:
    """The runner's `claimed` → `parked` record, keyed by the claim that opened the run."""
    fields: dict[str, Any] = {
        "story_id": story_id,
        "from": str(run.state),
        "to": str(after.state),
        "lab_loop": after.lab_loop,
        "review_cycle": after.review_cycle,
        "reason": reason,
    }
    if after.lab_id is not None:
        fields["lab_id"] = after.lab_id
    return Record.create(RUNNER, STATE_CHANGED, park_move_key(story_id, claim_id), fields, now)


def park_notice(story_id: str, claim_id: str, reason: str, now: datetime) -> Record:
    """The Delivery Manager's notice naming the holder, keyed by the same claim."""
    return notice(DELIVERY_MANAGER, park_item_key(story_id, claim_id), claim_id, summary(reason), now)
