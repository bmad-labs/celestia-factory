#!/bin/bash
# TC-7.5-01 preconditions, copied from the case, plus a state snapshot for the run record.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-09-03
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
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
  echo "interviews:"; test ! -e "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" && echo no-interviews
  echo "sessions:"; cat "$FACTORY_HOME/registry/sessions.json"
  echo "control:"; cat "$FACTORY_HOME/gate/state/.factory/control.json"
  echo "po-inbox-lines:"; wc -l < "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"
  echo "po-notices-unacked:"
  python3 - "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" <<'PY'
import json, sys
lines = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
acked = {item for line in lines if line["kind"] == "inbox.acked" for item in line["items"]}
notices = [line for line in lines if line["kind"] == "inbox.item" and line["item"] == "notice"]
print(" ", sum(1 for line in notices if line["id"] not in acked), "of", len(notices))
PY
  echo "channels:"; ls "$FACTORY_HOME/gate/state/.factory/channels/"
  echo "git:"; git -C "$PRODUCT_ROOT" log --oneline -1
  echo "git-dirty:"; git -C "$PRODUCT_ROOT" status --porcelain | head -5
  echo "profiles:"; grep -H '^model' "$PRODUCT_ROOT"/.factory-runtime/config/profiles/*.toml
  echo "guest-login:"
  CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE" auth status 2>&1 | sed -n '1,12p'
  echo "host-settings-env:"
  python3 -c 'import json; print(json.load(open("/Users/admin/.claude/settings.json"))["env"])'
  echo "tmux:"; tmux -L celestia list-sessions 2>&1 | head -3
} | tee "$RUN_DIR/evidence/tc-7501-preflight.txt"

cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-7501-sessions-before.json" 2>/dev/null
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-7501-po-inbox-before.jsonl" 2>/dev/null
echo PREFLIGHT_DONE
