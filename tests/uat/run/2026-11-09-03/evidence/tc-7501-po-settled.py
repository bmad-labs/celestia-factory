import json, sys
from datetime import datetime

def moment(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

control = json.load(open(sys.argv[3]))
paused_at = control.get("paused_at")
inbox = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
notices = [
    line for line in inbox
    if line["kind"] == "inbox.item"
    and line["item"] == "notice"
    and paused_at
    and moment(line["time"]) >= moment(paused_at)
]
sessions = json.load(open(sys.argv[2]))["sessions"]
status = next((session["status"] for session in sessions if session["agent_id"] == "po"), "absent")
print("settled", bool(notices) and all(item["id"] in acked for item in notices) and status == "idle")
