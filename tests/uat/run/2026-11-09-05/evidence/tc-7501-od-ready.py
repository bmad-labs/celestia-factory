import json, sys
from pathlib import Path

sessions = json.load(open(sys.argv[1]))["sessions"]
status = next(
    (session["status"] for session in sessions if session["agent_id"] == "operations-director"),
    "absent",
)
folder = Path(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else None
files = (
    sorted(folder.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)
    if folder is not None and folder.is_dir()
    else []
)
rows = [json.loads(row) for row in open(files[0]) if row.strip()] if files else []
turns = [row for row in rows if row.get("type") in ("user", "assistant")]
idle = status == "idle"
done = bool(turns) and turns[-1].get("type") == "assistant"
print("od-ready", idle and done)
print("od-idle", idle)
print("od-turn-done", done)
