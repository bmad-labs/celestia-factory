"""AD-12, `04-egress-api/tmux.md`: the four gates before the runner types into a session's pane.

A key press, a scrolling pane, a draft in the prompt or the Agent's `hold` flag each keep the keys rung
shut, so the User's own text is never overwritten.
"""

from datetime import datetime

from celestia.shared.domain.constants.timings import SEND_KEYS_QUIET_TIME
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.rules.prompt_draft import prompt_has_draft


def may_type_keys(
    control: ControlState,
    agent_id: str,
    now: datetime,
    last_activity: datetime | None,
    pane_in_mode: bool,
    prompt_text: str,
) -> bool:
    """True when all four gates allow one `send-keys` line."""
    if control.is_held(agent_id):
        return False
    if last_activity is not None and now - last_activity < SEND_KEYS_QUIET_TIME:
        return False
    if pane_in_mode:
        return False
    return not prompt_has_draft(prompt_text)
