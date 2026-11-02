# The Story 3.8 run's paths. Source it before a case.
# A case script that does not export RUN_DIR gets this folder.
if [ -z "${RUN_DIR:-}" ]; then
  RUN_DIR="$(cd "$(dirname "$0")" && pwd)"
fi
export RUN_DIR
export PROJECT_ROOT="${PROJECT_ROOT:-/Users/admin/celestia-factory}"
# TC-3.8-02 to TC-3.8-05 use this scratch home; TC-3.8-01 names the installed home in its own body.
export FACTORY_HOME=/tmp/cfuat-38/home
export PATH="$FACTORY_HOME/bin:/opt/homebrew/bin:$PATH"
# The case's own shell is the process the runner binds the caller to (AD-2).
export SESSION_PID=$$
