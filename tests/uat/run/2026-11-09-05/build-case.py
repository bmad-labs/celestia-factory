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
GUEST_RUN = f"{GUEST_PROJECT}/tests/uat/run/2026-11-09-05"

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

if not blocks:
    sys.exit("no bash blocks found")

PAIR = re.compile(r"`([^`]+)`\s*prints\s*`([^`]+)`")
# A verify that compares one count with another count, not with a literal.
ONE_MORE = re.compile(r"`([^`]+)`\s*prints one more than `([^`]+)`")

out = f"""#!/bin/bash
# Generated from {CASE.name}; blocks verbatim.
export PROJECT_ROOT={GUEST_PROJECT}
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export RUN_DIR={GUEST_RUN}
export HARNESS={GUEST_PROJECT}/tests/uat/harness/story-3-7
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

"""


def verify_lines(commands):
    body = []
    for number, caption, command, expected, one_more in commands:
        plain = caption.replace("`", "").replace("$", "")
        body.append(f'echo "--- verify case line {number}: {plain}"')
        body.append(f'_out=$( {command} 2>&1 )')
        body.append("_rc=$?")
        body.append('echo "  out: $_out"')
        body.append('echo "  rc: $_rc"')
        if one_more:
            body.append(f'_want=$(( $( {one_more} ) + 1 ))')
            body.append(
                f'if [ "$_out" = "$_want" ]; then echo "VERIFY {number} PASS expected=one-more-than-baseline'
                f' want=$_want"; else echo "VERIFY {number} FAIL expected=one-more-than-baseline want=$_want'
                f' observed=$_out rc=$_rc"; fi'
            )
        else:
            body.append(
                f'if [ "$_out" = "{expected}" ]; then echo "VERIFY {number} PASS expected={expected}"; '
                f'else echo "VERIFY {number} FAIL expected={expected} observed=$_out rc=$_rc"; fi'
            )
        body.append("")
    return body


for index, (start, body) in enumerate(blocks):
    out += f"echo '===== block {index + 1} (case line {start}) ====='\n"
    out += "\n".join(body) + "\n"
    if index == len(blocks) - 1:
        break
    cursor = start + len(body) - 1
    cursor += 1
    while cursor < len(lines) and (not lines[cursor].strip() or lines[cursor].startswith(("**Then**", "**And**"))):
        cursor += 1
    commands = []
    for number in range(start + len(body), cursor):
        line = lines[number]
        for command, expected in PAIR.findall(line):
            commands.append((number + 1, line.split("(verify:")[0].strip("* ")[:60], command, expected, None))
        for command, baseline in ONE_MORE.findall(line):
            commands.append((number + 1, line.split("(verify:")[0].strip("* ")[:60], command, None, baseline))
    out += "\n".join(verify_lines(commands))
    out += "\n"

OUT.write_text(out, encoding="utf-8")
OUT.chmod(0o755)
print(f"wrote {OUT} ({len(out.splitlines())} lines)")
