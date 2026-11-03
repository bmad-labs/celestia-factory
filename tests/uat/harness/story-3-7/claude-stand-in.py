"""A stand-in `claude` at the Factory path: `--version`, `agents --json`, and a recorded launch.

Only the live pids of the scratch home are listed, as idle sessions; no real Claude Code runs. A launch
(`--settings …`) records its argv in `registry/claude-argv.jsonl` and then sleeps, so the pane stays alive
and a case can read the prompt the runner passed. `argv` holds every argument, so the last one is the
prompt; the file is JSON Lines because a prompt holds newlines.
"""

import json
import os
import sys
import time
from pathlib import Path

HOME = Path(os.environ.get("FACTORY_HOME", "/tmp/cfuat-37/home"))
SESSIONS = HOME / "registry/sessions.json"
ARGV_LOG = HOME / "registry/claude-argv.jsonl"


def main() -> int:
    arguments = sys.argv[1:]
    if arguments == ["--version"]:
        print("2.1.308 (Claude Code)")
        return 0
    if arguments == ["agents", "--json"]:
        print(json.dumps(_agents()))
        return 0
    _record(arguments)
    time.sleep(3600)
    return 0


def _agents() -> list[dict]:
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
    return agents


def _record(arguments: list[str]) -> None:
    """Keep one JSON line per launch: `argv` is the whole command line the runner built."""
    ARGV_LOG.parent.mkdir(parents=True, exist_ok=True)
    with ARGV_LOG.open("a", encoding="utf-8") as log:
        log.write(json.dumps({"argv": arguments}) + "\n")


if __name__ == "__main__":
    sys.exit(main())
