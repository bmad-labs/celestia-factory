"""Print the third part's own race: what the case read, and what the same sync wrote a second later."""

import json
from datetime import UTC, datetime


def utc(moment: float) -> str:
    return datetime.fromtimestamp(moment, UTC).strftime("%H:%M:%S.%f")[:-3]


def main() -> int:
    with open("gh-calls.jsonl", encoding="utf-8") as handle:
        calls = [json.loads(line) for line in handle]

    def show(predicate, label: str) -> None:
        print(label)
        for call in calls:
            if predicate(call):
                print("  ", utc(call["time"]), " ".join(call["argv"][:3]))

    show(
        lambda call: call["argv"][:2] == ["issue", "create"] and "3-7" in " ".join(call["argv"]),
        "the third part's issue create",
    )
    show(
        lambda call: call["argv"][:2] == ["project", "item-add"] and "/issues/63" in " ".join(call["argv"]),
        "the item-add for that issue",
    )
    show(
        lambda call: call["argv"][:2] == ["project", "item-edit"] and "ITEM_4" in " ".join(call["argv"]),
        "the two field writes for ITEM_4",
    )
    with open("tc-3601-board-after-3.json", encoding="utf-8") as handle:
        read = json.load(handle)
    with open("tc-3601-board-after-3-final.json", encoding="utf-8") as handle:
        after = json.load(handle)
    print("board.json as the case copied it:", len(read["items"]), "items, synced_at", read["synced_at"])
    print(
        "board.json once the same sync finished:", len(after["items"]), "items, synced_at", after["synced_at"]
    )
    print(
        "board.json items once finished:", [(i["story_id"], i["issue"], i["item_id"]) for i in after["items"]]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
