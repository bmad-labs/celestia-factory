"""Register one session in the scratch home's registry, as the runner would."""

import json
import os
import sys
import uuid
from pathlib import Path

agent_id, role, display_name, pid = (
    sys.argv[1],
    sys.argv[2],
    sys.argv[3],
    int(os.environ["SESSION_PID"]),
)
path = Path(os.environ["FACTORY_HOME"]) / "registry/sessions.json"
# A Dev Agent session carries the Story it builds, as its `SessionStart` report gives it; the read
# hook answers nothing for a Dev session without one, so a case that runs `Stop` must pass its Story.
# Every shared Role answers none, which is the field's default.
story_id = sys.argv[4] if len(sys.argv) > 4 else None
document = json.loads(path.read_text()) if path.exists() else {"sessions": []}
# A session on another runtime SHA than the deployed one is restarted on the next tick (Story 1.17),
# and the restart sends SIGTERM to the pid below — so the harness registers the deployed SHA.
deployed = Path(os.environ["FACTORY_HOME"]) / "registry/runtime.json"
runtime_sha = (
    json.loads(deployed.read_text())["sha"]
    if deployed.exists()
    else "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"
)
entry = {
    "agent_id": agent_id,
    "role": role,
    # A case that adopts the session id a dispatch launched passes it in `SESSION_ID`: the lock that
    # launch holds is then the one the runner reads as live for this entry.
    "session_id": os.environ.get("SESSION_ID") or str(uuid.uuid5(uuid.NAMESPACE_URL, f"cfuat-37:{agent_id}")),
    "display_name": display_name,
    "pid": pid,
    "window_id": "@1",
    "marker": "n-uat37",
    "runtime_sha": runtime_sha,
    "started_at": "2026-11-02T09:00:00Z",
    "status": "idle",
    "compactions": 0,
    "compactions_unplanned": 0,
}
if story_id is not None:
    entry["story_id"] = story_id
kept = [entry for entry in document["sessions"] if entry["agent_id"] != agent_id]
document["sessions"] = [*kept, entry]
document["updated_at"] = "2026-11-02T09:00:00Z"
path.write_text(json.dumps(document, indent=2) + "\n")
print("registered", agent_id, role, display_name, pid)
