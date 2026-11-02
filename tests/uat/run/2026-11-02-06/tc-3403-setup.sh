#!/bin/bash
# TC-3.4-03 harness: the scratch home, the scratch runtime, the local bare origin, and the run's runner.
# Section 15 forbids the User's GitHub, keychain, product repo and tmux server; this touches none of them.
export RUN_DIR="$HOME/celestia-factory/tests/uat/run/2026-11-02-06"
export PROJECT_ROOT="$HOME/celestia-factory"
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
set -e

echo "=== setup"
cd "$RUN_DIR"
uv run --no-project python setup.py

echo "=== runner"
cd "$RUN_DIR"
nohup ./start-runner.sh > "$RUN_DIR/evidence/tc-3403-runner.out" 2>&1 &
echo "runner_pid=$!"
for i in $(seq 1 60); do
  test -S /tmp/cfuat-34/home/registry/runner.sock && break
  sleep 1
done
test -S /tmp/cfuat-34/home/registry/runner.sock && echo socket-yes || echo socket-NO
