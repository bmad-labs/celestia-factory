from dataclasses import dataclass
from typing import Literal, get_args

from celestia.shared.domain.enums.session_status import SessionStatus

# Every reason a session ends (AD-1, 02-factory-records `session.ended`).
type EndReason = Literal[
    "epic-restart",
    "story-end",
    "runtime-update",
    "signal-restart",
    "window-closed",
    "crash",
    "lab-destroyed",
    "stop",
]
# `get_args` of a `type` statement alias answers nothing; its value holds the literals.
END_REASONS = frozenset(get_args(EndReason.__value__))
type VerdictKind = Literal["live", "window-closed", "crash", "keep"]


@dataclass(frozen=True)
class SessionVerdict:
    """What one tick decided for one registry entry (AD-1, AD-12).

    `live` takes the Agent's `status`. `window-closed` and `crash` end the session and resume it. `keep`
    changes nothing; with an `end_reason` it is the session whose retry budget is spent, so it is recorded
    but not resumed.
    """

    kind: VerdictKind
    status: SessionStatus | None = None
    end_reason: EndReason | None = None
