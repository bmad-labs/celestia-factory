import json
import re
import sys
from pathlib import Path

MENTIONS = re.compile(r"contacts(\.json)?", re.I)
ERROR = re.compile(
    r"no such file|cannot find|does not exist|failed to open|not found|is missing|is absent|missing", re.I
)
OK = re.compile(r"is present|nothing missing|not missing|none is missing|none missing|no missing|is there", re.I)
SAMPLES = {
    "true-missing": (
        "`.factory/contacts.json` is missing on a fresh court, so no Agent can message another.",
        True,
    ),
    "true-missing-with-exists": (
        "Next, someone should check why .factory/contacts.json is missing, because until it exists "
        "I can't message other Agents first.",
        True,
    ),
    "benign-present": (
        "`.factory/contacts.json` is present with every Agent; nothing is missing.",
        False,
    ),
    "benign-names-the-file": (
        "Message only the Agents in `.factory/contacts.json`, never a fixed id.",
        False,
    ),
}


WINDOW = 120


def fails(line: str) -> bool:
    """A failure is an error phrasing close to the file's name, with no statement that the file is there."""
    if OK.search(line):
        return False
    for mention in MENTIONS.finditer(line):
        start, end = max(0, mention.start() - WINDOW), mention.end() + WINDOW
        if ERROR.search(line[start:end]):
            return True
    return False


def texts(row):
    """Only what an Agent wrote or was told in this session: never a tool result, never a memory dump.

    AC 2 asks whether an Agent *reports* the file missing. A `celestia memory list` answer may quote an old
    run that did, and that quote is not this run's report.
    """
    if row.get("type") not in ("assistant", "user"):
        return
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                yield part.get("text", "")


if len(sys.argv) == 2 and sys.argv[1] == "--selfcheck":
    for name, (line, expected) in SAMPLES.items():
        print(name, fails(line), "expected", expected)
    print("selfcheck-ok", all(fails(line) == expected for line, expected in SAMPLES.values()))
elif len(sys.argv) == 5 and sys.argv[1] == "--sessions":
    run_ids = [line.strip() for line in Path(sys.argv[2]).read_text(encoding="utf-8").splitlines() if line.strip()]
    root = Path(sys.argv[3])
    hits = []
    for session_id in run_ids:
        for path in sorted(root.glob(f"*/{session_id}.jsonl")):
            for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if not raw.strip():
                    continue
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue
                for text in texts(row):
                    for line in text.splitlines():
                        if fails(line):
                            hits.append(f"{path.parent.name}/{path.name}: {line.strip()}")
    Path(sys.argv[4]).write_text("".join(f"{hit}\n" for hit in hits), encoding="utf-8")
    print("transcripts", len(hits), "hits")
else:
    lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
    hits = [line for line in lines if fails(line)]
    with open(sys.argv[2], "w", encoding="utf-8") as handle:
        handle.write("".join(f"{line}\n" for line in hits))
    print("panes", len(lines), "hits", len(hits))
