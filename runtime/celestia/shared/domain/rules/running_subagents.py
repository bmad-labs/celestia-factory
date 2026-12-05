import json
from collections.abc import Iterable

# Claude Code 2.1.308 names the subagent tool `Agent`; `Task` is the name older transcripts carry.
SUBAGENT_TOOLS = frozenset({"Agent", "Task"})


def running_subagents(lines: Iterable[str]) -> int:
    """The subagent calls the session started and whose result is not in these lines yet.

    The status line reads the transcript's tail: a start without its matching result is a subagent the
    session runs now. A start from an earlier turn is not running: a new prompt, or a turn that ended
    without a tool call, clears every start still open (a session killed mid-subagent resumes at zero).
    A line that is not JSON is a line still being written, so it is skipped.
    """
    started: set[str] = set()
    for line in lines:
        entry = _entry(line)
        if entry is None:
            continue
        message = entry.get("message")
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if entry.get("type") == "user" and _is_prompt(content):
            started.clear()
        if entry.get("type") == "assistant":
            stop_reason = message.get("stop_reason")
            if isinstance(stop_reason, str) and stop_reason != "tool_use":
                started.clear()
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            identifier = block.get("id")
            if (
                block.get("type") == "tool_use"
                and block.get("name") in SUBAGENT_TOOLS
                and isinstance(identifier, str)
            ):
                started.add(identifier)
            if block.get("type") == "tool_result":
                result_id = block.get("tool_use_id")
                if isinstance(result_id, str):
                    started.discard(result_id)
    return len(started)


def _is_prompt(content: object) -> bool:
    """True for a user entry that starts a turn: a text prompt, not a tool result."""
    if isinstance(content, str):
        return bool(content.strip())
    if not isinstance(content, list):
        return False
    blocks = [block for block in content if isinstance(block, dict)]
    return any(block.get("type") == "text" for block in blocks) and not any(
        block.get("type") == "tool_result" for block in blocks
    )


def _entry(line: str) -> dict | None:
    if not line.strip():
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    return entry if isinstance(entry, dict) else None
