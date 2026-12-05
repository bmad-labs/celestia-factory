import json
from pathlib import Path

import pytest

from celestia.shared.api.impl.claude_transcript_api import TAIL_BYTES, ClaudeTranscriptApi
from celestia.shared.domain.apis.transcript_api import SubagentUsage

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


def _tree(tmp_path) -> Path:
    """A session transcript with two subagents beside it, as Claude Code writes them."""
    folder = tmp_path / "projects" / "-Users-uat-work-review-lead"
    folder.mkdir(parents=True)
    transcript = folder / f"{SESSION}.jsonl"
    transcript.write_text('{"type":"user","message":{"role":"user","content":"review 7-1"}}\n')
    subagents = folder / SESSION / "subagents"
    subagents.mkdir(parents=True)
    return transcript


def _subagent(folder: Path, name: str, entries: list[dict]) -> None:
    (folder / SESSION / "subagents" / f"agent-{name}.jsonl").write_text(
        "".join(f"{json.dumps(entry)}\n" for entry in entries), encoding="utf-8"
    )


def _entry(prompt, tokens, message_id, cached=0):
    return {
        "type": "user",
        "message": {
            "id": message_id,
            "role": "user",
            "content": prompt,
            "usage": {"input_tokens": tokens, "cache_read_input_tokens": cached},
        },
    }


def test_should_answer_each_subagent_prompt_and_its_input_when_the_transcript_is_read(tmp_path):
    # Arrange
    transcript = _tree(tmp_path)
    _subagent(transcript.parent, "a1", [_entry("Review Story 7-1 at 9f2c1b7e4a6d", 1200, "m1", 300)])
    _subagent(transcript.parent, "a2", [_entry("Review Story 7-2 at 3f9a1c2b7d4e", 400, "m2")])
    target = ClaudeTranscriptApi()

    # Act
    usages = target.subagents(transcript)

    # Assert
    assert usages == (
        SubagentUsage("Review Story 7-1 at 9f2c1b7e4a6d", 1500),
        SubagentUsage("Review Story 7-2 at 3f9a1c2b7d4e", 400),
    )


def test_should_count_a_repeated_message_once_when_the_transcript_repeats_it(tmp_path):
    # Arrange
    transcript = _tree(tmp_path)
    _subagent(
        transcript.parent,
        "a1",
        [_entry("Review Story 7-1", 1000, "m1"), _entry("Review Story 7-1", 1000, "m1")],
    )
    target = ClaudeTranscriptApi()

    # Act
    usages = target.subagents(transcript)

    # Assert
    assert usages == (SubagentUsage("Review Story 7-1", 1000),)


def test_should_answer_no_subagent_when_the_session_started_none(tmp_path):
    # Arrange
    transcript = _tree(tmp_path)
    target = ClaudeTranscriptApi()

    # Act
    usages = target.subagents(transcript)

    # Assert
    assert usages == ()


def test_should_raise_when_a_subagent_file_is_not_a_transcript(tmp_path):
    # Arrange
    transcript = _tree(tmp_path)
    (transcript.parent / SESSION / "subagents" / "agent-broken.jsonl").write_text("{not json\n")
    target = ClaudeTranscriptApi()

    # Act
    act = lambda: target.subagents(transcript)

    # Assert
    with pytest.raises(OSError):
        act()


def test_should_keep_the_text_blocks_when_the_prompt_is_structured(tmp_path):
    # Arrange
    transcript = _tree(tmp_path)
    structured = {
        "type": "user",
        "message": {
            "id": "m1",
            "content": [{"type": "text", "text": "Review Story 7-1"}, {"type": "text", "text": "Code only."}],
            "usage": {"input_tokens": 50},
        },
    }
    _subagent(transcript.parent, "a1", [structured])
    target = ClaudeTranscriptApi()

    # Act
    [usage] = target.subagents(transcript)

    # Assert
    assert usage.prompt == "Review Story 7-1\nCode only."


def test_should_count_a_start_older_than_the_tail_when_the_tail_is_truncated(tmp_path):
    # Arrange: the start sits before the 512 KB window; reading only the tail would answer 0.
    transcript = _tree(tmp_path)
    start = {
        "type": "assistant",
        "message": {"content": [{"type": "tool_use", "id": "t-1", "name": "Agent"}]},
    }
    filler = json.dumps(
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "x" * TAIL_BYTES}]}}
    )
    transcript.write_text(f"{json.dumps(start)}\n{filler}\n", encoding="utf-8")
    target = ClaudeTranscriptApi()

    # Act
    count = target.running_subagents(transcript)

    # Assert
    assert count == 1
