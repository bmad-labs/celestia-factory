"""A stand-in `claude` at the Factory path: `--version` and `agents --json` from the registry.

Only the live pids of the scratch home are listed, as idle sessions; no real Claude Code runs.
"""

import json
import os
import sys
from pathlib import Path

SESSIONS = Path(os.environ.get("FACTORY_HOME", "/tmp/cfuat-37/home")) / "registry/sessions.json"


def main() -> int:
    arguments = sys.argv[1:]
    if arguments == ["--version"]:
        print("2.1.308 (Claude Code)")
        return 0
    if arguments == ["agents", "--json"]:
        sessions = json.loads(SESSIONS.read_text(encoding="utf-8"))["sessions"] if SESSIONS.exists() else []
        agents = []
        for entry in sessions:
            try:
                os.kill(entry["pid"], 0)
            except OSError:
                continue
            agents.append(
                {
                    "sessionId": entry["session_id"],
                    "name": entry["display_name"],
                    "pid": entry["pid"],
                    "status": "idle",
                }
            )
        print(json.dumps(agents))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
