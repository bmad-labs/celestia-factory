"""Print the field the registry holds for one Agent id, the process pid by default.

TC-3.8-02 addresses the session socket by this pid (`uds:…/<pid>.sock`), so `pid` is the default.
"""

import json
import os
import sys
from pathlib import Path

agent_id = sys.argv[1]
field = sys.argv[2] if len(sys.argv) > 2 else "pid"
path = Path(os.environ["FACTORY_HOME"]) / "registry/sessions.json"
document = json.loads(path.read_text())
[session] = [entry for entry in document["sessions"] if entry["agent_id"] == agent_id]
print(session[field])
