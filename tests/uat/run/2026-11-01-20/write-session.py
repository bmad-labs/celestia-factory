"""Register one session in the scratch home's registry, as the runner would.

Usage: SESSION_PID=$$ python3 write-session.py <agent> <role> <display> [status]
"""

import json
import os
import sys
import uuid
from pathlib import Path

agent_id, role, display_name = sys.argv[1], sys.argv[2], sys.argv[3]
status = sys.argv[4] if len(sys.argv) > 4 else "idle"
# One registration is one launch: a new session id and marker per call, as the launch handler makes them.
# A reused pair would give two `session.ended` records one request id with different fields (`CF104`).
launch = uuid.uuid4()
path = Path("/tmp/cfuat-27/home/registry/sessions.json")
document = json.loads(path.read_text()) if path.exists() else {"sessions": []}
entry = {
    "agent_id": agent_id,
    "role": role,
    "session_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"cfuat-27:{agent_id}:{launch}")),
    "display_name": display_name,
    "pid": int(os.environ["SESSION_PID"]),
    "window_id": "@1",
    "marker": f"n-uat27-{launch.hex[:8]}",
    "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
    "started_at": "2026-10-31T00:00:00Z",
    "status": status,
    "compactions": 0,
    "compactions_unplanned": 0,
    "profile": {
        "model": "opus",
        "effort": "high",
        "autocompact_window": 500000,
        "active_compact_at": 0.8,
        "active_compact_idle_min": 40,
        "active_compact_idle_min_tokens": 100000,
        "late_checkpoint_at": 0.9,
        "checkpoint_wait_min": 10,
        "max_compactions": 3,
        "max_rss_mb": 6144,
    },
}
kept = [entry for entry in document["sessions"] if entry["agent_id"] != agent_id]
document["sessions"] = [*kept, entry]
document["updated_at"] = "2026-11-01T09:00:00Z"
path.write_text(json.dumps(document, indent=2) + "\n")
print("registered", agent_id, role, display_name)
