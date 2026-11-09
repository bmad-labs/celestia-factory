"""The harness prune: an inbox item that names no live Channel message is removed, nothing else is."""

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parent / "harness" / "story-3-7" / "prune-orphan-items.py"


def _write(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(record, separators=(",", ":")) for record in records) + "\n")


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def test_should_remove_only_the_items_that_name_a_dead_message_when_the_channel_is_gone(tmp_path):
    # Arrange
    factory = tmp_path / "factory"
    _write(factory / "channels" / "interviews.jsonl", [{"kind": "channel.message", "id": "m1"}])
    inbox = factory / "agents" / "po" / "inbox.jsonl"
    _write(
        inbox,
        [
            {"kind": "inbox.item", "item": "message", "ref": "m1"},
            {"kind": "inbox.item", "item": "message", "ref": "gone"},
            {"kind": "inbox.item", "item": "notice", "ref": "gone"},
        ],
    )
    lab_inbox = factory / "labs" / "lab-1" / "agents" / "dev" / "inbox.jsonl"
    _write(lab_inbox, [{"kind": "inbox.item", "item": "message", "ref": "gone"}])
    target = [sys.executable, str(SCRIPT), str(factory)]

    # Act
    result = subprocess.run(target, capture_output=True, text=True, check=False)

    # Assert
    assert result.returncode == 0
    assert "orphan-items-removed=2" in result.stdout
    assert _read(inbox) == [
        {"kind": "inbox.item", "item": "message", "ref": "m1"},
        {"kind": "inbox.item", "item": "notice", "ref": "gone"},
    ]
    assert _read(lab_inbox) == []


def test_should_refuse_when_the_factory_root_does_not_exist(tmp_path):
    # Arrange
    target = [sys.executable, str(SCRIPT), str(tmp_path / "absent")]

    # Act
    result = subprocess.run(target, capture_output=True, text=True, check=False)

    # Assert
    assert result.returncode == 2
    assert "no such factory state root" in result.stderr
