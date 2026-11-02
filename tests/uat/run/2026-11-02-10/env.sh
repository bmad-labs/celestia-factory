# The Story 3.6 run's paths and its stand-in GitHub. Source it before a case.
# The test plan exports RUN_DIR; a case script that does not gets its own folder.
if [ -z "${RUN_DIR:-}" ]; then
  RUN_DIR="$(cd "$(dirname "$0")" && pwd)"
fi
export RUN_DIR
export PROJECT_ROOT="${PROJECT_ROOT:-/Users/admin/celestia-factory}"
export FACTORY_HOME=/tmp/cfuat-36/home
export PATH="/tmp/cfuat-36/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export UAT_GH_STATE=/tmp/cfuat-36/gh-state.json
export UAT_GH_LOG="$RUN_DIR/evidence/gh-calls.jsonl"
export UAT_BOARD_STATE=/tmp/cfuat-36/board-state.json
export UAT_ORIGIN=/tmp/cfuat-36/origin.git
# The case's own shell is the process the runner binds the caller to (AD-2).
export SESSION_PID=$$
