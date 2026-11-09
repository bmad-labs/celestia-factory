#!/usr/bin/env python3
"""Find the gate/state commit whose PO inbox still names the two case messages, and dump it."""
import json
import subprocess
import sys
from pathlib import Path

state = Path(sys.argv[1])
refs = {"01a1c116-760d-71be-b681-66949bf23496", "01a1c116-e2ad-761e-83a2-6d533143142c"}
for commit in subprocess.run(
    ["git", "-C", str(state), "log", "--format=%h", "-6"], capture_output=True, text=True
).stdout.split():
    blob = subprocess.run(
        ["git", "-C", str(state), "show", f"{commit}:.factory/agents/po/inbox.jsonl"],
        capture_output=True,
        text=True,
    ).stdout
    rows = [json.loads(line) for line in blob.splitlines() if line.strip()]
    hits = [row for row in rows if row.get("ref") in refs]
    print(commit, "lines", len(rows), "our-items", [(r["time"], r["id"], r["item"]) for r in hits])
