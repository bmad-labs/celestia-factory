import re
import sys
from pathlib import Path

case_dir = Path("tests/uat/testcases")
out_dir = Path("tests/uat/run/2026-11-04-07/blocks")
out_dir.mkdir(parents=True, exist_ok=True)

for case in sorted(case_dir.glob("TC-4.7-0[1-9]-*.md")):
    tag = case.name.split("-")[2]  # 01..09
    text = case.read_text(encoding="utf-8")
    blocks = re.findall(r"^```bash\n(.*?)^```$", text, re.S | re.M)
    if len(blocks) == 3:
        labels = ["given", "when", "cleanup"]
    elif len(blocks) == 4:
        labels = ["given", "when", "when2", "cleanup"]
    else:
        labels = [f"block{i+1}" for i in range(len(blocks))]
    for i, block in enumerate(blocks):
        label = labels[i]
        path = out_dir / f"tc-47{tag}-{i+1}-{label}.sh"
        path.write_text(block, encoding="utf-8")
        print(path)
