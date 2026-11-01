"""Print the session id the registry holds for one Agent id."""

import json
import os
import sys
from pathlib import Path

agent_id = sys.argv[1]
path = Path(os.environ["FACTORY_HOME"]) / "registry/sessions.json"
document = json.loads(path.read_text())
[session] = [entry for entry in document["sessions"] if entry["agent_id"] == agent_id]
print(session["session_id"])
