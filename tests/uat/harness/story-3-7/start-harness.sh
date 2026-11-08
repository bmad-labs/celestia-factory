#!/bin/sh
# Start the Story 3.7 harness: the scratch home, the runner, and the warm-up TC-3.7-02's Given names.
#   start-harness.sh fresh   takes down the previous runner, rebuilds /tmp/cfuat-37, starts the runner
#   start-harness.sh         starts the runner over the home already laid out
set -u
: "${RUN_DIR:?export RUN_DIR to the run folder first}"
HARNESS_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="${PROJECT_ROOT:-$(git -C "$HARNESS_DIR" rev-parse --show-toplevel)}"
export PROJECT_ROOT
. "$HARNESS_DIR/env.sh"
mkdir -p "$RUN_DIR/evidence"

pgrep -fl "runner_app.py --home /tmp/cfuat-37" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 1

if [ "${1:-}" = "fresh" ]; then
  # A previous case may have died before its cleanup: no window of the old home may survive into this one.
  TMUX_BIN=$(command -v tmux 2>/dev/null || echo /opt/homebrew/bin/tmux)
  "$TMUX_BIN" -L celestia kill-server 2>/dev/null || true
  # The stand-in's call log belongs to one scratch home: a fresh home starts with an empty log.
  if [ -s "$UAT_GH_LOG" ]; then
    mv "$UAT_GH_LOG" "$UAT_GH_LOG.$(date -u +%Y%m%dT%H%M%SZ).prev"
  fi
  : > "$UAT_GH_LOG"
  uv run --no-project "$HARNESS_DIR/setup.py" || exit 1
fi

# A second start in one RUN_DIR keeps the first start's log as evidence, so a case that restarts the
# harness over a fresh home can still read what the first run printed.
RUNNER_LOG="$RUN_DIR/evidence/runner.log"
if [ -s "$RUNNER_LOG" ]; then
  mv "$RUNNER_LOG" "$RUNNER_LOG.$(date -u +%Y%m%dT%H%M%SZ).prev"
fi
nohup uv run --no-project /tmp/cfuat-37/runtime/celestia/apps/runner_app.py \
  --home /tmp/cfuat-37/home --repo acme/uat37 > "$RUNNER_LOG" 2>&1 &
echo "runner_pid=$!"

for _ in $(seq 1 60); do
  test -S /tmp/cfuat-37/home/registry/runner.sock && break
  sleep 1
done
test -S /tmp/cfuat-37/home/registry/runner.sock
echo "socket_exit=$?"

# Warm-up. The deploy writes `registry/runtime.json`, then the first `loop` tick stores the head of `main`
# in `github-watch.json`. A session registered before both is a runtime-update restart, and Story 1.17's
# restart writes its own notice and rings its own bell (run 2026-11-03-04, attempt 1). A case registers its
# PO only after this script prints `deployed_exit=0` and `cursor_exit=0`.
MAIN=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
for _ in $(seq 1 60); do
  test -f "$FACTORY_HOME/registry/runtime.json" && break
  sleep 1
done
for _ in $(seq 1 90); do
  test -f "$FACTORY_HOME/gate/state/.factory/github-watch.json" &&
    grep -q "\"main_sha\": \"$MAIN\"" "$FACTORY_HOME/gate/state/.factory/github-watch.json" && break
  sleep 2
done
test -f "$FACTORY_HOME/registry/runtime.json"
echo "deployed_exit=$?"
grep -q "\"main_sha\": \"$MAIN\"" "$FACTORY_HOME/gate/state/.factory/github-watch.json" 2>/dev/null
echo "cursor_exit=$?"
echo "main=$MAIN"
