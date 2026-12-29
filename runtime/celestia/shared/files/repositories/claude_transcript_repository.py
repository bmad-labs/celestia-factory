import json
from collections.abc import Sequence
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.domain.rules.transcript_slice import (
    SUBAGENT_ENTRY,
    Window,
    kept_entries,
    started_tool_ids,
)

PROJECTS = "projects"
SUBAGENTS = "subagents"
SUBAGENT_GLOB = "agent-*.jsonl"
META_SUFFIX = ".meta.json"
TOOL_USE_ID = "toolUseId"


class ClaudeTranscriptRepository:
    """The session transcripts in the Factory config folder (FR-23, AD-5).

    A session's transcript is `projects/<cwd slug>/<session_id>.jsonl`, and each helper it started is
    `projects/<cwd slug>/<session_id>/subagents/agent-<id>.jsonl` beside an `agent-<id>.meta.json` that
    names the `toolUseId` of the call that started it. A line that does not parse is a line still being
    written by a live session, so it is skipped: the rest of the file is still the work.
    """

    def __init__(self, claude_config: Path) -> None:
        self._claude_config = claude_config

    def find(self, session_id: str) -> Path | None:
        found = sorted((self._claude_config / PROJECTS).glob(f"*/{session_id}.jsonl"))
        return found[0] if found else None

    def last_written(self, session_id: str) -> datetime | None:
        transcript = self.find(session_id)
        if transcript is None:
            return None
        newest = transcript.stat().st_mtime
        for path in (transcript.parent / transcript.stem / SUBAGENTS).glob(SUBAGENT_GLOB):
            # A helper file that does not read must not hide the session's own progress.
            with suppress(OSError):
                newest = max(newest, path.stat().st_mtime)
        return datetime.fromtimestamp(newest, UTC)

    def slice(self, session_id: str, windows: Sequence[Window]) -> tuple[dict[str, Any], ...]:
        transcript = self.find(session_id)
        if transcript is None:
            return ()
        kept = kept_entries(_entries(transcript), windows)
        return (*kept, *self._subagents(transcript, started_tool_ids(kept)))

    def _subagents(self, transcript: Path, tool_ids: frozenset[str]) -> tuple[dict[str, Any], ...]:
        """Every subagent file a kept tool call started, with the marker line that names the call."""
        folder = transcript.parent / transcript.stem / SUBAGENTS
        if not folder.is_dir():
            return ()
        kept: list[dict[str, Any]] = []
        for path in sorted(folder.glob(SUBAGENT_GLOB)):
            tool_use_id = self._tool_use_id(path)
            if tool_use_id is None or tool_use_id not in tool_ids:
                continue
            kept.append({"type": SUBAGENT_ENTRY, "tool_use_id": tool_use_id, "file": path.name})
            kept.extend(_entries(path))
        return tuple(kept)

    def _tool_use_id(self, path: Path) -> str | None:
        meta = _document(path.with_suffix(META_SUFFIX))
        value = meta.get(TOOL_USE_ID) if meta is not None else None
        return value if isinstance(value, str) else None


def _entries(path: Path) -> list[dict[str, Any]]:
    """The JSON objects of a transcript file, in file order; blank and half-written lines are skipped."""
    entries: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def _document(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    return document if isinstance(document, dict) else None
