"""Seed the scratch `.factory/` tree of run 2026-11-01-10 with one long Agent Memory.

`celestia memory list` has no page field, so the only bound on a long Memory is the 25,000-token cap.
The 200 notes below are written the way `celestia memory add` writes one, and are each about 3,000
characters, so the cap must cut the page.
"""

import json
import os
from pathlib import Path

ROOT = Path(os.environ["FACTORY_HOME"]) / "gate/state/.factory"
AGENT = "operations-director"


def line(number: int, **fields) -> str:
    return json.dumps(
        {
            "id": f"0199a6f0-{number:04d}-7000-8000-{number:012d}",
            "time": f"2026-11-02T09:{number % 60:02d}:{number // 60:02d}Z",
            "agent": AGENT,
            "kind": "memory.added",
            "request_id": f"{AGENT}:memory:{number:04d}",
            **fields,
        }
    )


path = ROOT / f"agents/{AGENT}/memory/entries.jsonl"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(
    "\n".join(
        line(
            number,
            topic=f"long note {number:03d}",
            text=f"{number:03d} " + "x" * 3000,
        )
        for number in range(1, 201)
    )
    + "\n"
)
print("seeded", sum(1 for _ in path.read_text().splitlines()), "notes in", path)
