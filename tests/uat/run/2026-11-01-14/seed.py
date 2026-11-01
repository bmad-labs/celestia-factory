"""Seed what only a later Story writes for real: a Lab's `general` Channel, old Help Requests and a sleep.

The Channel header comes with `celestia channel create` (Story 2.8) when a Lab is created (Epic 4); this run
writes the line in the record's own shape. Three old requests let the real `loop` timer show the 5-minute
step clock in awake time: two opened long enough ago to run out (`lab`, `higher`), one opened later, whose
whole span minus a logged `runner.sleep` stays under five awake minutes.
"""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

factory = Path(sys.argv[1])
(factory / "labs/lab-1/channels").mkdir(parents=True, exist_ok=True)
(factory / "help").mkdir(parents=True, exist_ok=True)
(factory / "runner").mkdir(parents=True, exist_ok=True)

now = datetime.now(UTC)


def stamp(moment):
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


SEEDS = {
    "lab-1-dev:help:seed-clock": (
        "0199a6f0-0200-7000-8000-000000000200",
        "lab-1-dev",
        ["lab-1-validator"],
        "lab",
    ),
    "lab-1-validator:help:seed-sleep": (
        "0199a6f0-0201-7000-8000-000000000201",
        "lab-1-validator",
        ["lab-1-dev"],
        "lab",
    ),
    "review-lead:help:seed-higher": (
        "0199a6f0-0202-7000-8000-000000000202",
        "review-lead",
        ["delivery-manager"],
        "higher",
    ),
    "lab-1-dev:help:seed-wait": (
        "0199a6f0-0204-7000-8000-000000000204",
        "lab-1-dev",
        ["lab-1-validator"],
        "lab",
    ),
}
OPENED_AGO = {
    "lab-1-dev:help:seed-clock": timedelta(minutes=9),
    "lab-1-validator:help:seed-sleep": timedelta(minutes=5),
    "review-lead:help:seed-higher": timedelta(minutes=9),
    "lab-1-dev:help:seed-wait": timedelta(minutes=9),
}

header = {
    "id": "0199a6f0-0300-7000-8000-000000000300",
    "time": stamp(now),
    "agent": "runner",
    "kind": "channel.created",
    "request_id": "runner:channel:lab-1-general",
    "channel": "lab-1-general",
    "owner": "lab-1-dev",
    "visibility": "private",
    "members": ["lab-1-dev", "lab-1-validator"],
}
(factory / "labs/lab-1/channels/general.jsonl").write_text(
    json.dumps(header, separators=(",", ":")) + "\n", encoding="utf-8"
)

lines = []
for request_id, (record_id, agent, helpers, step) in SEEDS.items():
    lines.append(
        {
            "id": record_id,
            "time": stamp(now - OPENED_AGO[request_id]),
            "agent": agent,
            "kind": "help.opened",
            "request_id": request_id,
            "step": step,
            "helpers": helpers,
            "blocked": "A seed request for the 5-minute step clock.",
            "tried": "Nothing yet; the clock is what this line tests.",
            "looked": ["the UAT seed"],
            "options": ["Move up", "Wait"],
            "recommendation": "Move up",
        }
    )
(factory / "help/requests.jsonl").write_text(
    "".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines), encoding="utf-8"
)

# The fourth request got a wait reply a minute after it opened: its step waits 30 minutes from that reply.
wait = {
    "id": "0199a6f0-0205-7000-8000-000000000205",
    "time": stamp(now - timedelta(minutes=8)),
    "agent": "lab-1-validator",
    "kind": "help.replied",
    "request_id": "lab-1-validator:help-reply:seed-wait",
    "help_id": SEEDS["lab-1-dev:help:seed-wait"][0],
    "reply": "wait",
    "text": "Checking with the Architect.",
    "wait_minutes": 30,
}
(factory / "help/requests.jsonl").open("a", encoding="utf-8").write(
    json.dumps(wait, separators=(",", ":")) + "\n"
)

# The Mac slept for the last three minutes, so every request made one minute of awake progress less.
sleep = {
    "id": "0199a6f0-0203-7000-8000-000000000203",
    "time": stamp(now),
    "agent": "runner",
    "kind": "runner.sleep",
    "request_id": "runner:sleep:seed",
    "from": stamp(now - timedelta(minutes=3)),
    "to": stamp(now),
}
(factory / "runner/sleeps.jsonl").write_text(
    json.dumps(sleep, separators=(",", ":")) + "\n", encoding="utf-8"
)
print("seeded lab-1-general, four old Help Requests, a wait reply and one three-minute sleep")
