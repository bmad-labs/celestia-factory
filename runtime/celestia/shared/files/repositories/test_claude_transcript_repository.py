import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from celestia.shared.domain.rules.transcript_slice import Window
from celestia.shared.files.repositories.claude_transcript_repository import (
    ClaudeTranscriptRepository,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


def _line(kind: str, minutes: int, **fields) -> str:
    entry = {"type": kind, "timestamp": (NOW + timedelta(minutes=minutes)).isoformat(), **fields}
    return json.dumps(entry)


def _transcript(root: Path) -> Path:
    path = root / "projects" / "-tmp-work-dev" / f"{SESSION}.jsonl"
    path.parent.mkdir(parents=True)
    return path


def _subagent(root: Path, transcript: Path, name: str, tool_use_id: str, lines: list[str]) -> None:
    folder = transcript.parent / transcript.stem / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / f"{name}.meta.json").write_text(
        json.dumps({"agentType": "general-purpose", "toolUseId": tool_use_id}), encoding="utf-8"
    )


def test_should_keep_the_entries_of_a_window_when_the_session_is_sliced(tmp_path):
    # Arrange
    path = _transcript(tmp_path)
    path.write_text(
        "\n".join(
            [
                _line("user", 1, message={"content": "build it"}),
                _line("attachment", 2),
                _line("assistant", 90),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    target = ClaudeTranscriptRepository(tmp_path)

    # Act
    kept = target.slice(SESSION, (Window(NOW, NOW + timedelta(minutes=60)),))

    # Assert
    assert [entry["type"] for entry in kept] == ["user"]


def test_should_add_a_subagent_file_when_a_kept_call_started_it(tmp_path):
    # Arrange
    path = _transcript(tmp_path)
    path.write_text(
        _line("assistant", 1, message={"content": [{"type": "tool_use", "id": "toolu_keep"}]}) + "\n",
        encoding="utf-8",
    )
    _subagent(tmp_path, path, "agent-a1", "toolu_keep", [_line("user", 2), _line("assistant", 3)])
    target = ClaudeTranscriptRepository(tmp_path)

    # Act
    kept = target.slice(SESSION, (Window(NOW, None),))

    # Assert
    assert [entry["type"] for entry in kept] == ["assistant", "subagent", "user", "assistant"]
    assert kept[1]["tool_use_id"] == "toolu_keep"


def test_should_drop_a_subagent_file_when_its_call_left_the_window(tmp_path):
    # Arrange
    path = _transcript(tmp_path)
    path.write_text(
        _line("assistant", 90, message={"content": [{"type": "tool_use", "id": "toolu_late"}]}) + "\n",
        encoding="utf-8",
    )
    _subagent(tmp_path, path, "agent-a2", "toolu_late", [_line("user", 91)])
    target = ClaudeTranscriptRepository(tmp_path)

    # Act
    kept = target.slice(SESSION, (Window(NOW, NOW + timedelta(minutes=60)),))

    # Assert
    assert kept == ()


def test_should_skip_a_line_still_being_written_when_a_live_transcript_is_sliced(tmp_path):
    # Arrange
    path = _transcript(tmp_path)
    path.write_text(_line("user", 1) + '\n{"type": "assis\n', encoding="utf-8")
    target = ClaudeTranscriptRepository(tmp_path)

    # Act
    kept = target.slice(SESSION, (Window(NOW, None),))

    # Assert
    assert [entry["type"] for entry in kept] == ["user"]


def test_should_answer_none_when_no_kept_transcript_carries_the_session(tmp_path):
    # Arrange
    target = ClaudeTranscriptRepository(tmp_path)

    # Act
    found = target.find(SESSION)

    # Assert
    assert found is None


@pytest.mark.parametrize(("own", "helper", "newest"), [(5, 1, 1), (1, 5, 1), (5, None, 5)])
def test_should_answer_the_newest_line_of_the_session_or_a_helper_when_asked_for_its_last_write(
    tmp_path, own, helper, newest
):
    # Arrange
    path = _transcript(tmp_path)
    path.touch()
    os.utime(path, ((NOW - timedelta(minutes=own)).timestamp(),) * 2)
    if helper is not None:
        _subagent(tmp_path, path, "agent-1", "tool-1", [_line("user", 1)])
        log = path.parent / SESSION / "subagents" / "agent-1.jsonl"
        os.utime(log, ((NOW - timedelta(minutes=helper)).timestamp(),) * 2)
    target = ClaudeTranscriptRepository(tmp_path)

    # Act
    written = target.last_written(SESSION)

    # Assert
    assert written == NOW - timedelta(minutes=newest)


def test_should_answer_no_last_write_when_no_transcript_carries_the_session(tmp_path):
    # Arrange
    target = ClaudeTranscriptRepository(tmp_path)

    # Act
    written = target.last_written(SESSION)

    # Assert
    assert written is None
