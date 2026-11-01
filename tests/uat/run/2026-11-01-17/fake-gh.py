"""A stand-in `gh` for the Story 2.13 UAT: a tiny GitHub, held in the run folder.

Every call appends one JSON line to `$UAT_GH_LOG` (argv, stdin, `GH_TOKEN`, `GH_CONFIG_DIR`, and the
time), so a case can prove what the runner sent. `$UAT_GH_STATE` holds the objects the run created and
the failures a case asked for, in order. A case seeds a comment of the User, or of the Factory bot, by
appending it to `comments["<issue>"]`. GitHub is never called, and no real token is ever used.
"""

import json
import os
import sys
import time
from datetime import UTC, datetime

STATE = os.environ["UAT_GH_STATE"]
LOG = os.environ["UAT_GH_LOG"]
REPO = "acme/uat213"
BOT = "celestia-factory[bot]"


def load() -> dict:
    with open(STATE, encoding="utf-8") as handle:
        return json.load(handle)


def save(state: dict) -> None:
    with open(STATE, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2)


def flag(arguments: list[str], name: str) -> str:
    return arguments[arguments.index(name) + 1]


def flags(arguments: list[str], name: str) -> list[str]:
    return [arguments[i + 1] for i, value in enumerate(arguments) if value == name]


def stamp() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def main() -> int:
    arguments = sys.argv[1:]
    body = "" if sys.stdin.isatty() else sys.stdin.read()
    state = load()
    for key, value in (("prs", []), ("issues", []), ("comments", {}), ("reviews", []), ("labels", [])):
        state.setdefault(key, value)
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "argv": arguments,
                    "stdin": body,
                    "token": os.environ.get("GH_TOKEN"),
                    "config_dir": os.environ.get("GH_CONFIG_DIR"),
                    "time": time.time(),
                }
            )
            + "\n"
        )

    failures = state.get("failures", [])
    if failures:
        failure = failures[0]
        if failure.get("match", []) == arguments[: len(failure.get("match", []))]:
            failures.pop(0)
            state["failures"] = failures
            save(state)
            if failure.get("sleep"):
                time.sleep(failure["sleep"])
            sys.stderr.write(failure.get("message", "HTTP 500: fake failure") + "\n")
            return failure.get("status", 1)

    answer = _answer(state, arguments, body)
    save(state)
    if answer is not None:
        print(answer)
    return 0


def _answer(state: dict, arguments: list[str], body: str) -> str | None:
    command, rest = arguments[0], arguments[1:]
    if command == "label":
        state["labels"].append(rest[0])
        return None
    if command == "pr" and rest[0] == "list":
        head = flag(rest, "--head")
        return json.dumps([pr for pr in state["prs"] if pr["head"] == head])
    if command == "pr" and rest[0] == "create":
        number = state.get("next_pr", 42)
        state["next_pr"] = number + 1
        state["prs"].append(
            {
                "number": number,
                "url": f"https://github.com/{REPO}/pull/{number}",
                "head": flag(rest, "--head"),
                "base": flag(rest, "--base"),
                "title": flag(rest, "--title"),
                "body": body,
            }
        )
        return f"https://github.com/{REPO}/pull/{number}"
    if command == "issue" and rest[0] == "list":
        state["issue_app"] = flag(rest, "--app") if "--app" in rest else None
        return json.dumps(
            [
                {"number": issue["number"], "url": issue["url"], "body": issue["body"]}
                for issue in state["issues"]
            ]
        )
    if command == "issue" and rest[0] == "view":
        return json.dumps({"comments": state["comments"].get(str(rest[1]), [])})
    if command == "issue" and rest[0] == "create":
        number = state.get("next_issue", 60)
        state["next_issue"] = number + 1
        state["issues"].append(
            {
                "number": number,
                "url": f"https://github.com/{REPO}/issues/{number}",
                "title": flag(rest, "--title"),
                "body": body,
                "labels": flags(rest, "--label"),
                "assignee": flag(rest, "--assignee") if "--assignee" in rest else None,
            }
        )
        return f"https://github.com/{REPO}/issues/{number}"
    if command == "issue" and rest[0] == "close":
        for issue in state["issues"]:
            if issue["number"] == int(rest[1]):
                issue["closed"] = True
                issue["close_reason"] = flag(rest, "--reason") if "--reason" in rest else None
        return None
    if command == "issue" and rest[0] == "comment":
        comment_id = state.get("next_comment", 1003)
        state["next_comment"] = comment_id + 1
        url = f"https://github.com/{REPO}/issues/{rest[1]}#issuecomment-{comment_id}"
        state["comments"].setdefault(str(rest[1]), []).append(
            {"id": comment_id, "url": url, "body": body, "author": {"login": BOT}, "createdAt": stamp()}
        )
        return url
    if command == "api" and rest[0].endswith("/replies"):
        review_id = state.get("next_review", 2001)
        state["next_review"] = review_id + 1
        state["reviews"].append({"id": review_id, "body": json.loads(body)["body"]})
        return json.dumps(
            {"id": review_id, "html_url": f"https://github.com/{REPO}/pull/42#discussion_r{review_id}"}
        )
    if command == "api" and rest[0].endswith("/comments"):
        return json.dumps(state["reviews"])
    sys.stderr.write(f"fake gh: unsupported command {arguments}\n")
    return None


if __name__ == "__main__":
    sys.exit(main())
