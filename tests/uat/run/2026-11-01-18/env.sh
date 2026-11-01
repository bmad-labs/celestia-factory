# The Story 2.5 run's paths. Source it before a case.
# The test plan exports RUN_DIR; a case script that does not gets its own folder.
if [ -z "$RUN_DIR" ]; then
  RUN_DIR="$(cd "$(dirname "$0")" && pwd)"
fi
PROJECT_ROOT="$(git -C "$RUN_DIR" rev-parse --show-toplevel)"
export PROJECT_ROOT RUN_DIR
export FACTORY_HOME=/tmp/cfuat-25/home
export PATH="/tmp/cfuat-25/bin:$PATH"
export UAT_TYPED="$RUN_DIR/evidence/typed.txt"
# The case's own shell is the process the runner binds the caller to (AD-2).
export SESSION_PID=$$
export FACTORY_SETTINGS_MARKER=n-uat25
