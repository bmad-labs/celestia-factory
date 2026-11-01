"""Seed the two records the DM mapping needs that only a later Story writes for real.

`lab.created` is written by `celestia lab create` (Epic 4), so this run writes the line by hand in the
record's own shape. `contacts.json` is written by `celestia contacts set` in TC-2.9-02; this seeds an old
version with an Agent the new lists leave out, so "never merges" is observable.
"""

import json
import sys
from pathlib import Path

factory = Path(sys.argv[1])
factory.mkdir(parents=True, exist_ok=True)

lab = {
    "id": "01a1947f-0000-7000-8000-000000000001",
    "time": "2026-11-01T05:00:00.000Z",
    "agent": "runner",
    "kind": "lab.created",
    "request_id": "runner:lab-create:lab-1",
    "lab_id": "lab-1",
    "work_unit": "epic-2",
    "term_set": "teyvat",
    "lab_name": "Mondstadt",
    "dev_name": "Amber",
    "validator_name": "Kokomi",
    "port_base": 4100,
}
(factory / "labs.jsonl").write_text(json.dumps(lab, separators=(",", ":")) + "\n", encoding="utf-8")

contacts = {
    "updated_at": "2026-10-31T12:00:00Z",
    "updated_by": "delivery-manager",
    "may_message": {"po": ["architect"]},
}
(factory / "contacts.json").write_text(json.dumps(contacts, indent=2) + "\n", encoding="utf-8")
print("seeded labs.jsonl and contacts.json")
