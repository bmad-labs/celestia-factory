# The Story 3.7 harness paths and its stand-in GitHub. Source it before a case block.
# `RUN_DIR` is the case's run folder; the test plan exports it, and a case that runs without it stops here
# rather than writing its evidence into whichever folder the shell happens to be in.
: "${RUN_DIR:?export RUN_DIR to the run folder first}"
export RUN_DIR
PROJECT_ROOT="${PROJECT_ROOT:-$(git -C "$RUN_DIR" rev-parse --show-toplevel)}"
export PROJECT_ROOT
export HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
export FACTORY_HOME=/tmp/cfuat-37/home
# tmux prints the physical path (`/private/tmp/...`); every window comparison uses this one.
FACTORY_HOME_PHYSICAL="$(cd "$FACTORY_HOME" 2>/dev/null && pwd -P)"
export FACTORY_HOME_PHYSICAL
export PATH="/tmp/cfuat-37/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export UAT_GH_STATE=/tmp/cfuat-37/gh-state.json
export UAT_GH_LOG="$RUN_DIR/evidence/gh-calls.jsonl"
export UAT_BOARD_STATE=/tmp/cfuat-37/board-state.json
export UAT_ORIGIN=/tmp/cfuat-37/origin.git
# The case's own shell is the process the runner binds the caller to (AD-2).
export SESSION_PID=$$
