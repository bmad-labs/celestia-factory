#!/bin/sh
# Start the run's runner from the scratch runtime copy.
. "$(dirname "$0")/env.sh"
exec uv run --no-project "$FACTORY_HOME/../runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat25
