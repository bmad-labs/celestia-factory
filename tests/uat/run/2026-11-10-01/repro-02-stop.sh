#!/bin/sh
# The D2 repro, three times, on the guest: `stop()` after a verified code raises PermissionError.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-11-10-01"
export CELESTIA_ROOT="/tmp/cfuat-19"
export CFUAT19_STATE="$CELESTIA_ROOT/state"

rm -rf "$CELESTIA_ROOT"
mkdir -p "$CELESTIA_ROOT/state" "$CELESTIA_ROOT/home/claude" "$CELESTIA_ROOT/tools/claude/2.1.308"
cp "$RUN_DIR/standin-02-claude.py" "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
chmod 755 "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
for attempt in 1 2 3; do
  echo "### attempt $attempt"
  uv run --no-project "$RUN_DIR/repro-02-stop.py" 2>&1
done
rm -rf "$CELESTIA_ROOT"
test ! -e "$CELESTIA_ROOT"; echo "repro_scratch_gone_exit=$?"
