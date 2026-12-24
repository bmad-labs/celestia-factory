import json
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.transcript_api import SubagentUsage
from celestia.shared.domain.rules.running_subagents import running_subagents

SUBAGENTS = "subagents"
SUBAGENT_GLOB = "agent-*.jsonl"
USER = "user"
# The status line runs every 30 s, so it reads only the tail that can hold a start of this turn.
TAIL_BYTES = 512 * 1024


class ClaudeTranscriptApi:
    """The subagent transcripts Claude Code keeps beside a session transcript (FR-23, AD-13).

    A session's transcript is `projects/<cwd-slug>/<session_id>.jsonl`, and each helper it started is
    `projects/<cwd-slug>/<session_id>/subagents/agent-<id>.jsonl`. A file that does not parse is not a
    transcript: it raises, and the caller splits equally rather than trust a half read.
    """

    def subagents(self, transcript: Path) -> tuple[SubagentUsage, ...]:
        folder = transcript.parent / transcript.stem / SUBAGENTS
        if not folder.is_dir():
            return ()
        return tuple(self._usage(path) for path in sorted(folder.glob(SUBAGENT_GLOB)))

    def running_subagents(self, transcript: Path) -> int:
        """Count the starts without a result; a long transcript is re-read whole only when the tail is 0.

        A start older than the tail would read as none, so the whole file answers that case. The tail is
        enough while a subagent runs, because its start then sits after every result of the same turn.
        """
        size = transcript.stat().st_size
        with transcript.open("rb") as source:
            if size > TAIL_BYTES:
                source.seek(size - TAIL_BYTES)
                source.readline()
            text = source.read().decode("utf-8", errors="replace")
        count = running_subagents(text.splitlines())
        if count or size <= TAIL_BYTES:
            return count
        return running_subagents(transcript.read_text(encoding="utf-8", errors="replace").splitlines())

    def _usage(self, path: Path) -> SubagentUsage:
        prompt = ""
        tokens = 0
        counted: set[str] = set()
        for line in path.read_text(encoding="utf-8").splitlines():
            entry = _entry(line, path)
            if entry is None:
                continue
            message = entry.get("message")
            if not isinstance(message, dict):
                continue
            if not prompt and entry.get("type") == USER:
                prompt = _text(message.get("content"))
            # One message is written once; a repeated id is the same billed turn, never a second one.
            message_id = message.get("id")
            if not isinstance(message_id, str) or message_id in counted:
                continue
            counted.add(message_id)
            tokens += _input_tokens(message.get("usage"))
        return SubagentUsage(prompt, tokens)


def _entry(line: str, path: Path) -> dict[str, Any] | None:
    if not line.strip():
        return None
    try:
        entry = json.loads(line)
    except ValueError as error:
        raise OSError(f"{path} is not a transcript: {error}") from error
    return entry if isinstance(entry, dict) else None


def _text(content: Any) -> str:
    """A prompt: the string a user entry carries, or the text blocks of a structured one."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(
        str(block.get("text", ""))
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    )


def _input_tokens(usage: Any) -> int:
    """Every token the turn read from its prompt, cached or not."""
    if not isinstance(usage, dict):
        return 0
    return sum(
        value
        for name in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
        if isinstance(value := usage.get(name), int) and not isinstance(value, bool) and value > 0
    )
