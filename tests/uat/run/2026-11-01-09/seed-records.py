"""Seed the scratch `.factory/` tree of run 2026-11-01-09 with the records Story 2.3 reads.

The runner is the only writer in production; no `celestia` command writes a Diary, a Help Request or a
Handover Note before Stories 2.2–2.4, so this script writes the same JSONL lines those commands will.
Every line is a valid record of `designs/02-factory-records/`.
"""

import json
import os
from pathlib import Path

ROOT = Path(os.environ["FACTORY_HOME"]) / "gate/state/.factory"


def line(number: int, kind: str, request_id: str, agent: str, moment: str | None = None, **fields) -> str:
    return json.dumps(
        {
            "id": f"0199a6f0-{number:04d}-7000-8000-{number:012d}",
            "time": moment or f"2026-11-02T09:{number:02d}:00Z",
            "agent": agent,
            "kind": kind,
            "request_id": request_id,
            **fields,
        }
    )


def write(path: str, lines: list[str]) -> None:
    file_path = ROOT / path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text("\n".join(lines) + "\n")


write(
    "agents/po/diary/entries.jsonl",
    [
        line(i, "diary.journal", f"po:diary:{i:04d}", "po", text=f"Story 1-{i}: planned the login form.")
        for i in range(1, 4)
    ],
)
write(
    "agents/operations-director/diary/entries.jsonl",
    [
        line(
            100 + i,
            "diary.journal",
            f"operations-director:diary:{i:04d}",
            "operations-director",
            text=f"{i:03d} " + "x" * 3000,
        )
        for i in range(1, 201)
    ],
)
write(
    "help/requests.jsonl",
    [
        line(i, "help.opened", f"po:help:{i:04d}", "po", question=f"seed user question {i}", step="lab")
        for i in range(1, 3)
    ],
)
write(
    "archive/help/requests/20261101T000000000000Z.jsonl",
    [
        line(
            9,
            "help.opened",
            "po:help:0009",
            "po",
            moment="2026-11-01T08:00:00Z",
            question="seed user from the archive",
            step="higher",
        )
    ],
)
write(
    "labs/lab-1/agents/lab-1-dev/handover/notes.jsonl",
    [
        line(
            10,
            "handover.written",
            "lab-1-dev:handover:0001",
            "lab-1-dev",
            scope="story",
            text="Story 1-2: the counter goes in the auth service.",
        )
    ],
)
write(
    "channels/general.jsonl",
    [line(11, "channel.message", "po:channel:0011", "po", channel="general", text="seed user in general")],
)
(ROOT / "budget.json").write_text('{"day": "2026-11-02", "spent_usd": 31.4, "budget_usd": 80}')
(ROOT / "wiki").mkdir(parents=True, exist_ok=True)
(ROOT / "wiki/decisions.md").write_text(
    "# Decisions\n\nThe Factory keeps one Decision Record per User answer.\n"
)
print("seeded", ROOT)
