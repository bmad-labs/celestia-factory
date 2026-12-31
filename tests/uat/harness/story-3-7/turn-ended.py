"""Exit 0 when the Agent's last turn ended after the time in `argv[2]` (default: any); prints that time."""

import json
import os
import sys
from pathlib import Path

sessions = json.loads((Path(os.environ["FACTORY_HOME"]) / "registry/sessions.json").read_text())["sessions"]
ended = next((entry.get("last_stop_at") for entry in sessions if entry["agent_id"] == sys.argv[1]), None)
print(ended)
sys.exit(0 if ended and ended > (sys.argv[2] if len(sys.argv) > 2 else "") else 1)
