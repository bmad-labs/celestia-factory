#!/bin/sh
# Start the run's runner from the scratch runtime copy.
#
# The runner gets no `tmux` and no `claude` on its PATH: this run registers stand-in processes, and a real
# tmux read would end every one of them as `window-closed`. With both calls failing, the tick keeps the
# registered entries, which is what the stop cases need.
. "$(dirname "$0")/env.sh"
PATH="$FACTORY_HOME/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PATH
exec /opt/homebrew/bin/uv run --no-project "$FACTORY_HOME/../runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat27
