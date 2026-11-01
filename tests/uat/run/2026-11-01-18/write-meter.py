"""Write one status-line reading into the scratch home's meter, as the status line app would (AD-13)."""

import json
import sys
from pathlib import Path

session_id, cost, tokens = sys.argv[1], sys.argv[2], sys.argv[3]
folder = Path("/tmp/cfuat-25/home/meter")
folder.mkdir(parents=True, exist_ok=True)
document = {
    "session_id": session_id,
    "cost_usd": float(cost),
    "written_at": "2026-11-01T10:00:00Z",
    "model": "opus",
    "context_tokens": int(tokens),
}
(folder / f"{session_id}.json").write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
print("meter", session_id, tokens)
