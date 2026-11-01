"""Write one registered session into the scratch home's registry, as the runner would."""

import json
import os
import sys
import uuid
from pathlib import Path

agent_id, role, pid = sys.argv[1], sys.argv[2], int(os.environ["SESSION_PID"])
path = Path(os.environ["FACTORY_HOME"]) / "registry/sessions.json"
document = json.loads(path.read_text()) if path.exists() else {"sessions": []}
entry = {
    "agent_id": agent_id,
    "role": role,
    # One fixed id per Agent, so two Agents never share a session id in this run.
    "session_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"cfuat-29:{agent_id}")),
    "display_name": agent_id,
    "pid": pid,
    "window_id": "@1",
    "marker": "n-uat29",
    "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
    "started_at": "2026-11-01T05:00:00Z",
    "status": "idle",
    "compactions": 0,
    "compactions_unplanned": 0,
}
kept = [entry for entry in document["sessions"] if entry["agent_id"] != agent_id]
document["sessions"] = [*kept, entry]
document["updated_at"] = "2026-11-01T05:00:00Z"
path.write_text(json.dumps(document, indent=2) + "\n")
print("registered", agent_id, role, pid)
