"""A stand-in `gh` for the Story 3.7 UAT: a tiny GitHub with a Projects v2 board.

Every call appends one JSON line to `$UAT_GH_LOG` (argv, stdin, `GH_TOKEN`, `GH_CONFIG_DIR`, and the
time), so a case can prove what the runner sent. `$UAT_GH_STATE` holds the pull requests, issues and
comments; `$UAT_BOARD_STATE` holds the project, its fields and its items, so a second call sees the
field, the issue and the item the first one made. GitHub is never called, no real token is used.

Adapted from tests/uat/run/2026-11-02-09/fake-gh.py (Story 3.5) with the five `project` calls Story 3.6
adds, and `item-edit`'s `--single-select-option-id`, the flag a `SINGLE_SELECT` field takes (Story 4.2).
Story 5.3 adds the review calls: `pulls/<n>/reviews` on `POST` and on `--paginate`, and a seeded
`commits/<sha>/check-runs` answer from `$UAT_GH_STATE`'s `checks` map, because the verdict's `CF304` gate
reads CI at the SHA. A scripted `failures` entry can answer the first review `POST` with `HTTP 422`.
A Proposal adds `pulls/<n>/files`, `issue edit` and a merge into `main`; its PR is an entry of `pulls` with its
`headRefOid`.
A question about a PR adds three calls: `pr edit` keeps the PR's labels and assignees in `pr_labels` and
`pr_assignees`, `PATCH issues/comments/<id>` edits one comment, and `issue view` answers the state too.
`pr list --head` keeps GitHub's `--state`: a merged PR is one the stand-in merged. A case that sets
`"list_created": true` in `$UAT_GH_STATE` also gets each PR that `pr create` made in the open list and in `pr view`,
with the head its branch has now.
A review comment that gets settled adds `api graphql`: the two reads of a PR's threads and comments, and the two
mutations, which keep the settled node ids in `settled`.
When `$UAT_BOARD_STATE` names `"app_can_write": false`, every `project` call is refused while
`GH_TOKEN` is not `uat-board-pat`, with GitHub's own 403 message, as TC-3.6-02 asks.
"""

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime

STATE = os.environ["UAT_GH_STATE"]
BOARD = os.environ["UAT_BOARD_STATE"]
LOG = os.environ["UAT_GH_LOG"]
REPO = "acme/uat37"
BOARD_PAT = "uat-board-pat"
REFUSAL = "HTTP 403: Resource not accessible by integration"


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save(path: str, document: dict) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2)


def flag(arguments: list[str], name: str) -> str:
    return arguments[arguments.index(name) + 1]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def main() -> int:
    arguments = sys.argv[1:]
    body = "" if sys.stdin.isatty() else sys.stdin.read()
    state = load(STATE)
    for key, value in (
        ("prs", []),
        ("issues", []),
        ("comments", {}),
        ("reviews", []),
        ("labels", []),
        ("pulls", []),
        ("merges", []),
        ("check_runs", []),
        ("checks", {}),
        ("commit_pulls", {}),
        ("pr_labels", {}),
        ("pr_assignees", {}),
        ("merged_pulls", {}),
        ("settled", []),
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
            save(STATE, state)
            if failure.get("sleep"):
                time.sleep(failure["sleep"])
            sys.stderr.write(failure.get("message", "HTTP 500: fake failure") + "\n")
            return failure.get("status", 1)

    board = load(BOARD)
    if (
        arguments[0] == "project"
        and not board.get("app_can_write", True)
        and os.environ.get("GH_TOKEN") != BOARD_PAT
    ):
        sys.stderr.write(REFUSAL + "\n")
        return 1

    answer = _answer(state, board, arguments, body)
    save(STATE, state)
    save(BOARD, board)
    if answer is not None:
        print(answer)
    return 0


def _pull_view(state: dict, number: int) -> dict:
    """The PR the merge reads, with every field `read_pr`, `pull_comments` and `pull_reviews` ask for."""
    answer = dict(state.get("pr") or {})
    if not answer or int(answer.get("number", -1)) != int(number):
        answer = next((dict(pr) for pr in state["prs"] if int(pr["number"]) == int(number)), {})
    if not answer:
        listed = next((pr for pr in state["pulls"] if int(pr["number"]) == int(number)), {})
        answer = {**listed, **state["merged_pulls"].get(str(number), {})}
    if state.get("list_created") and "head" in answer:
        answer = _created(answer)
    answer.setdefault("number", int(number))
    answer.setdefault("url", f"https://github.com/{REPO}/pull/{number}")
    # `gh pr view --json title` always answers a title, so the stand-in must too; a seed that omits it is
    # not a faithful PR and the grade's `CF502` would blame the stand-in's shape.
    answer.setdefault("title", f"PR {number}")
    answer.setdefault("headRefOid", state.get("head_sha", ""))
    answer.setdefault("headRefName", "plan/epic-3")
    answer.setdefault("baseRefName", "staging")
    answer.setdefault("state", "OPEN")
    answer.setdefault("mergedAt", None)
    answer.setdefault("author", {"login": "app/celestia-factory", "is_bot": True})
    answer["labels"] = [{"name": name} for name in state["pr_labels"].get(str(number), [])]
    answer["comments"] = state["comments"].get(str(number), [])
    # `gh pr view --json reviews` names a review by node id, its author, its state and its time; a posted
    # review keeps the REST shape, so the two are mapped here.
    answer["reviews"] = [
        {
            "id": str(review.get("id", "")),
            "author": review.get("author") or review.get("user") or {},
            "state": review.get("state") or review.get("event") or "",
            "submittedAt": review.get("submittedAt") or review.get("createdAt") or now(),
        }
        for review in state["reviews"]
    ]
    return answer


def _project(number: int, board: dict) -> dict:
    project = board["project"]
    return {
        "id": project["id"],
        "number": int(project.get("number", number)),
        "title": project.get("title", "the board"),
        "url": f"https://github.com/orgs/octocat/projects/{number}",
    }


def _board_answer(board: dict, arguments: list[str], body: str) -> str | None:
    rest = arguments[1:]
    if rest[0] == "view":
        return json.dumps(_project(int(rest[1]), board))
    if rest[0] == "field-list":
        return json.dumps({"fields": board["fields"]})
    if rest[0] == "field-create":
        name, data_type = flag(rest, "--name"), flag(rest, "--data-type")
        identifier = f"FIELD_{name.upper().replace(' ', '_')}"
        board["fields"].append({"id": identifier, "name": name, "type": data_type, "options": []})
        return json.dumps({"id": identifier})
    if rest[0] == "item-add":
        url = flag(rest, "--url")
        identifier = f"ITEM_{len(board['items']) + 1}"
        board["items"].append({"id": identifier, "url": url, "fields": {}})
        return json.dumps({"id": identifier})
    if rest[0] == "item-edit":
        item = next(entry for entry in board["items"] if entry["id"] == flag(rest, "--id"))
        field_id = flag(rest, "--field-id")
        if "--number" in rest:
            item["fields"][field_id] = int(flag(rest, "--number"))
        elif "--single-select-option-id" in rest:
            # A board stores a single-select field as the chosen option's id, the value `gh project
            # item-edit --single-select-option-id` sends (04-egress-api/github.md:42).
            item["fields"][field_id] = flag(rest, "--single-select-option-id")
        else:
            item["fields"][field_id] = flag(rest, "--text")
        return None
    sys.stderr.write(f"fake gh: unsupported project command {arguments}\n")
    return None


def _answer(state: dict, board: dict, arguments: list[str], body: str) -> str | None:
    command, rest = arguments[0], arguments[1:]
    if command == "project":
        return _board_answer(board, arguments, body)
    if command == "label":
        state["labels"].append(rest[0])
        return None
    if command == "pr" and rest[0] == "list":
        if "--head" in rest:
            return json.dumps(_of_branch(state, flag(rest, "--head"), flag(rest, "--state")))
        return json.dumps([_listed_pull(state, pull) for pull in _open_pulls(state)])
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
    if command == "pr" and rest[0] == "edit":
        return _pr_edit(state, rest)
    if command == "pr" and rest[0] == "merge":
        state["merges"].append({"number": int(rest[1]), "argv": rest})
        answer = _pull_view(state, int(rest[1]))
        if "--match-head-commit" in rest:
            answer["headRefOid"] = flag(rest, "--match-head-commit")
        head, base = answer["headRefOid"], answer["baseRefName"]
        subprocess.run(
            ["git", "--git-dir", os.environ["UAT_ORIGIN"], "update-ref", f"refs/heads/{base}", head],
            check=True,
            capture_output=True,
        )
        answer["state"] = "MERGED"
        answer["mergedAt"] = now()
        merged = {key: value for key, value in answer.items() if key != "comments"}
        if base == "main":
            state["main_sha"] = head
            state["merged_pulls"][str(rest[1])] = merged
        else:
            state["pr"] = merged
        state["pulls"] = [pull for pull in state["pulls"] if int(pull["number"]) != int(rest[1])]
        return None
    if command == "issue" and rest[0] == "list":
        # The watch reads the issues the User filed by `--author`; the factory's own lookup names no
        # author and sees every issue. `title`, `createdAt` and `author` are the fields the user-issue
        # read asks for; a seed that omits them still answers a readable entry.
        author = flag(rest, "--author") if "--author" in rest else None
        return json.dumps(
            [
                {
                    "number": issue["number"],
                    "url": issue["url"],
                    "title": issue.get("title", f"Issue {issue['number']}"),
                    "createdAt": issue.get("createdAt", now()),
                    "author": issue.get("author", {"login": "octocat"}),
                    "body": issue.get("body", ""),
                }
                for issue in state["issues"]
                if author is None or (issue.get("author") or {}).get("login") == author
            ]
        )
    if command == "issue" and rest[0] == "create":
        number = state.get("next_issue", 60)
        state["next_issue"] = number + 1
        url = f"https://github.com/{REPO}/issues/{number}"
        state["issues"].append(
            {
                "number": number,
                "url": url,
                "title": flag(rest, "--title"),
                "body": body,
                "labels": [rest[i + 1] for i, value in enumerate(rest) if value == "--label"],
                # A Release report assigns the User, so a case reads the login the runner sent.
                "assignee": flag(rest, "--assignee") if "--assignee" in rest else None,
            }
        )
        return url
    if command == "issue" and rest[0] == "edit":
        next(issue for issue in state["issues"] if int(issue["number"]) == int(rest[1]))["body"] = body
        return None
    if command == "issue" and rest[0] == "view":
        is_pr = int(rest[1]) == int((state.get("pr") or {}).get("number", -1))
        issue_state = _pull_view(state, int(rest[1]))["state"] if is_pr else "OPEN"
        return json.dumps({"comments": state["comments"].get(str(rest[1]), []), "state": issue_state})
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
    if command == "api" and rest[0] == "graphql":
        return _graphql(state, rest)
    if command == "api" and "/issues/comments/" in rest[0] and flag(rest, "--method") == "PATCH":
        return _comment_edit(state, int(rest[0].split("/")[-1]), json.loads(body)["body"])
    if command == "api" and rest[0] == f"repos/{REPO}/commits/main":
        return json.dumps({"sha": state.get("main_sha", "0" * 40)})
    if command == "api" and "/commits/" in rest[0] and rest[0].endswith("/pulls"):
        # The readiness grade asks which PR a merged commit came from; a seed files it under the SHA.
        sha = rest[0].split("/")[-2]
        return json.dumps(state["commit_pulls"].get(sha, []))
    if command == "api" and rest[0].endswith("/check-runs") and "--method" in rest:
        state["check_runs"].append(json.loads(body) if body.strip() else {})
        return json.dumps({"id": len(state["check_runs"])})
    if command == "api" and rest[0].endswith("/check-runs"):
        sha = rest[0].split("/")[-2]
        return json.dumps({"check_runs": state["checks"].get(sha, [])})
    if command == "api" and rest[0].endswith("/reviews") and "--method" in rest:
        return _review_post(state, rest, body)
    if command == "api" and rest[0].endswith("/replies") and "--method" in rest:
        return _review_reply(state, rest, body)
    if command == "api" and rest[0].endswith("/reviews"):
        return json.dumps(state["reviews"])
    if command == "api" and "/pulls/" in rest[0] and rest[0].endswith("/files"):
        pull = _pull_view(state, int(rest[0].split("/")[-2]))
        return json.dumps(_pull_files(pull["baseRefName"], pull["headRefOid"]))
    if command == "api" and "/pulls/" in rest[0] and rest[0].endswith("/comments"):
        return json.dumps(_review_comments(state, int(rest[0].split("/")[-2])))
    if command == "api" and rest[0].startswith(f"repos/{REPO}/issues/") and rest[0].endswith("/comments"):
        number = rest[0].split("/")[-2]
        return json.dumps(
            [{**entry, "user": entry.get("author", {})} for entry in state["comments"].get(number, [])]
        )
    if command == "api" and rest[0].endswith("/comments"):
        return json.dumps(state["reviews"])
    sys.stderr.write(f"fake gh: unsupported command {arguments}\n")
    return None


def _graphql(state: dict, rest: list[str]) -> str:
    """The reads and the mutations of a review comment's state; `-f` and `-F` give the variables."""
    fields = dict(value.split("=", 1) for value in rest if "=" in value)
    query = fields["query"]
    if query.startswith("mutation"):
        if fields["id"] not in state["settled"]:
            state["settled"].append(fields["id"])
        name, answer = (
            ("resolveReviewThread", {"thread": {"isResolved": True}})
            if "resolveReviewThread" in query
            else ("minimizeComment", {"minimizedComment": {"isMinimized": True}})
        )
        return json.dumps({"data": {name: answer}})
    number = fields["number"]
    written = state["comments"].get(number, [])
    if "reviewThreads" in query:
        connection, nodes = (
            "reviewThreads",
            [
                {
                    "id": f"THREAD_{comment['id']}",
                    "isResolved": f"THREAD_{comment['id']}" in state["settled"],
                    "first": {"nodes": [_graphql_comment(number, {**comment, "author": review["user"]})]},
                    "last": {
                        "nodes": [
                            _graphql_comment(number, entry)
                            for entry in [
                                {**comment, "author": review["user"]},
                                *(reply for reply in written if reply.get("in_reply_to") == comment["id"]),
                            ][-1:]
                        ]
                    },
                }
                for review in state["reviews"]
                if f"/pull/{number}#" in review.get("html_url", "")
                for comment in review.get("comments", [])
            ],
        )
    else:
        connection, nodes = (
            "comments",
            [
                {
                    "id": f"COMMENT_{entry['id']}",
                    "isMinimized": f"COMMENT_{entry['id']}" in state["settled"],
                    **_graphql_comment(number, entry),
                }
                for entry in written
                if "in_reply_to" not in entry
            ],
        )
    page = {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": nodes}
    return json.dumps({"data": {"repository": {"pullRequest": {connection: page}}}})


def _graphql_comment(number: str, entry: dict) -> dict:
    """GraphQL gives the id as a text and names the App without `[bot]`."""
    login = entry["author"]["login"]
    return {
        "fullDatabaseId": str(entry["id"]),
        "url": entry.get("url") or f"https://github.com/{REPO}/pull/{number}#discussion_r{entry['id']}",
        "createdAt": entry.get("createdAt") or now(),
        "body": entry.get("body", ""),
        "author": {
            "login": login.removesuffix("[bot]"),
            "__typename": "Bot" if login.endswith("[bot]") else "User",
        },
    }


def _pull_files(base: str, head: str) -> list[dict]:
    """The changed files of a PR, read from the origin the case pushed the branch to."""
    names = subprocess.run(
        ["git", "--git-dir", os.environ["UAT_ORIGIN"], "diff", "--name-only", f"{base}...{head}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    return [{"filename": name} for name in names]


def _merged_numbers(state: dict) -> set[int]:
    return {int(merge["number"]) for merge in state["merges"]}


def _of_branch(state: dict, head: str, wanted: str) -> list[dict]:
    """The PRs of one branch: the merged ones, or the ones that are not merged."""
    merged = _merged_numbers(state)
    created = [pr for pr in state["prs"] if pr["head"] == head]
    if wanted != "merged":
        return [pr for pr in created if int(pr["number"]) not in merged]
    seeded = [
        {"number": int(number), "url": pull.get("url"), "body": pull.get("body", "")}
        for number, pull in state["merged_pulls"].items()
        if pull.get("headRefName") == head and int(number) not in {int(pr["number"]) for pr in created}
    ]
    found = [*(pr for pr in created if int(pr["number"]) in merged), *seeded]
    return [{**pr, "isCrossRepository": False} for pr in found]


def _created(pr: dict) -> dict:
    """A PR `pr create` made, as GitHub answers it: its branch, its base and the head the branch has now."""
    head = subprocess.run(
        ["git", "--git-dir", os.environ["UAT_ORIGIN"], "rev-parse", f"refs/heads/{pr['head']}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return {**pr, "headRefName": pr["head"], "baseRefName": pr["base"], "headRefOid": head}


def _open_pulls(state: dict) -> list[dict]:
    """The seeded open PRs, and the created ones for a case that asks for them."""
    if not state.get("list_created"):
        return state["pulls"]
    listed = {int(pull["number"]) for pull in state["pulls"]} | _merged_numbers(state)
    return [*state["pulls"], *(_created(pr) for pr in state["prs"] if int(pr["number"]) not in listed)]


def _listed_pull(state: dict, pull: dict) -> dict:
    """One entry of `gh pr list`: a seed names what it needs; labels and assignees follow `gh pr edit`."""
    return {
        "baseRefName": "staging",
        "headRefOid": state.get("head_sha") or "0" * 40,
        "author": {"login": "app/celestia-factory", "is_bot": True},
        "isCrossRepository": False,
        **pull,
        "labels": [{"name": name} for name in state["pr_labels"].get(str(pull["number"]), [])],
        "assignees": [{"login": login} for login in state["pr_assignees"].get(str(pull["number"]), [])],
    }


def _pr_edit(state: dict, rest: list[str]) -> None:
    """The labels and assignees of one PR after `gh pr edit`, one entry per name."""
    for flag_name, key, keep in (
        ("--add-label", "pr_labels", True),
        ("--remove-label", "pr_labels", False),
        ("--add-assignee", "pr_assignees", True),
        ("--remove-assignee", "pr_assignees", False),
    ):
        names = state[key].setdefault(rest[1], [])
        for index, value in enumerate(rest):
            if value != flag_name:
                continue
            name = rest[index + 1]
            if keep and name not in names:
                names.append(name)
            if not keep and name in names:
                names.remove(name)


def _comment_edit(state: dict, comment_id: int, body: str) -> str:
    comment = next(
        entry for comments in state["comments"].values() for entry in comments if entry["id"] == comment_id
    )
    comment["body"] = body
    return json.dumps({"id": comment_id, "html_url": comment["url"]})


def _review_post(state: dict, rest: list[str], body: str) -> str:
    """One `pulls/<n>/reviews` POST: the review and its inline comments are kept for the next lookup."""
    number = int(rest[0].split("/")[-2])
    document = json.loads(body) if body.strip() else {}
    review_id = state.get("next_review", 1000)
    state["next_review"] = review_id + 1
    url = f"https://github.com/{REPO}/pull/{number}#pullrequestreview-{review_id}"
    next_comment = state.get("next_comment", 1001)
    comments = []
    for comment in document.get("comments", []):
        comments.append({**comment, "id": next_comment})
        next_comment += 1
    state["next_comment"] = next_comment
    state["reviews"].append(
        {
            "id": review_id,
            "html_url": url,
            "body": document.get("body", ""),
            "commit_id": document.get("commit_id"),
            "event": document.get("event"),
            "user": {"login": "celestia-factory[bot]"},
            "comments": comments,
        }
    )
    return json.dumps({"id": review_id, "html_url": url})


def _review_reply(state: dict, rest: list[str], body: str) -> str:
    """One `pulls/<n>/comments/<id>/replies` POST: the reply id and URL, kept for the next read."""
    number = int(rest[0].split("/")[-4])
    parent = int(rest[0].split("/")[-2])
    comment_id = state.get("next_comment", 3001)
    state["next_comment"] = comment_id + 1
    url = f"https://github.com/{REPO}/pull/{number}#discussion_r{comment_id}"
    state["comments"].setdefault(str(number), []).append(
        {
            "id": comment_id,
            "url": url,
            "body": json.loads(body).get("body", "") if body.strip() else "",
            "in_reply_to": parent,
            "author": {"login": "celestia-factory[bot]"},
            "createdAt": now(),
        }
    )
    return json.dumps({"id": comment_id, "html_url": url})


def _review_comments(state: dict, review_id: int) -> list[dict]:
    """One review's inline comments, as `pulls/<n>/reviews/<id>/comments` answers them."""
    return [
        {
            "id": comment.get("id"),
            "path": comment.get("path"),
            "line": comment.get("line"),
            "body": comment.get("body", ""),
        }
        for review in state["reviews"]
        if int(review["id"]) == review_id
        for comment in review.get("comments", [])
    ]


if __name__ == "__main__":
    sys.exit(main())
