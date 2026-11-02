"""Print the facts each part of TC-3.6-01 asserts, read from the product's stored state and the gh log."""

import json


def load(name):
    with open(name, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def board(name):
    with open(name, encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    issues, items = load("tc-3601-issues.jsonl"), load("tc-3601-items.jsonl")
    edits, created = load("tc-3601-fields.jsonl"), load("tc-3601-created.jsonl")
    first, second = board("tc-3601-board.json"), board("tc-3601-board-after-2.json")
    third = board("tc-3601-board-after-3.json")
    merge, merge2, merge3 = (
        board("tc-3601-merge.json"),
        board("tc-3601-merge-again.json"),
        board("tc-3601-merge-3.json"),
    )
    with open("tc-3601-requests.jsonl", encoding="utf-8") as handle:
        done = [json.loads(line) for line in handle if '"request.done"' in line][-1]
    first_project = next(c for c in load("gh-calls.jsonl") if c["argv"][:1] == ["project"])

    print("PART 1")
    print(" merge:", merge["data"]["state"], "|", merge["data"].get("outcome"))
    print(" request.done:", done["time"], "| first project call epoch:", first_project["time"])
    print(" issue creates:", len(issues), [e["argv"][e["argv"].index("--title") + 1] for e in issues])
    print(" labels:", [e["argv"][e["argv"].index("--label") + 1] for e in issues])
    print(" order in body:", [e["stdin"].split("Order: ")[1].split("\n")[0] for e in issues])
    print(" item-adds:", [(e["argv"][1], e["argv"][2], e["argv"][3]) for e in items])
    print(
        " field-creates:",
        [
            (e["argv"][e["argv"].index("--name") + 1], e["argv"][e["argv"].index("--data-type") + 1])
            for e in created
        ],
    )
    print(
        " text edits:",
        [
            (e["argv"][e["argv"].index("--id") + 1], e["argv"][e["argv"].index("--text") + 1])
            for e in edits
            if "--text" in e["argv"]
        ],
    )
    print(
        " number edits:",
        [
            (e["argv"][e["argv"].index("--id") + 1], e["argv"][e["argv"].index("--number") + 1])
            for e in edits
            if "--number" in e["argv"]
        ],
    )
    print(" single-select edits:", [e["argv"] for e in edits if "--single-select-option-id" in e["argv"]])
    print(" board keys:", sorted(first))
    print(
        " board:",
        {
            k: first[k]
            for k in (
                "owner",
                "project_number",
                "project_id",
                "status_field_id",
                "status_options",
                "epic_field_id",
                "order_field_id",
                "synced_at",
            )
        },
    )
    print(" board items:", first["items"])
    with open("tc-3601-tree.txt", encoding="utf-8") as handle:
        print(" staging tree porcelain bytes:", len(handle.read()))

    print("PART 2")
    print(" merge:", merge2["data"]["state"], "|", merge2["data"].get("outcome"))
    with open("tc-3601-counts-2.txt", encoding="utf-8") as handle:
        print(" counts:", handle.read().strip().replace("\n", " | "))
    print(" board items:", second["items"])

    print("PART 3")
    print(" merge:", merge3["data"]["state"], "|", merge3["data"].get("outcome"))
    with open("tc-3601-counts-3.txt", encoding="utf-8") as handle:
        print(" counts:", handle.read().strip().replace("\n", " | "))
    with open("tc-3601-last-issue.jsonl", encoding="utf-8") as handle:
        last_issue = [json.loads(line) for line in handle][-1]
    print(" last issue create:", last_issue["argv"][last_issue["argv"].index("--title") + 1])
    print(" board items once the sync of PR 53 finished:", third["items"], "synced_at", third["synced_at"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
