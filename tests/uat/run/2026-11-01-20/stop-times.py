"""Print one stop record's step times, so a case proves the wait and the signal.

Usage: python3 stop-times.py registry/stop.json
"""

import json
import sys
from datetime import datetime

record_path = sys.argv[1]
with open(record_path, encoding="utf-8") as handle:
    record = json.load(handle)
for step in record.get("sessions", []):
    print(
        step["agent_id"],
        "phase=" + step["phase"],
        "reason=" + step.get("end_reason", "stop"),
        "noticed_at=" + step["noticed_at"],
        "final_save_at=" + step.get("final_save_at", "-"),
        "term_at=" + step.get("term_at", "-"),
    )
print("stopping", record.get("stopping"), "finished_at", record.get("finished_at", "-"))


def _moment(text):
    return datetime.fromisoformat(text)


steps = record.get("sessions", [])
for step in steps:
    if step.get("final_save_at") and step.get("term_at"):
        print(
            step["agent_id"],
            "save_to_sigterm_s",
            (_moment(step["term_at"]) - _moment(step["final_save_at"])).total_seconds(),
        )
    if step.get("noticed_at") and step.get("term_at"):
        print(
            step["agent_id"],
            "notice_to_sigterm_s",
            (_moment(step["term_at"]) - _moment(step["noticed_at"])).total_seconds(),
        )
