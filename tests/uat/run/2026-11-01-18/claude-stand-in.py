"""A stand-in `claude` at the Factory path: `--version` and `agents --json` from the registry.

Only the live pids of the scratch home are listed. `registry/uat-status.json` may name one Agent `busy`;
every other live pid answers `idle`. No real Claude Code runs.
"""

import json
import os
import sys
from pathlib import Path

HOME = Path("/tmp/cfuat-25/home")
SESSIONS = HOME / "registry/sessions.json"
STATUSES = HOME / "registry/uat-status.json"


def _status(entry: dict) -> str:
    try:
        statuses = json.loads(STATUSES.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return "idle"
    return statuses.get(entry["agent_id"], "idle")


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
                    "status": _status(entry),
                }
            )
        print(json.dumps(agents))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
