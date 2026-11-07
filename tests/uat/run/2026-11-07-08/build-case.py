#!/usr/bin/env python3
"""Build one case script from its case file: every fenced bash block verbatim, in file order, with the
prose verify commands spliced after the block they check. Nothing in a block is retyped."""
import pathlib
import re
import sys

CASE = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])
TAG = sys.argv[3]
GUEST_PROJECT = "/Users/admin/celestia-factory"
GUEST_RUN = f"{GUEST_PROJECT}/tests/uat/run/2026-11-07-08"

text = CASE.read_text(encoding="utf-8")
lines = text.splitlines()

fence = re.compile(r"^```bash$")
blocks = []
i = 0
while i < len(lines):
    if fence.match(lines[i]):
        body = []
        j = i + 1
        while j < len(lines) and not lines[j].startswith("```"):
            body.append(lines[j])
            j += 1
        blocks.append((i + 2, body))
        i = j + 1
    else:
        i += 1

if len(blocks) != 4:
    sys.exit(f"expected 4 bash blocks, found {len(blocks)}")

PAIR = re.compile(r"`([^`]+)`\s*prints\s*`([^`]+)`")

out = f"""#!/bin/bash
# Generated from {CASE.name}; blocks verbatim.
export PROJECT_ROOT={GUEST_PROJECT}
export RUN_DIR={GUEST_RUN}
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

snap() {{
  local tag="$1"
  local dir="$RUN_DIR/evidence/$tag"
  mkdir -p "$dir/meter" "$dir/runs" "$dir/agents" "$dir/registry"
  cp "$FACTORY/runs/7-1/cost.jsonl" "$dir/runs/cost.jsonl" 2>/dev/null
  cp "$FACTORY/runs/7-1/state.jsonl" "$dir/runs/state.jsonl" 2>/dev/null
  cp "$FACTORY/runs/7-1/grades.jsonl" "$dir/runs/grades.jsonl" 2>/dev/null
  cp "$FACTORY/budget.json" "$dir/budget.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/health.json" "$dir/registry/health.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/sessions.json" "$dir/registry/sessions.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/write-journal.txt" "$dir/registry/write-journal.txt" 2>/dev/null
  cp "$FACTORY_HOME"/meter/*.json "$dir/meter/" 2>/dev/null
  cp "$FACTORY/labs/lab-1/agents/lab-1-dev/sessions.jsonl" "$dir/agents/lab-1-dev.jsonl" 2>/dev/null
  cp "$FACTORY/labs/lab-1/agents/lab-1-validator/sessions.jsonl" "$dir/agents/lab-1-validator.jsonl" 2>/dev/null
  cp "$FACTORY/agents/review-lead/sessions.jsonl" "$dir/agents/review-lead.jsonl" 2>/dev/null
  cp "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" "$dir/plan.yaml" 2>/dev/null
  echo "snap $tag"
}}

"""


def verify_lines(commands):
    body = []
    for number, caption, command, expected in commands:
        plain = caption.replace("`", "").replace("$", "")
        body.append(f'echo "--- verify case line {number}: {plain}"')
        body.append(f'_out=$( {command} 2>&1 )')
        body.append("_rc=$?")
        body.append('echo "  out: $_out"')
        body.append('echo "  rc: $_rc"')
        body.append(
            f'if [ "$_out" = "{expected}" ]; then echo "VERIFY {number} PASS expected={expected}"; '
            f'else echo "VERIFY {number} FAIL expected={expected} observed=$_out rc=$_rc"; fi'
        )
        body.append("")
    return body


for index, (start, body) in enumerate(blocks):
    out += f"echo '===== block {index + 1} (case line {start}) ====='\n"
    out += "\n".join(body) + "\n"
    if index == 3:
        break
    # The Then/And lines that follow this block, in file order.
    cursor = start + len(body) - 1  # 0-based index of the closing fence line
    cursor += 1
    while cursor < len(lines) and (not lines[cursor].strip() or lines[cursor].startswith(("**Then**", "**And**"))):
        cursor += 1
    commands = []
    for number in range(start + len(body), cursor):
        line = lines[number]
        for command, expected in PAIR.findall(line):
            commands.append((number + 1, line.split("(verify:")[0].strip("* ")[:60], command, expected))
    out += "\n".join(verify_lines(commands))
    out += f'snap {TAG}-after-{index + 1}\n\n'

OUT.write_text(out, encoding="utf-8")
OUT.chmod(0o755)
print(f"wrote {OUT} ({len(out.splitlines())} lines)")
