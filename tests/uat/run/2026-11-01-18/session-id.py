"""Print one registered session's id."""

import json
import sys
from pathlib import Path

agent_id = sys.argv[1]
document = json.loads(Path("/tmp/cfuat-25/home/registry/sessions.json").read_text())
print(next(entry["session_id"] for entry in document["sessions"] if entry["agent_id"] == agent_id))
