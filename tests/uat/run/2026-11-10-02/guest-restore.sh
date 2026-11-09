#!/bin/sh
# Leave the guest as the run found it: no scratch tree, no runner, no stand-in child, no tmux server.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
CLAUDE="$HOME/.celestia/tools/claude/2.1.308/claude"

echo "### scratch tree"
pkill -f "/tmp/cfuat-19/tools/claude" 2>/dev/null || true
pkill -f "/tmp/cfuat-19/runtime-login" 2>/dev/null || true
sleep 1
rm -rf /tmp/cfuat-19
test ! -e /tmp/cfuat-19
echo "scratch_gone_exit=$?"
pgrep -fl "cfuat-19" || echo "no cfuat process"

echo "### tmux"
tmux -L celestia kill-server 2>/dev/null || true
tmux -L celestia list-sessions 2>/dev/null || echo "no celestia tmux server"

echo "### real tools pin and login state"
ls -l "$CLAUDE"
"$CLAUDE" --version
"$CLAUDE" auth status --json
echo "guest_auth_exit=$?"
CLAUDE_CONFIG_DIR="$HOME/.celestia/bmad-labs-celestia-factory-test/claude" "$CLAUDE" auth status --json
echo "factory_home_auth_exit=$?"

echo "### keychain"
security find-generic-password -s celestia.bmad-labs-celestia-factory-test.app-key > /dev/null 2>&1
echo "app_key_present_exit=$?"

echo "### guest runner"
pgrep -fl "runner_app.py" || echo "no runner_app"
