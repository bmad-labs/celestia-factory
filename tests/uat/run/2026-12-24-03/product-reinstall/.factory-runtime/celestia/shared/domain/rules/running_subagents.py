import json
from collections.abc import Iterable

# Claude Code 2.1.308 names the subagent tool `Agent`; `Task` is the name older transcripts carry.
SUBAGENT_TOOLS = frozenset({"Agent", "Task"})


def running_subagents(lines: Iterable[str]) -> int:
    """The subagent calls the session started and whose result is not in these lines yet.

    The status line reads the transcript's tail: a start without its matching result is a subagent the
    session runs now. A start from an earlier turn is not running: a turn that ends without a tool
    call clears every start still open, so a session killed mid-subagent reads zero once its resumed turn
    ends, while a prompt typed mid-turn leaves the running count.
    A line that is not JSON is a line still being written, so it is skipped.
    """
    started: set[str] = set()
    turn_ended = False
    for line in lines:
        entry = _entry(line)
        if entry is None:
            continue
        message = entry.get("message")
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        # A prompt between turns ends the previous one; a mid-turn prompt or a system reminder leaves
        # a running subagent counted.
        if entry.get("type") == "user" and turn_ended and _is_prompt(entry, content):
            started.clear()
        if entry.get("type") == "assistant":
            stop_reason = message.get("stop_reason")
            if isinstance(stop_reason, str):
                turn_ended = stop_reason != "tool_use"
                if turn_ended:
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


INJECTED_PREFIXES = ("<system-reminder>", "<local-command", "<command-name")


def _is_prompt(entry: dict, content: object) -> bool:
    """True for a user entry that the User typed: not a tool result, a system reminder or a command."""
    if entry.get("isMeta") is True:
        return False
    if isinstance(content, str):
        text = content.strip()
        return bool(text) and not text.startswith(INJECTED_PREFIXES)
    if not isinstance(content, list):
        return False
    blocks = [block for block in content if isinstance(block, dict)]
    if any(block.get("type") == "tool_result" for block in blocks):
        return False
    return any(
        block.get("type") == "text" and not str(block.get("text", "")).lstrip().startswith(INJECTED_PREFIXES)
        for block in blocks
    )


def _entry(line: str) -> dict | None:
    if not line.strip():
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    return entry if isinstance(entry, dict) else None
