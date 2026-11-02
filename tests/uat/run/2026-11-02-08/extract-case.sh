#!/bin/sh
# Print the code a test case gives, so it runs as written.
#   extract-case.sh <case.md> body        every ```bash block before **Cleanup**
#   extract-case.sh <case.md> block <n>   the n-th ```bash block, 1-based
#   extract-case.sh <case.md> cleanup     the ```bash block after **Cleanup**
set -eu
awk -v part="$2" -v want="${3:-0}" '
  /^\*\*Cleanup\*\*/ { cleanup = 1 }
  /^```bash[[:space:]]*$/ { inside = 1; block += 1; next }
  /^```[[:space:]]*$/     { if (inside) { inside = 0; print "" } ; next }
  inside {
    if (part == "cleanup") { if (cleanup == 1) print }
    else if (part == "body") { if (cleanup == 0) print }
    else if (part == "block") { if (block == want && cleanup == 0) print }
  }
' "$1"
