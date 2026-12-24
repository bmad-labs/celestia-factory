"""AD-12: the one line a wake carries. It names no work, or it names the one compaction step.

The new-work doorbell carries no work; the Agent fetches it with `celestia inbox`. The checkpoint doorbell
and the restore message of an active compaction ride the same path (D23, 05-claude-code-integration).
"""

import re

# Wake ids are short lower-case tags (`w-<n>` counted per Agent), as hook-io.schema.json expects.
WAKE_ID = r"[a-z0-9-]+"
DOORBELL = re.compile(rf"\[factory-wake id={WAKE_ID}\] .+ Do not reply to this message\.")
# `compaction.md` "What the Agent sees": the two lines after the new-work doorbell, exactly.
CHECKPOINT_MESSAGE = (
    "Your context is near its compaction point. Save a state checkpoint with "
    "`celestia handover write --scope checkpoint`, then stop. Do not reply to this message."
)
RESTORE_PREFIX = "This session was just compacted. Restore your state: "


def line(wake_id: str) -> str:
    """The new-work doorbell, exactly: the runner and the hook test share this text."""
    return (
        f"[factory-wake id={wake_id}] New work is waiting. Run `celestia inbox`. "
        "Do not reply to this message."
    )


def carried_line(wake_id: str, message: str) -> str:
    """A wake whose body the caller chose (`message` carries no id and no trailing sentence)."""
    return f"[factory-wake id={wake_id}] {message}"


def checkpoint_message() -> str:
    """The checkpoint doorbell's body: the Agent saves a state checkpoint and stops."""
    return CHECKPOINT_MESSAGE


def restore_message(checkpoint_id: str, agent_id: str) -> str:
    """The restore message's body when this session saved a checkpoint before its compaction."""
    return (
        f"{RESTORE_PREFIX}read checkpoint {checkpoint_id} with "
        f"`celestia records show --record handover --id {checkpoint_id}` and your recent Diary with "
        f"`celestia records tail --record diary --agent-id {agent_id} --n 20`, then continue your task. "
        "Do not reply to this message."
    )


def restore_message_without_checkpoint(agent_id: str) -> str:
    """The restore message of a compaction that had no checkpoint: the Diary and the Handover Note."""
    return (
        f"{RESTORE_PREFIX}read your recent Diary with "
        f"`celestia records tail --record diary --agent-id {agent_id} --n 20` and your Handover Note with "
        f"`celestia records tail --record handover --agent-id {agent_id} --n 1`, then continue your task. "
        "Do not reply to this message."
    )


def is_line(text: str) -> bool:
    """True when `text` is a doorbell line, so a bell file cannot carry anything else into a session."""
    return DOORBELL.fullmatch(text) is not None
