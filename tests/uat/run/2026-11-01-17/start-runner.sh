#!/bin/sh
# Start the run's runner from the scratch runtime copy, with the stand-in gh first on PATH.
. "$(dirname "$0")/env.sh"
exec uv run --no-project "$FACTORY_HOME/../runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat213
