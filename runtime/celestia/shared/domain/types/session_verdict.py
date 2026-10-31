from dataclasses import dataclass
from typing import Literal

from celestia.shared.domain.enums.session_status import SessionStatus

type EndReason = Literal["window-closed", "crash"]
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
