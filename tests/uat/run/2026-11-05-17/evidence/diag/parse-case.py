"""Turn a UAT case's bash blocks and inline `verify:` commands into one runnable shell script.

The case must stay in one shell (`SESSION_PID=$$`), so every block and every verify lands in a single
`bash` process, in the order the case reads.
"""

import re
import sys
from pathlib import Path

CASE = Path(sys.argv[1])
RUN_DIR = sys.argv[2]
CASE_ID = sys.argv[3]

text = CASE.read_text(encoding="utf-8")
lines = text.splitlines()
start = next(i for i, line in enumerate(lines) if line.startswith("### TC-"))
lines = lines[start:]


parts: list[str] = []
in_fence = False
fence: list[str] = []
fence_lang = ""
verify_index = 0
blocks = [0]


def flush_fence() -> None:
    global fence, fence_lang
    if not fence:
        return
    body = "\n".join(fence)
    blocks[0] += 1
    parts.append(f'echo "===== BLOCK {blocks[0]} ====="')
    parts.append(body)
    parts.append("")
    fence = []


for line in lines:
    stripped = line.strip()
    if stripped.startswith("```"):
        if in_fence:
            flush_fence()
            in_fence = False
            fence_lang = ""
            continue
        in_fence = True
        fence_lang = stripped[3:]
        continue
    if in_fence:
        if fence_lang == "bash":
            fence.append(line)
        continue
    if "verify:" in line:
        tail = line.split("verify:", 1)[1]
        spans = re.findall(r"`([^`]*)`", tail)
        for position in range(0, len(spans) - 1, 2):
            command, expected = spans[position], spans[position + 1]
            verify_index += 1
            identifier = f"v{verify_index}"
            parts.append(f'echo "===== VERIFY {identifier} expected=[{expected}] ====="')
            parts.append(f"{identifier}_out=$({command} 2>&1)")
            parts.append(f"{identifier}_rc=$?")
            parts.append(f'printf "%s\\n" "${identifier}_out"')
            parts.append(
                f'if [ "${identifier}_out" = "{expected}" ]; then '
                f'echo "VERDICT PASS {identifier}"; else '
                f'echo "VERDICT FAIL {identifier} expected=[{expected}] observed=[${identifier}_out] '
                'rc=$' + '{' + identifier + '_rc}"; fi'
            )
            parts.append("")

print("\n".join(parts))
