#!/bin/sh
# Run one `celestia` command as one Agent: this shell is registered as that Agent's session, then calls.
#   as-agent.sh <agent_id> <role> <display name> <celestia arguments...>   the JSON body comes on stdin
set -u
HARNESS_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$HARNESS_DIR/env.sh"
AGENT=$1 ROLE=$2 NAME=$3
shift 3
SESSION_PID=$$ python3 "$HARNESS_DIR/write-session.py" "$AGENT" "$ROLE" "$NAME" > /dev/null
celestia "$@"
