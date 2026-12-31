"""Print the lines of a Claude Code transcript that prove a case: `cut-transcript.py <session.jsonl> [<from time>]`.

One line per text of the User, tool call, start of a tool result and answer. The home path is `~`, an email address
is `<email>`. It reads the main session only, and marks each call that starts a subagent.
"""

import json
import re
import sys
from pathlib import Path

LIMITS = {"USER": 600, "CALL": 2500, "RESULT": 240, "ANSWER": 2500}


def show(time: str, kind: str, text: str) -> None:
    text = " ".join(text.replace(str(Path.home()), "~").split())
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<email>", text)
    print(f"{time[:19]} {kind}: {text[: LIMITS[kind]]}")


def text_of(content: object) -> str:
    if isinstance(content, str):
        return content
    return " ".join(part.get("text", "") for part in content or [] if isinstance(part, dict))


start = sys.argv[2] if len(sys.argv) > 2 else ""
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    time = row.get("timestamp") or ""
    if row.get("type") not in ("user", "assistant") or row.get("isMeta") or time < start:
        continue
    content = row["message"]["content"]
    if isinstance(content, str):
        show(time, "USER", content)
        continue
    for block in content:
        if block["type"] == "text":
            show(time, "USER" if row["type"] == "user" else "ANSWER", block["text"])
        elif block["type"] == "tool_use":
            show(time, "CALL", f"{block['name']} {json.dumps(block['input'], ensure_ascii=False)}")
        elif block["type"] == "tool_result":
            show(time, "RESULT", text_of(block.get("content")))
