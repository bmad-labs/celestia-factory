"""Build a runnable bash script from one UAT case: its fenced bash blocks in file order, then every
`(verify: ...)` command in the same order, verbatim. A backtick inside a single-quoted grep pattern is
part of the command, so the verify body is split on ` prints ` (never inside a command) instead of on
backticks."""

import re
import sys
from pathlib import Path

case = Path(sys.argv[1])
run_dir = sys.argv[2]
text = case.read_text(encoding="utf-8")

out = [
    "#!/bin/bash",
    f"# {case.name}: its fenced bash blocks and every verify command, in file order, verbatim.",
    "export PROJECT_ROOT=/Users/admin/celestia-factory",
    f"export RUN_DIR={run_dir}",
    'mkdir -p "$RUN_DIR/evidence"',
    "",
]
in_block = False
block = []
step = 0
body_started = False

for number, line in enumerate(text.splitlines(), 1):
    if line.startswith("### "):
        body_started = True
    if line.startswith("```bash"):
        in_block = True
        block = []
        out.append(f"# --- line {number}: case bash block")
        continue
    if in_block:
        if line.startswith("```"):
            in_block = False
            out.extend(block)
            out.append('echo "block_exit=$?"')
            out.append("")
            continue
        block.append(line)
        continue
    if not body_started or "(verify: " not in line:
        continue
    body = line.split("(verify: ", 1)[1]
    if body.endswith(")"):
        body = body[:-1]
    parts = body.split(" prints ")
    commands = [parts[0].strip().strip("`")]
    for part in parts[1:]:
        if " and `" in part:
            commands.append(part.split(" and `", 1)[1].strip().strip("`"))
    step += 1
    out.append(f"# --- line {number}: verify {step}")
    out.append(f'echo "--- verify {step}, case line {number}"')
    out.append("set -x")
    for command in commands:
        out.append(command)
        out.append('echo "verify_exit=$?"')
    out.append("set +x")
    out.append("")

Path(sys.argv[3]).write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote {sys.argv[3]} ({len(out)} lines)")
