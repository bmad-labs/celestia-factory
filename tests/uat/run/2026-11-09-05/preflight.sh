#!/bin/bash
# TC-7.5-01 preconditions for run 2026-11-09-05, copied from the case, plus the deploy and login check.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-09-05
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export HARNESS=/Users/admin/celestia-factory/tests/uat/harness/story-3-7
export CLAUDE=/Users/admin/.celestia/tools/claude/2.1.308/claude
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
cd "$PRODUCT_ROOT" || exit 1
mkdir -p "$RUN_DIR/evidence"

{
  echo "run-dir:"; ls "$RUN_DIR/evidence" >/dev/null && echo "  writable"
  echo "roots:"; test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"; echo "  exit $?"
  echo "status:"; "$FACTORY_HOME/bin/celestia" status 2>&1 | head -3
  echo "launchctl:"; launchctl print "gui/$(id -u)/dev.celestia.bmad-labs-celestia-factory-test.runner" 2>&1 | head -2
  echo "socket:"; test ! -S "$FACTORY_HOME/registry/runner.sock" && echo no-socket
  echo "interviews-before-prune:"; test ! -e "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" && echo no-interviews
  echo "orphan-prune-before:"; python3 "$HARNESS/prune-orphan-items.py" "$FACTORY_HOME/gate/state/.factory"
  echo "sessions:"; cat "$FACTORY_HOME/registry/sessions.json"
  echo "control:"; cat "$FACTORY_HOME/gate/state/.factory/control.json"
  echo "inbox-counts:"; wc -l "$FACTORY_HOME"/gate/state/.factory/agents/*/inbox.jsonl
  echo "interviews-after-prune:"; test ! -e "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" && echo no-interviews
  echo "channels:"; ls "$FACTORY_HOME/gate/state/.factory/channels/"
  echo "git:"; git -C "$PRODUCT_ROOT" log --oneline -1
  echo "git-dirty:"; git -C "$PRODUCT_ROOT" status --porcelain | head -5
  echo "worktree-profiles:"; grep -H '^model' "$PRODUCT_ROOT"/.factory-runtime/config/profiles/*.toml
  echo "deploy-record:"; cat "$FACTORY_HOME/registry/runtime.json"
  echo "deploy-profiles:"
  SHA=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json")
  echo "  runtime/<sha> = $SHA"
  grep -H '^model' "$FACTORY_HOME"/runtime/"$SHA"/config/profiles/*.toml
  echo "gate-origin-main:"; git -C "$FACTORY_HOME/gate/merge" rev-parse refs/remotes/origin/main
  echo "gate-tree-sha:"
  git -C "$FACTORY_HOME/gate/merge" rev-parse "refs/remotes/origin/main:.factory-runtime"
  echo "gate-profiles:"
  git -C "$FACTORY_HOME/gate/merge" show refs/remotes/origin/main:.factory-runtime/config/profiles/po.toml | grep ^model
  git -C "$FACTORY_HOME/gate/merge" show refs/remotes/origin/main:.factory-runtime/config/profiles/delivery-manager.toml | grep ^model
  echo "guest-login:"
  CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE" auth status 2>&1 | sed -n '1,14p'
  echo "host-settings-env:"
  python3 -c 'import json; print(json.load(open("/Users/admin/.claude/settings.json"))["env"])'
  echo "tmux:"; tmux -L celestia list-sessions 2>&1 | head -3
} | tee "$RUN_DIR/evidence/tc-7501-preflight.txt"

cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-7501-sessions-before.json" 2>/dev/null
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-7501-po-inbox-before.jsonl" 2>/dev/null
echo PREFLIGHT_DONE
