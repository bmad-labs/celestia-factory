"""Split a UAT case into its bash blocks, in file order, plus the Cleanup block on its own."""

import pathlib
import sys

text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
lines = text.splitlines()
blocks: list[list[str]] = []
current: list[str] | None = None
for line in lines:
    if current is None and line.strip() == "```bash":
        current = []
        continue
    if current is not None and line.strip() == "```":
        blocks.append(current)
        current = None
        continue
    if current is not None:
        current.append(line)

main = blocks[:-1]
cleanup = blocks[-1]
pathlib.Path(sys.argv[2]).write_text("\n".join("\n".join(b) for b in main) + "\n", encoding="utf-8")
pathlib.Path(sys.argv[3]).write_text("\n".join(cleanup) + "\n", encoding="utf-8")
print(f"blocks={len(blocks)} main={len(main)} cleanup_lines={len(cleanup)}")
