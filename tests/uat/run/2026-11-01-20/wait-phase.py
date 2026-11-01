"""Wait until one Agent's stop step reaches a phase, so a case reads the record at that moment.

Usage: python3 wait-phase.py <phase> [agent ...]
The stop record is `$FACTORY_HOME/registry/stop.json`; the timeout is 240 s.
"""

import json
import os
import sys
import time
from pathlib import Path

phase = sys.argv[1]
agents = sys.argv[2:] or None
record = Path(os.environ["FACTORY_HOME"]) / "registry" / "stop.json"
deadline = time.monotonic() + 240


def reached() -> bool:
    try:
        document = json.loads(record.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return False
    steps = [step for step in document.get("sessions", []) if agents is None or step["agent_id"] in agents]
    return bool(steps) and all(step["phase"] == phase for step in steps)


while not reached():
    if time.monotonic() >= deadline:
        print(record.read_text(encoding="utf-8") if record.exists() else f"no record at {record}")
        sys.exit(1)
    time.sleep(1)
print(f"phase {phase} reached")
