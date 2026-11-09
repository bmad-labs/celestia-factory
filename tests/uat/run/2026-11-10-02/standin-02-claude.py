#!/usr/bin/env python3
"""Stand-in `claude` for TC-1.19-02.

`auth status --json` answers logged in only after a code was written to the waiting `auth login` child.
`auth login` prints the authorize URL in the shape Claude Code 2.1.308 uses, an OSC-8 hyperlink
`ESC]8;;<url>BEL<url>ESC]8;;BEL`, then waits on stdin and exits as soon as the code arrives, so the
runner's stop meets a finished child. Every call is appended to `$CFUAT19_STATE/calls.log`.
"""
import json
import os
import sys
from pathlib import Path

STATE = Path(os.environ.get("CFUAT19_STATE", "/tmp/cfuat-19/state"))
MARKER = STATE / "logged-in"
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
        logged_in = MARKER.exists()
        print(json.dumps({"loggedIn": logged_in, "authMethod": "oauth" if logged_in else "none"}))
        log(f"auth status loggedIn={str(logged_in).lower()}")
        return 0 if logged_in else 1
    if argv[:2] == ["auth", "login"]:
        log("auth login start")
        print(f"Sign in at \x1b]8;;{URL}\x07{URL}\x1b]8;;\x07", flush=True)
        code = sys.stdin.readline()
        log(f"auth login code={code.strip()}")
        MARKER.write_text("verified\n", encoding="utf-8")
        print("Login successful.", flush=True)
        return 0
    log("other " + " ".join(argv))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
