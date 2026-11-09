import json, re, sys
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


channel = [json.loads(row) for row in Path(sys.argv[2]).read_text().splitlines() if row]
inbox = [json.loads(row) for row in Path(sys.argv[3]).read_text().splitlines() if row]
wakes = []
for row in Path(sys.argv[1]).read_text().splitlines():
    if not row.strip():
        continue
    entry = json.loads(row)
    if entry.get("type") != "user" or not isinstance(entry.get("timestamp"), str):
        continue
    wakes.extend((moment(entry["timestamp"]), wake_id) for wake_id in DOORBELL.findall(text_of(entry)))
wakes.sort()

# Match by the case's own request id: the Channel also carries the OD's answer to a stale item, and
# position would count that row instead of this case's question.
def asked(suffix):
    return next(
        (
            row for row in channel
            if row["kind"] == "channel.message"
            and row["request_id"] == f"operations-director:uat:tc-7-5-01{suffix}"
        ),
        None,
    )
items = [row for row in inbox if row["kind"] == "inbox.item"]
acks = [row for row in inbox if row["kind"] == "inbox.acked"]


def item_of(message):
    return next((row for row in items if row["ref"] == message["id"]), None)


def acked_at(item):
    return next(
        (moment(row["time"]) for row in acks if item["id"] in row["items"]),
        datetime.now(UTC),
    )


def between(start, end):
    return sorted({wake_id for when, wake_id in wakes if start <= when <= end})


first = asked("")
first_item = item_of(first) if first else None
question_wakes = (
    between(moment(first_item["time"]), acked_at(first_item)) if first_item else []
)
notices = sorted((row for row in items if row["item"] == "notice"), key=lambda row: row["time"])
pause = (
    next((row for row in notices if moment(row["time"]) > moment(first["time"])), None)
    if first
    else None
)
pause_wakes = between(moment(pause["time"]), acked_at(pause)) if pause else []
second = asked("b")
second_item = item_of(second) if second else None
resume = (
    next((row for row in notices if moment(row["time"]) > moment(second_item["time"])), None)
    if second_item
    else None
)
paused_wakes = (
    between(
        moment(second_item["time"]),
        moment(resume["time"]) if resume else datetime.now(UTC),
    )
    if second_item
    else []
)
print("wakes", len({wake_id for _, wake_id in wakes}))
print("question-wake-id", ",".join(question_wakes))
print("question-wakes", len(question_wakes))
print("pause-wakes", len(pause_wakes))
print("paused-wakes", len(paused_wakes))
