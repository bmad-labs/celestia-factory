"""Register one session in the scratch home's registry, as the runner would.

`write-session.py <agent-id> <role> [display-name]`, with the caller's pid in `$SESSION_PID`. The
display name defaults to the agent id, as TC-3.8-02, 04 and 05 call it.
"""

import json
import os
import sys
import uuid
from pathlib import Path

agent_id, role = sys.argv[1], sys.argv[2]
display_name = sys.argv[3] if len(sys.argv) > 3 else agent_id
pid = int(os.environ["SESSION_PID"])
path = Path(os.environ["FACTORY_HOME"]) / "registry/sessions.json"
document = json.loads(path.read_text()) if path.exists() else {"sessions": []}
entry = {
    "agent_id": agent_id,
    "role": role,
    "session_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"cfuat-38:{agent_id}")),
    "display_name": display_name,
    "pid": pid,
    "window_id": "@1",
    "marker": "n-uat38",
    "runtime_sha": "c516f8a0f1e2d3c4b5a69788f9e0d1c2b3a49586",
    "started_at": "2026-11-02T09:00:00Z",
    "status": "idle",
    "compactions": 0,
    "compactions_unplanned": 0,
}
kept = [entry for entry in document["sessions"] if entry["agent_id"] != agent_id]
document["sessions"] = [*kept, entry]
document["updated_at"] = "2026-11-02T09:00:00Z"
path.write_text(json.dumps(document, indent=2) + "\n")
print("registered", agent_id, role, display_name, pid)
