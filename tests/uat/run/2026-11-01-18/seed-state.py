"""Seed one `meter/<session>.state.json` as the runner writes it (D23)."""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

session_id = sys.argv[1]
phase = sys.argv[2]
minutes_ago = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
checkpoint = sys.argv[4] if len(sys.argv) > 4 else None
baseline = float(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] else None
checkpoint_due = len(sys.argv) > 6 and sys.argv[6] == "true"
pct = float(sys.argv[7]) if len(sys.argv) > 7 else 85.0

written = (datetime.now(UTC) - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
document = {
    "session_id": session_id,
    "context_pct": pct,
    "phase": phase,
    "checkpoint_due": checkpoint_due,
    "written_at": written,
}
if checkpoint:
    document["last_checkpoint_id"] = checkpoint
if baseline is not None:
    document["quiet_baseline_cost_usd"] = baseline
folder = Path("/tmp/cfuat-25/home/meter")
folder.mkdir(parents=True, exist_ok=True)
(folder / f"{session_id}.state.json").write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
print(json.dumps(document))
