#!/bin/sh
# Stop the Story 3.7 harness: the runner, the private tmux server and the scratch home.
#
# The tmux server is the harness's own (`-L celestia`), and a case leaves a window and its pane behind
# when it ends the runner first: `lab-1-validator`'s `sleep` pane outlived the home in run 2026-11-03-07,
# so the next case counted two `Ganyu` windows. Killing the server here makes every case start clean.
# The deployed runtime is installed read-only, so the home is made writable before the removal.
# A case with the real launchd leaves a job that starts the runner again after a kill, so the job goes first.
JOB=dev.celestia.acme-uat37.runner
launchctl bootout "gui/$(id -u)/$JOB" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$JOB.plist" "$HOME/Library/LaunchAgents/$JOB.plist.previous"
# The one-shot job of `start-agent.sh`.
launchctl bootout "gui/$(id -u)/dev.celestia.acme-uat37.agent" 2>/dev/null || true
pgrep -fl "runner_app.py --home /tmp/cfuat-37" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 1
TMUX_BIN=$(command -v tmux 2>/dev/null || echo /opt/homebrew/bin/tmux)
"$TMUX_BIN" -L celestia kill-server 2>/dev/null || true
if "$TMUX_BIN" -L celestia has-session -t factory 2>/dev/null; then
  echo "tmux_stopped=1"
else
  echo "tmux_stopped=0"
fi
if [ -d /tmp/cfuat-37 ]; then
  chmod -R u+w /tmp/cfuat-37 2>/dev/null || true
  rm -rf /tmp/cfuat-37
fi
test ! -e /tmp/cfuat-37
echo "home_removed=$?"
