#!/usr/bin/env python3
"""Read this run's records by request id: the item time, the ack time and the wakes in between for each
of the case's two questions, from the PO transcript, the Channel and the PO inbox."""
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

DOORBELL = re.compile(r"\[factory-wake id=([a-z0-9-]+)\]")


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


transcript, channel_path, inbox_path = sys.argv[1], sys.argv[2], sys.argv[3]
channel = [json.loads(row) for row in Path(channel_path).read_text().splitlines() if row]
inbox = [json.loads(row) for row in Path(inbox_path).read_text().splitlines() if row]

wakes = []
for row in Path(transcript).read_text().splitlines():
    if not row.strip():
        continue
    entry = json.loads(row)
    if entry.get("type") != "user" or not isinstance(entry.get("timestamp"), str):
        continue
    wakes.extend((moment(entry["timestamp"]), wake_id) for wake_id in DOORBELL.findall(text_of(entry)))
wakes.sort()

items = [row for row in inbox if row["kind"] == "inbox.item"]
acks = [row for row in inbox if row["kind"] == "inbox.acked"]

for suffix in ("", "b"):
    request_id = f"operations-director:uat:tc-7-5-01{suffix}"
    message = next(
        (row for row in channel if row["kind"] == "channel.message" and row["request_id"] == request_id),
        None,
    )
    if message is None:
        print(f"{request_id}: absent")
        continue
    item = next((row for row in items if row["ref"] == message["id"]), None)
    if item is None:
        print(f"{request_id}: no item")
        continue
    ack = next((row for row in acks if item["id"] in row["items"]), None)
    print(f"request {request_id}")
    print(f"  message {message['time']} {message['id']}")
    print(f"  item    {item['time']} {item['id']} kind {item['item']} text-copied {'text' in item}")
    print(f"  ack     {ack['time'] if ack else 'none'}")
    start = moment(item["time"])
    end = moment(ack["time"]) if ack else datetime.now(UTC)
    inside = sorted({wake_id for when, wake_id in wakes if start <= when <= end})
    print(f"  wakes-in-window {inside}")

print("all-wakes")
for when, wake_id in wakes:
    print(f"  {when.isoformat()} {wake_id}")

# The inbox carries every earlier pause; only this run's notices explain these wakes.
for row in items:
    if row["item"] == "notice" and moment(row["time"]) >= datetime(2026, 11, 9, 16, 12, tzinfo=UTC):
        ack = next((line for line in acks if row["id"] in line["items"]), None)
        print(f"notice {row['time']} {row['id']} acked {ack['time'] if ack else 'none'}")
