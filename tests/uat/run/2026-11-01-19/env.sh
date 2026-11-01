#!/bin/sh
# The Story 2.6 run's paths and its stand-in GitHub. Source it before a case.
# The test plan exports RUN_DIR; a case script that does not gets its own folder.
if [ -z "${RUN_DIR:-}" ]; then
  RUN_DIR="$(cd "$(dirname "$0")" && pwd)"
fi
PROJECT_ROOT="$(git -C "$RUN_DIR" rev-parse --show-toplevel)"
export PROJECT_ROOT RUN_DIR
export FACTORY_HOME=/tmp/cfuat-26/home
export PATH="/tmp/cfuat-26/bin:$PATH"
export UAT_GH_STATE=/tmp/cfuat-26/gh-state.json
export UAT_GH_LOG="$RUN_DIR/evidence/gh-calls.jsonl"
export FACTORY_STATE="$FACTORY_HOME/gate/state/.factory"
# The case's own shell is the process the runner binds the caller to (AD-2).
export SESSION_PID=$$
