#!/bin/sh
# Supporting probe for TC-1.19-02: what the failed `login --code` leaves behind.
# Same scratch home and stand-in as the case; the CLI, the runner and the coordinator are the real ones.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-11-10-01"
export EVIDENCE="$RUN_DIR/evidence"
export CELESTIA_ROOT="/tmp/cfuat-19"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$RUN_DIR/runtime-login"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
LOGIN="$FACTORY_HOME/registry/login.json"

rm -rf "$CELESTIA_ROOT"
mkdir -p "$FACTORY_HOME/bin" "$CFUAT19_STATE" "$CELESTIA_ROOT/tools/claude/2.1.308"
cp "$RUN_DIR/standin-02-claude.py" "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
chmod 755 "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
printf '{"pin": "2.1.308", "passed": true}\n' > "$CELESTIA_ROOT/tools/claude/2.1.308/smoke-test.jsonl"
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$EVIDENCE/runner-probe.log" 2>&1 &
RUNNER_PID=$!
for _ in $(seq 1 30); do
  "$FACTORY_HOME/bin/celestia" status > /dev/null 2>&1 && break
  sleep 1
done
"$FACTORY_HOME/bin/celestia" status > /dev/null
echo "status_exit=$?"

echo "### login start"
"$FACTORY_HOME/bin/celestia" login --json > "$EVIDENCE/tc-1.19-02-probe-start.txt" 2>&1
cat "$EVIDENCE/tc-1.19-02-probe-start.txt"
echo "login_json_before_code=$(stat -f '%Lp %z' "$LOGIN")"

echo "### login --code example-code"
"$FACTORY_HOME/bin/celestia" login --code example-code --json > "$EVIDENCE/tc-1.19-02-probe-code.txt" 2>&1
echo "code_exit=$?"
cat "$EVIDENCE/tc-1.19-02-probe-code.txt"

echo "### what the failed call left"
if test -e "$LOGIN"; then
  echo "login_json_still_there=yes mode=$(stat -f %Lp "$LOGIN")"
  cp "$LOGIN" "$EVIDENCE/tc-1.19-02-probe-login.json"
  cat "$EVIDENCE/tc-1.19-02-probe-login.json"
else
  echo "login_json_still_there=no"
fi
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-02-probe-child.txt" 2>&1
echo "pgrep_exit=$? (1 = no child)"
cat "$EVIDENCE/tc-1.19-02-probe-child.txt"
echo "### the stand-in's calls"
cp "$CFUAT19_STATE/calls.log" "$EVIDENCE/tc-1.19-02-probe-calls.log"
cat "$EVIDENCE/tc-1.19-02-probe-calls.log"

echo "### what auth says after the same failure"
"$FACTORY_HOME/bin/celestia" auth --json > "$EVIDENCE/tc-1.19-02-probe-auth.txt" 2>&1
echo "auth_exit=$?"
cat "$EVIDENCE/tc-1.19-02-probe-auth.txt"
echo "login_json_after_auth=$(test -e "$LOGIN" && echo present || echo absent)"

echo "### cleanup"
kill "$RUNNER_PID" 2>/dev/null || true
sleep 1
pkill -f "/tmp/cfuat-19/tools/claude" 2>/dev/null || true
echo "cleanup done"
