"""A stand-in `gh` for the Story 2.6 UAT: the three reads a lesson's evidence makes.

`$UAT_GH_STATE` holds the pull requests and the check runs a case seeds. Every call appends one JSON
line to `$UAT_GH_LOG`, so a case proves what the runner sent. GitHub is never called, and no real token
is ever used.
"""

import json
import os
import sys

STATE = os.environ["UAT_GH_STATE"]
LOG = os.environ["UAT_GH_LOG"]
REPO = "acme/uat26"


def load() -> dict:
    with open(STATE, encoding="utf-8") as handle:
        return json.load(handle)


def flag(arguments: list[str], name: str) -> str:
    return arguments[arguments.index(name) + 1]


def main() -> int:
    arguments = sys.argv[1:]
    state = load()
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"argv": arguments}) + "\n")
    answer = _answer(state, arguments)
    if answer is None:
        sys.stderr.write(f"fake gh: unsupported command {arguments}\n")
        return 1
    print(json.dumps(answer))
    return 0


def _answer(state: dict, arguments: list[str]) -> dict | None:
    command, rest = arguments[0], arguments[1:]
    if command == "pr" and rest[0] == "view":
        return state["pulls"][rest[1]]
    if command == "api":
        sha = rest[0].split("/commits/")[1].split("/")[0]
        return {"total_count": len(state["checks"][sha]), "check_runs": state["checks"][sha]}
    if command == "issue" and rest[0] == "view":
        return {"author": {"login": state["issues"][rest[1]]}}
    return None


if __name__ == "__main__":
    sys.exit(main())
