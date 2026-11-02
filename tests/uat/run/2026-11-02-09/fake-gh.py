"""A stand-in `gh` for the Story 3.5 UAT: a tiny GitHub, held in the run folder.

Every call appends one JSON line to `$UAT_GH_LOG` (argv, stdin, `GH_TOKEN`, `GH_CONFIG_DIR`, and the
time), so a case can prove what the runner sent. `$UAT_GH_STATE` holds the objects the run created and
the failures a case asked for, in order. GitHub is never called, and no real token is ever used.

Adapted from tests/uat/run/2026-11-02-05/fake-gh.py (TC-3.4-03's harness), with the four calls Story
3.5 adds: `pr view` with the PR state and its comments, `pr list --state open`, `pr merge` with
`--match-head-commit`, and the `check-runs` POST.
"""

import json
import os
import sys
import time
from datetime import UTC, datetime

STATE = os.environ["UAT_GH_STATE"]
LOG = os.environ["UAT_GH_LOG"]
REPO = "acme/uat35"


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


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def main() -> int:
    arguments = sys.argv[1:]
    body = "" if sys.stdin.isatty() else sys.stdin.read()
    state = load()
    for key, value in (
        ("prs", []),
        ("issues", []),
        ("comments", {}),
        ("reviews", []),
        ("labels", []),
        ("pulls", []),
        ("merges", []),
        ("check_runs", []),
    ):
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


def _pull_view(state: dict, number: int) -> dict:
    """The PR the merge reads, with every field `read_pr` and `pull_comments` ask for."""
    answer = dict(state.get("pr") or {})
    if not answer or int(answer.get("number", -1)) != int(number):
        answer = next((dict(pr) for pr in state["prs"] if int(pr["number"]) == int(number)), {})
    answer.setdefault("number", int(number))
    answer.setdefault("url", f"https://github.com/{REPO}/pull/{number}")
    answer.setdefault("headRefOid", state.get("head_sha", ""))
    answer.setdefault("headRefName", "plan/epic-3")
    answer.setdefault("baseRefName", "staging")
    answer.setdefault("state", "OPEN")
    answer.setdefault("mergedAt", None)
    answer["comments"] = state["comments"].get(str(number), [])
    return answer


def _answer(state: dict, arguments: list[str], body: str) -> str | None:
    command, rest = arguments[0], arguments[1:]
    if command == "label":
        state["labels"].append(rest[0])
        return None
    if command == "pr" and rest[0] == "list":
        if "--head" in rest:
            head = flag(rest, "--head")
            return json.dumps([pr for pr in state["prs"] if pr["head"] == head])
        return json.dumps(state["pulls"])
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
    if command == "pr" and rest[0] == "view":
        return json.dumps(_pull_view(state, int(rest[1])))
    if command == "pr" and rest[0] == "merge":
        state["merges"].append({"number": int(rest[1]), "argv": rest})
        answer = _pull_view(state, int(rest[1]))
        if "--match-head-commit" in rest:
            answer["headRefOid"] = flag(rest, "--match-head-commit")
        answer["state"] = "MERGED"
        answer["mergedAt"] = now()
        state["pr"] = {key: value for key, value in answer.items() if key != "comments"}
        state["pulls"] = [pull for pull in state["pulls"] if int(pull["number"]) != int(rest[1])]
        return None
    if command == "issue" and rest[0] == "list":
        return json.dumps(
            [
                {"number": issue["number"], "url": issue["url"], "body": issue["body"]}
                for issue in state["issues"]
            ]
        )
    if command == "issue" and rest[0] == "view":
        return json.dumps({"comments": state["comments"].get(str(rest[1]), [])})
    if command == "issue" and rest[0] == "comment":
        comment_id = state.get("next_comment", 3001)
        state["next_comment"] = comment_id + 1
        url = f"https://github.com/{REPO}/pull/{rest[1]}#issuecomment-{comment_id}"
        state["comments"].setdefault(str(rest[1]), []).append(
            {
                "id": comment_id,
                "url": url,
                "body": body,
                "author": {"login": "celestia-factory[bot]"},
                "createdAt": now(),
            }
        )
        return url
    if command == "api" and rest[0].endswith("/check-runs") and "--method" in rest:
        state["check_runs"].append(json.loads(body) if body.strip() else {})
        return json.dumps({"id": len(state["check_runs"])})
    if command == "api" and rest[0].endswith("/check-runs"):
        return json.dumps({"check_runs": []})
    if command == "api" and rest[0].endswith("/comments"):
        return json.dumps(state["reviews"])
    sys.stderr.write(f"fake gh: unsupported command {arguments}\n")
    return None


if __name__ == "__main__":
    sys.exit(main())
