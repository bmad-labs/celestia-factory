#!/usr/bin/env python3
"""Remove inbox items that point at a message no Channel holds.

A UAT case that deletes a Channel file leaves the items that named its messages behind; the next
session then reads an item whose `ref` answers `CF102` and starts a conversation about nothing. This
prunes only `inbox.item` records with `item: message` whose `ref` is not a live `channel.message` id.

Usage: prune-orphan-items.py <factory-state-root>   # the folder that holds channels/, agents/, labs/
"""

import json
import sys
from pathlib import Path


def message_ids(root: Path) -> set[str]:
    paths = list((root / "channels").glob("*.jsonl"))
    paths += list((root / "labs").glob("*/channels/*.jsonl"))
    found: set[str] = set()
    for path in paths:
        for line in path.read_text().splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if record.get("kind") == "channel.message":
                found.add(record["id"])
    return found


def prune(root: Path) -> int:
    live = message_ids(root)
    removed = 0
    paths = list((root / "agents").glob("*/inbox.jsonl"))
    paths += list((root / "labs").glob("*/agents/*/inbox.jsonl"))
    for path in paths:
        kept: list[str] = []
        for line in path.read_text().splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                kept.append(line)
                continue
            orphan = (
                record.get("kind") == "inbox.item"
                and record.get("item") == "message"
                and record.get("ref") not in live
            )
            if orphan:
                removed += 1
            else:
                kept.append(line)
        path.write_text("\n".join(kept) + ("\n" if kept else ""))
    return removed


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: prune-orphan-items.py <factory-state-root>", file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    if not root.is_dir():
        print(f"no such factory state root: {root}", file=sys.stderr)
        return 2
    print(f"orphan-items-removed={prune(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
