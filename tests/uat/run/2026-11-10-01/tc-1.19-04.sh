#!/bin/sh
# TC-1.19-04 on the UAT guest: the deadline and `--cancel` stop the child and clear the pending state.
# A stand-in `claude` sits in the scratch tools folder and never accepts a code.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-11-10-01"
export EVIDENCE="$RUN_DIR/evidence"
export CELESTIA_ROOT="/tmp/cfuat-19"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$RUN_DIR/runtime-login"
export PRODUCT_ROOT="$RUN_DIR/product19"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
CLAUDE="$CELESTIA_ROOT/tools/claude/2.1.308/claude"

echo "### setup"
rm -rf "$CELESTIA_ROOT" "$RUNTIME_DIR" "$PRODUCT_ROOT"
mkdir -p "$FACTORY_HOME/bin" "$CFUAT19_STATE" "$CELESTIA_ROOT/tools/claude/2.1.308"
cp "$RUN_DIR/standin-04-claude.py" "$CLAUDE"
chmod 755 "$CLAUDE"
printf '{"pin": "2.1.308", "passed": true}\n' > "$CELESTIA_ROOT/tools/claude/2.1.308/smoke-test.jsonl"
cp -R "$PROJECT_ROOT/runtime" "$RUNTIME_DIR"
cp "$PROJECT_ROOT/installer/presets/node/quality.toml" "$RUNTIME_DIR/config/quality.toml"
sed -i '' \
  -e 's|^budget_usd_per_day = ""|budget_usd_per_day = 20|' \
  -e "s|^user_priorities_path = \"\"|user_priorities_path = \"$PRODUCT_ROOT/priorities.md\"|" \
  -e 's|^user_github_login = ""|user_github_login = "acme"|' \
  -e 's|^github_app_id = ""|github_app_id = 1|' \
  -e 's|^github_installation_id = ""|github_installation_id = 1|' \
  -e 's|^board_project_number = ""|board_project_number = 1|' \
  -e 's|^open_browser = true|open_browser = false|' \
  -e 's|^login_timeout_min = 10.*$|login_timeout_min = 1|' \
  "$RUNTIME_DIR/config/factory.toml"
echo "### precondition: login_timeout_min = 1"
grep "^login_timeout_min = 1$" "$RUNTIME_DIR/config/factory.toml"
echo "grep_timeout_exit=$?"
mkdir -p "$PRODUCT_ROOT/blueprint"/{intent,prds,architecture/designs}
printf '# Intent\n' > "$PRODUCT_ROOT/blueprint/intent/intent.md"
printf '# PRD\n' > "$PRODUCT_ROOT/blueprint/prds/prd.md"
printf '# Architecture\n' > "$PRODUCT_ROOT/blueprint/architecture/architecture.md"
printf '# Technical design\n' > "$PRODUCT_ROOT/blueprint/architecture/designs/design.md"
git -C "$PRODUCT_ROOT" init -q -b main
git -C "$PRODUCT_ROOT" -c user.email=uat@example.test -c user.name=uat add -A
git -C "$PRODUCT_ROOT" -c user.email=uat@example.test -c user.name=uat commit -qm "seed the Blueprint"
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
"$CLAUDE" --version
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$EVIDENCE/runner.log" 2>&1 &
RUNNER_PID=$!
echo "runner_pid=$RUNNER_PID"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
for _ in $(seq 1 30); do
  "$FACTORY_HOME/bin/celestia" status > /dev/null 2>&1 && break
  sleep 1
done
"$FACTORY_HOME/bin/celestia" status > /dev/null
echo "status_exit=$?"
test ! -e "$FACTORY_HOME/registry/login.json"
echo "no_login_json_exit=$?"

echo "### given: a login that waits for a code"
"$FACTORY_HOME/bin/celestia" login --json | tee "$EVIDENCE/tc-1.19-04-login-start.txt"
LOGIN="$FACTORY_HOME/registry/login.json"
cp "$LOGIN" "$EVIDENCE/tc-1.19-04-login.json"
DEADLINE=$(/usr/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["deadline"])' "$LOGIN")
echo "deadline=$DEADLINE"
echo "child_before_timeout:"; pgrep -fl "claude auth login" | tee "$EVIDENCE/tc-1.19-04-child-before.txt"

echo "### when: nobody answers for more than login_timeout_min (waiting past the deadline)"
/usr/bin/python3 - "$DEADLINE" <<'PY'
import datetime, sys, time
deadline = datetime.datetime.fromisoformat(sys.argv[1].replace("Z", "+00:00"))
while datetime.datetime.now(datetime.timezone.utc) < deadline + datetime.timedelta(seconds=5):
    time.sleep(2)
print("deadline=%s" % sys.argv[1])
print("waited_until=%s" % datetime.datetime.now(datetime.timezone.utc).isoformat())
PY

echo "### then: the next code answers CF612 because the expired login was cleared"
"$FACTORY_HOME/bin/celestia" login --code cafe --json | tee "$EVIDENCE/tc-1.19-04-timeout-code.txt"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-04-timeout-code.txt" <<'PY'
import json, sys
document = json.loads(open(sys.argv[1], encoding="utf-8").read().splitlines()[0])
message = document.get("message", "")
print("status=%r code=%r" % (document.get("status"), document.get("code")))
print("message=%s" % message)
print("holds_no_login_waits=%s" % ("No login waits" in message))
PY
echo "### and: the child is stopped and login.json is gone"
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-04-child-after-timeout.txt" 2>&1
echo "pgrep_exit=$? (1 = no child)"
cat "$EVIDENCE/tc-1.19-04-child-after-timeout.txt"
test ! -e "$LOGIN"
echo "login_json_gone_exit=$?"

echo "### and: celestia start still answers CF612 and launches no session"
cd "$PRODUCT_ROOT" || exit 1
"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json > "$EVIDENCE/tc-1.19-04-start.txt" 2>&1
echo "start_exit=$?"
cat "$EVIDENCE/tc-1.19-04-start.txt"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-04-start.txt" <<'PY'
import json, sys
document = json.loads(open(sys.argv[1], encoding="utf-8").read().splitlines()[0])
print("start_status=%r start_code=%r" % (document.get("status"), document.get("code")))
print("start_message=%s" % document.get("message"))
PY
echo "tmux windows:"; tmux -L celestia list-windows -t factory -F '#{window_name}' | tee "$EVIDENCE/tc-1.19-04-windows.txt"
echo "sessions: $(cat "$FACTORY_HOME/registry/sessions.json" 2>/dev/null || echo absent)"
echo "factory root: $(ls -d "$FACTORY_HOME/gate/state/.factory" 2>/dev/null || echo absent)"

echo "### when: a new login waits and the User runs --cancel"
"$FACTORY_HOME/bin/celestia" login --cancel --json > "$EVIDENCE/tc-1.19-04-cancel-previous.txt" 2>&1
cat "$EVIDENCE/tc-1.19-04-cancel-previous.txt"
"$FACTORY_HOME/bin/celestia" login --json | tee "$EVIDENCE/tc-1.19-04-login-again.txt"
echo "child_again:"; pgrep -fl "claude auth login" | tee "$EVIDENCE/tc-1.19-04-child-again.txt"
"$FACTORY_HOME/bin/celestia" login --cancel --json | tee "$EVIDENCE/tc-1.19-04-cancel.txt"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-04-cancel.txt" <<'PY'
import json, sys
document = json.loads(open(sys.argv[1], encoding="utf-8").read().splitlines()[0])
data = document.get("data") or {}
print("cancel_status=%r code=%r" % (document.get("status"), document.get("code")))
print("cancel_state=%r message=%r" % (data.get("state"), document.get("message")))
PY
sleep 1
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-04-child-after-cancel.txt" 2>&1
echo "pgrep_after_cancel_exit=$? (1 = no child)"
cat "$EVIDENCE/tc-1.19-04-child-after-cancel.txt"
test ! -e "$LOGIN"
echo "login_json_gone_after_cancel_exit=$?"
cp "$CFUAT19_STATE/calls.log" "$EVIDENCE/tc-1.19-04-calls.log"
echo "### the stand-in's calls:"; cat "$EVIDENCE/tc-1.19-04-calls.log"

echo "### put the lowered timeout back in the scratch copy"
sed -i '' -e 's|^login_timeout_min = 1$|login_timeout_min = 10|' "$RUNTIME_DIR/config/factory.toml"
grep "^login_timeout_min" "$RUNTIME_DIR/config/factory.toml"

echo "### cleanup"
kill "$RUNNER_PID" 2>/dev/null || true
sleep 1
tmux -L celestia kill-server 2>/dev/null || true
pkill -f "/tmp/cfuat-19/tools/claude" 2>/dev/null || true
echo "cleanup done"
