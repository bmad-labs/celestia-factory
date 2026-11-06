"""Build a runnable bash script from one UAT case: its fenced bash blocks in file order, and every
`(verify: ...)` command that follows them, in the same order."""

import re
import sys
from pathlib import Path

case = Path(sys.argv[1])
run_dir = sys.argv[2]
text = case.read_text(encoding="utf-8")

lines = text.splitlines()
out = [
    "#!/bin/bash",
    f"# {case.name}, blocks and verify commands in file order, verbatim.",
    "export PROJECT_ROOT=/Users/admin/celestia-factory",
    f"export RUN_DIR={run_dir}",
    'mkdir -p "$RUN_DIR/evidence"',
    "",
]
in_block = False
block = []
step = 0
body_started = False
for number, line in enumerate(lines, 1):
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
            out.append("")
            out.append('echo "block_exit=$?"')
            continue
        block.append(line)
        continue
    for verify in re.finditer(r"\(verify: (.+)\)\s*$", line):
        if not body_started:
            continue
        step += 1
        body = verify.group(1)
        commands = [found for found in re.findall(r"`([^`]*)`", body)
                    if "<" not in found and "…" not in found and found != "0"
                    and (found.startswith(("git ", "celestia ", "test ", "python3 ", "grep ", "cat "))
                         or "$" in found)]
        out.append(f"# --- line {number}: verify {step}")
        for command in commands:
            out.append(f'echo "VERIFY: {command}"')
            out.append(command)
            out.append('echo "verify_exit=$?"')
        out.append("")

Path(sys.argv[3]).write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote {sys.argv[3]} ({len(out)} lines)")
