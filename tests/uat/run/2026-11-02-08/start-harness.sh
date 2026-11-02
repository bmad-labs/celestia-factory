#!/bin/sh
# Lay out the scratch home a case names and start the runner that serves it.
#   start-harness.sh <case-number>
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
CASE="$1"
cd "$RUN_DIR" || exit 1

# A case's own cleanup removes /tmp/cfuat-38; stop any runner still serving it.
pgrep -fl "runner_app.py --home /tmp/cfuat-38" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 1

uv run --no-project python setup.py || exit 1
mkdir -p "$RUN_DIR/evidence"
nohup uv run --no-project /tmp/cfuat-38/runtime/celestia/apps/runner_app.py \
  --home /tmp/cfuat-38/home --repo acme/uat > "$RUN_DIR/evidence/runner-38$CASE.log" 2>&1 &
echo "runner_pid=$!"

for _ in $(seq 1 60); do
  if test -S /tmp/cfuat-38/home/registry/runner.sock; then break; fi
  sleep 1
done
test -S /tmp/cfuat-38/home/registry/runner.sock
echo "socket_exit=$?"
test -x /tmp/cfuat-38/home/bin/celestia-hook
echo "hook_shim_exit=$?"
