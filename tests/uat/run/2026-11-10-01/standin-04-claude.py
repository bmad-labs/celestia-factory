#!/usr/bin/env python3
"""Stand-in `claude` for TC-1.19-04.

`--version` answers the pin, `auth status --json` always answers logged out, and `auth login` prints
one authorize URL then waits on stdin forever: no code can ever verify this login, so only the
deadline or `--cancel` can end it. Every call is appended to `$CFUAT19_STATE/calls.log`.
"""
import json
import os
import sys
import time
from pathlib import Path

STATE = Path(os.environ.get("CFUAT19_STATE", "/tmp/cfuat-19/state"))
CALLS = STATE / "calls.log"
URL = "https://claude.com/cai/oauth/authorize?code=true&client_id=cfuat-standin&state=cfuat-standin"


def log(line: str) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    with CALLS.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def main(argv: list[str]) -> int:
    if argv[:1] == ["--version"]:
        print("2.1.308 (Claude Code)")
        return 0
    if argv[:2] == ["auth", "status"]:
        print(json.dumps({"loggedIn": False, "authMethod": "none"}))
        log("auth status loggedIn=false")
        return 1
    if argv[:2] == ["auth", "login"]:
        log(f"auth login start pid={os.getpid()}")
        print(f"Sign in at {URL}", flush=True)
        while True:
            time.sleep(60)
    log("other " + " ".join(argv))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
