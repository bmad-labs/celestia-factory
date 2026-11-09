#!/bin/sh
# Final guest state after the three cases: leftovers gone, and the Claude Code login state unchanged.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
CLAUDE="$HOME/.celestia/tools/claude/2.1.308/claude"

echo "### leftovers before the clean-up"
pgrep -fl "runner_app.py" || echo "no runner"
pgrep -fl "claude auth login" || echo "no login child"
tmux -L celestia list-sessions 2>&1 | head -3

echo "### clean-up of the scratch homes"
rm -rf "$HOME/.celestia/uat-cf19" /tmp/cfuat-19
test ! -e "$HOME/.celestia/uat-cf19"; echo "uat_cf19_gone_exit=$?"
test ! -e /tmp/cfuat-19; echo "cfuat19_gone_exit=$?"

echo "### the Factory tools folder still holds the pinned install"
ls "$HOME/.celestia/tools/claude"
"$CLAUDE" --version

echo "### the guest's own Claude Code login (unchanged)"
"$CLAUDE" auth status --json
echo "guest_own_exit=$?"

echo "### the Factory config folder of the guest's real product repo"
CLAUDE_CONFIG_DIR="$HOME/.celestia/bmad-labs-celestia-factory-test/claude" "$CLAUDE" auth status --json
echo "factory_config_exit=$?"

echo "### keychain items now"
security find-generic-password -s factory-macos-vm-litellm >/dev/null 2>&1
echo "factory_macos_vm_litellm_exit=$? (44 = not found)"
security find-generic-password -s celestia.bmad-labs-celestia-factory-test.app-key >/dev/null 2>&1
echo "factory_app_key_exit=$? (0 = still there)"

echo "### nothing of the run left running"
pgrep -fl "runner_app.py" || echo "no runner"
pgrep -fl "cfuat-19" || echo "no cfuat-19 process"
tmux -L celestia list-sessions 2>&1 | head -3
