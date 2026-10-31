"""AD-12: the one line a wake carries. It names no work; the Agent fetches it with `celestia inbox`."""

import re

# Wake ids are short lower-case tags (`w-<n>` counted per Agent), as hook-io.schema.json expects.
WAKE_ID = r"[a-z0-9-]+"
DOORBELL = re.compile(rf"\[factory-wake id={WAKE_ID}\] .+ Do not reply to this message\.")


def line(wake_id: str) -> str:
    """The new-work doorbell, exactly: the runner and the hook test share this text."""
    return (
        f"[factory-wake id={wake_id}] New work is waiting. Run `celestia inbox`. "
        "Do not reply to this message."
    )


def is_line(text: str) -> bool:
    """True when `text` is a doorbell line, so a bell file cannot carry anything else into a session."""
    return DOORBELL.fullmatch(text) is not None
