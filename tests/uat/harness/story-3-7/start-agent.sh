#!/bin/sh
# Start one real Claude Code session as a shared Agent or a Lab Agent and wait for the end of its boot turn.
#   UAT_CLAUDE_CONFIG=<signed-in Claude Code config folder> start-agent.sh <role> [<agent_id> <worktree> <story_id>]
# Run `start-harness.sh fresh` with `UAT_INSTALLED=1` first. With the role alone it starts the shared Agent in a new
# worktree of `staging`; with the three other arguments it starts that Lab Agent in the worktree, which must exist.
# `UAT_EXTRA_CA=<pem file>` makes this one session trust a local HTTPS page of a case.
# Prints the pane id. `stop-harness.sh` ends the session.
set -eu
HARNESS_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$HARNESS_DIR/env.sh"
: "${UAT_CLAUDE_CONFIG:?export UAT_CLAUDE_CONFIG to the signed-in config folder first}"
ROLE=$1
AGENT=${2:-$ROLE}
JOB=dev.celestia.acme-uat37.agent
PLIST=/tmp/cfuat-37/agent.plist
OUT="$RUN_DIR/evidence/agent-launch.json"
WAIT="$PROJECT_ROOT/tests/uat/harness/wait_until.sh"
if [ $# -eq 1 ]; then
  git -C "$FACTORY_HOME/work" worktree add --quiet --detach "$ROLE" origin/staging
fi
rm -f "$OUT"
python3 - "$PLIST" "$JOB" "$HARNESS_DIR" "$OUT" "$@" <<'PY'
import os, plistlib, sys

path, job, harness, out, *agent = sys.argv[1:]
names = ("RUN_DIR", "PROJECT_ROOT", "UAT_CLAUDE_CONFIG", "FACTORY_HOME", "PATH", "UAT_EXTRA_CA")
plistlib.dump(
    {
        "Label": job,
        "ProgramArguments": ["/opt/homebrew/bin/uv", "run", "--no-project", f"{harness}/launch-agent.py", *agent],
        "EnvironmentVariables": {name: os.environ[name] for name in names if name in os.environ},
        "RunAtLoad": True,
        "AbandonProcessGroup": True,
        "StandardOutPath": out,
        "StandardErrorPath": out + ".err",
    },
    open(path, "wb"),
)
PY
launchctl bootout "gui/$(id -u)/$JOB" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
"$WAIT" 60 1 -- grep -q '"pane"' "$OUT" >&2
PANE=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["pane"])' "$OUT")
# Claude Code asks once whether it may trust a new folder; the runner answers that before its own launch.
"$WAIT" 60 1 -- sh -c 'tmux -L celestia capture-pane -p -t "$1" | grep -qiE "trust|factory-"' _ "$PANE" >&2
if tmux -L celestia capture-pane -p -t "$PANE" | grep -qi 'trust'; then
  # The first choice is "No, exit".
  tmux -L celestia send-keys -t "$PANE" Down
  "$WAIT" 10 1 -- sh -c 'tmux -L celestia capture-pane -p -t "$1" | grep -q "❯ Yes, I trust"' _ "$PANE" >&2
  tmux -L celestia send-keys -t "$PANE" Enter
fi
"$WAIT" 600 3 -- python3 "$HARNESS_DIR/turn-ended.py" "$AGENT" >&2
echo "$PANE"
