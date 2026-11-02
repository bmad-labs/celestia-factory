#!/bin/sh
# Lay out the scratch home a case names and start the runner that serves it.
#   start-harness.sh <label>   takes down the previous runner and rebuilds the scratch home
#   start-harness.sh           starts the runner only (the home is already laid out)
set -u
export PATH="/tmp/cfuat-36/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
RUN_DIR="$(cd "$(dirname "$0")" && pwd)"
export RUN_DIR
cd "$RUN_DIR" || exit 1
# The runner answers `gh` from its own environment, so the stand-in and its state file come from here.
. "$RUN_DIR/env.sh"
mkdir -p "$RUN_DIR/evidence"

pgrep -fl "runner_app.py --home /tmp/cfuat-36" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 1

if [ "${1:-}" = "fresh" ]; then
  # The stand-in's call log belongs to one scratch home: a fresh home starts with an empty log.
  : > "$UAT_GH_LOG"
  uv run --no-project python setup.py || exit 1
fi

# Harness deviation: Story 3.6 makes `runner_app.py` import `celestia.shared.api.impl.pyyaml_parser`,
# which imports `yaml`, but the app's PEP 723 header names only `jsonschema`; `uv run` therefore cannot
# import the module and the runner dies at start (evidence/harness-first-start-failure.log). The
# dependency is added here, not in the product, so the case runs the real runner on the real code.
nohup uv run --no-project --with pyyaml==6.0.2 /tmp/cfuat-36/runtime/celestia/apps/runner_app.py \
  --home /tmp/cfuat-36/home --repo acme/uat36 > "$RUN_DIR/evidence/runner.log" 2>&1 &
echo "runner_pid=$!"

for _ in $(seq 1 60); do
  if test -S /tmp/cfuat-36/home/registry/runner.sock; then break; fi
  sleep 1
done
test -S /tmp/cfuat-36/home/registry/runner.sock
echo "socket_exit=$?"
