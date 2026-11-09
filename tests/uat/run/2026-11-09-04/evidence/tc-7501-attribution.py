"""Re-read this run's records by record id, because the case reader indexes the questions by position.

Not part of the case: a reading of the same files the case read.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

FH = Path("/Users/admin/.celestia/bmad-labs-celestia-factory-test")
CHANNEL = Path(sys.argv[1]) if len(sys.argv) > 1 else FH / "gate/state/.factory/channels/interviews.jsonl"
DOORBELL = re.compile(r"\[factory-wake id=([a-z0-9-]+)\]")
FIRST_QUESTION = "2026-11-09T07:49:51.598Z"


def moment(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def text_of(entry):
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(block.get("text", "") for block in content if isinstance(block, dict))
    return ""


transcript = sorted(
    (FH / "claude/projects").glob("*-work-po/*.jsonl"), key=lambda path: path.stat().st_mtime
)[-1]
channel = [json.loads(row) for row in CHANNEL.read_text().splitlines() if row]
inbox = [
    json.loads(row)
    for row in (FH / "gate/state/.factory/agents/po/inbox.jsonl").read_text().splitlines()
    if row
]
wakes = []
for row in transcript.read_text().splitlines():
    if not row.strip():
        continue
    entry = json.loads(row)
    if entry.get("type") != "user" or not isinstance(entry.get("timestamp"), str):
        continue
    wakes.extend(
        (moment(entry["timestamp"]), wake_id) for wake_id in DOORBELL.findall(text_of(entry))
    )
wakes.sort()
items = {row["ref"]: row for row in inbox if row["kind"] == "inbox.item"}
acks = [row for row in inbox if row["kind"] == "inbox.acked"]
notices = sorted(
    (row for row in inbox if row["kind"] == "inbox.item" and row["item"] == "notice"),
    key=lambda row: row["time"],
)


def acked_at(item):
    return next((moment(row["time"]) for row in acks if item["id"] in row["items"]), None)


def between(start, end):
    return [wake_id for when, wake_id in wakes if start <= when <= end]


print("transcript", transcript.name)
for message in channel:
    if (
        message["kind"] != "channel.message"
        or message["topic"] != "interview"
        or message["to"] != ["po"]
    ):
        continue
    item = items.get(message["id"])
    acked = acked_at(item) if item else None
    ring = between(moment(item["time"]), acked) if item else []
    print(
        "question",
        message["id"],
        message["time"],
        "item",
        item["id"] if item else None,
        "acked",
        acked,
        "wakes",
        ring,
    )

pause = next((row for row in notices if moment(row["time"]) > moment(FIRST_QUESTION)), None)
second = next(
    row
    for row in channel
    if row["kind"] == "channel.message"
    and row["to"] == ["po"]
    and row["text"].startswith("UAT TC-7.5-01: this question waits")
)
resume = next((row for row in notices if moment(row["time"]) > moment(second["time"])), None)
print("pause-notice", pause["time"], "wakes", between(moment(pause["time"]), acked_at(pause)))
print(
    "paused-item",
    second["time"],
    "acked-at",
    acked_at(items[second["id"]]),
    "resume-notice",
    resume["time"] if resume else None,
)
print(
    "paused-wakes-before-resume",
    between(moment(items[second["id"]]["time"]), moment(resume["time"])),
)
print("all-wakes", [(when.isoformat(), wake_id) for when, wake_id in wakes])
