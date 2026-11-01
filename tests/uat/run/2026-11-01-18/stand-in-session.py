"""A pane that looks like an idle Claude Code prompt: it prints `❯ ` and keeps every line it is given.

The runner's `send-keys` gate reads `capture-pane` (no draft) and `list-clients` (no one typed), so a
typed line reaches this script and lands in the run's evidence.
"""

import os
import sys
from pathlib import Path

out = Path(os.environ["UAT_TYPED"])
out.parent.mkdir(parents=True, exist_ok=True)
out.touch()
sys.stdout.write("❯ ")
sys.stdout.flush()
for line in sys.stdin:
    with out.open("a", encoding="utf-8") as sink:
        sink.write(line)
    sys.stdout.write("❯ ")
    sys.stdout.flush()
