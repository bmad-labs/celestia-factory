import json
from collections.abc import Iterable

# Claude Code 2.1.308 names the subagent tool `Agent`; `Task` is the name older transcripts carry.
SUBAGENT_TOOLS = frozenset({"Agent", "Task"})


def running_subagents(lines: Iterable[str]) -> int:
    """The subagent calls the session started and whose result is not in these lines yet.

    The status line reads the transcript's tail: a start without its matching result is a subagent the
    session runs now. A line that is not JSON is a line still being written, so it is skipped.
    """
    started: set[str] = set()
    ended: set[str] = set()
    for line in lines:
        entry = _entry(line)
        if entry is None:
            continue
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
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
                    ended.add(result_id)
    return len(started - ended)


def _entry(line: str) -> dict | None:
    if not line.strip():
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    return entry if isinstance(entry, dict) else None
