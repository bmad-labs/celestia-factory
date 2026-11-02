#!/bin/bash
# Start the TC-3.4-03 scratch runner in the background and wait for its socket.
export RUN_DIR="$HOME/celestia-factory/tests/uat/run/2026-11-02-06"
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
cd "$RUN_DIR" || exit 1
chmod +x start-runner.sh env.sh
nohup ./start-runner.sh > "$RUN_DIR/evidence/tc-3403-runner.out" 2>&1 &
echo "runner_pid=$!"
for i in $(seq 1 60); do
  if [ -S /tmp/cfuat-34/home/registry/runner.sock ]; then
    echo "socket-yes after ${i}s"
    exit 0
  fi
  sleep 1
done
echo "socket-NO"
cat "$RUN_DIR/evidence/tc-3403-runner.out"
exit 1
