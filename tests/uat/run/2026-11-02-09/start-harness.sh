#!/bin/sh
# Lay out the scratch home a case names and start the runner that serves it.
#   start-harness.sh <label>   takes down the previous runner and rebuilds the scratch home
#   start-harness.sh           starts the runner only (the home is already laid out)
set -u
export PATH="/tmp/cfuat-35/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
RUN_DIR="$(cd "$(dirname "$0")" && pwd)"
export RUN_DIR
cd "$RUN_DIR" || exit 1
# The runner answers `gh` from its own environment, so the stand-in and its state file come from here.
. "$RUN_DIR/env.sh"
mkdir -p "$RUN_DIR/evidence"

pgrep -fl "runner_app.py --home /tmp/cfuat-35" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 1

if [ "${1:-}" = "fresh" ]; then
  uv run --no-project python setup.py || exit 1
fi

nohup uv run --no-project /tmp/cfuat-35/runtime/celestia/apps/runner_app.py \
  --home /tmp/cfuat-35/home --repo acme/uat35 > "$RUN_DIR/evidence/runner.log" 2>&1 &
echo "runner_pid=$!"

for _ in $(seq 1 60); do
  if test -S /tmp/cfuat-35/home/registry/runner.sock; then break; fi
  sleep 1
done
test -S /tmp/cfuat-35/home/registry/runner.sock
echo "socket_exit=$?"
