from dataclasses import dataclass
from pathlib import Path

from celestia.shared.domain.entities.config import Profile


@dataclass(frozen=True)
class SessionLaunch:
    """What one `claude` start or resume needs; a resume passes the same flags as the start (AD-1)."""

    session_id: str
    resumed: bool
    display_name: str
    settings: Path
    permission_mode: str
    profile: Profile
    first_prompt: str
