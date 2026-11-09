#!/bin/sh
# TC-1.19-01 on the UAT guest: `CF612`, the URL, the pending file, no window, no session record.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-11-10-01"
export EVIDENCE="$RUN_DIR/evidence"
export CELESTIA_ROOT="$HOME/.celestia"
export FACTORY_HOME="$CELESTIA_ROOT/uat-cf19"
export RUNTIME_DIR="$RUN_DIR/runtime"
export PRODUCT_ROOT="$RUN_DIR/product"
CLAUDE="$CELESTIA_ROOT/tools/claude/2.1.308/claude"

echo "### precondition: FACTORY_HOME absent"
test ! -e "$FACTORY_HOME"
echo "factory_home_absent_exit=$?"
echo "### precondition: pin answers its version"
"$CLAUDE" --version
echo "### precondition: last smoke run passed"
tail -1 "$CELESTIA_ROOT/tools/claude/2.1.308/smoke-test.jsonl" | /usr/bin/python3 -c 'import json,sys; d=json.load(sys.stdin); print("pin=%s passed=%s" % (d.get("pin"), d.get("passed")))'

echo "### setup"
mkdir -p "$FACTORY_HOME/bin"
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
  "$RUNTIME_DIR/config/factory.toml"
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
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$EVIDENCE/windows-before.txt"
echo "windows_before:"; cat "$EVIDENCE/windows-before.txt"
echo "### precondition: no apiKeyHelper in the scratch config folder"
test ! -e "$FACTORY_HOME/claude/settings.json"
echo "no_settings_json_exit=$?"
echo "### given: the scratch config folder answers auth status"
CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE" auth status --json > "$EVIDENCE/tc-1.19-01-auth-status-before.json" 2>&1
echo "auth_status_before_exit=$?"
cat "$EVIDENCE/tc-1.19-01-auth-status-before.json"

echo "### when: celestia start"
cd "$PRODUCT_ROOT" || exit 1
"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json \
  | tee "$EVIDENCE/tc-1.19-01-cf612.txt"
START_EXIT=$?
echo "start_exit=$START_EXIT" | tee -a "$EVIDENCE/tc-1.19-01-cf612.txt"

echo "### then: the answer"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-01-cf612.txt" > "$EVIDENCE/tc-1.19-01-answer.txt" 2>&1 <<'PY'
import json, sys
lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
document = json.loads(lines[0])
status, code, message = document.get("status"), document.get("code"), document.get("message", "")
print("status=%r code=%r" % (status, code))
print("message=%s" % message)
print("has_url=%s" % ("https://claude.com/cai/oauth/authorize" in message))
print("has_code_hint=%s" % ("celestia login --code" in message))
print("data=%r" % (document.get("data"),))
PY
cat "$EVIDENCE/tc-1.19-01-answer.txt"

echo "### then: registry/login.json"
LOGIN="$FACTORY_HOME/registry/login.json"
if test -e "$LOGIN"; then
  echo "mode=$(stat -f %Lp "$LOGIN")"
  /usr/bin/python3 - "$LOGIN" > "$EVIDENCE/tc-1.19-01-login-json.txt" 2>&1 <<'PY'
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
print("keys=%r" % sorted(document))
for key in ("state", "started_at", "deadline"):
    print("%s=%r" % (key, document.get(key)))
print("url=%s" % document.get("url"))
PY
  cat "$EVIDENCE/tc-1.19-01-login-json.txt"
  cp "$LOGIN" "$EVIDENCE/tc-1.19-01-login.json"
else
  echo "login.json is absent"
fi

echo "### then: no tmux window opened"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$EVIDENCE/windows-after.txt"
echo "windows_after:"; cat "$EVIDENCE/windows-after.txt"
diff "$EVIDENCE/windows-before.txt" "$EVIDENCE/windows-after.txt" && echo "windows_identical=yes" || echo "windows_identical=no"

echo "### then: no session.started, no session registered"
grep -r "session.started" "$FACTORY_HOME/gate/state/.factory" > "$EVIDENCE/tc-1.19-01-session-started.txt" 2>&1
echo "grep_session_started_exit=$? (1 = none found)"
cat "$EVIDENCE/tc-1.19-01-session-started.txt"
if test -e "$FACTORY_HOME/registry/sessions.json"; then
  echo "sessions.json=$(cat "$FACTORY_HOME/registry/sessions.json")"
else
  echo "sessions.json is absent"
fi

echo "### the login child"
pgrep -fl "claude auth login" | tee "$EVIDENCE/tc-1.19-01-login-child.txt"
echo "pgrep_exit=$?"

echo "### the guest's own login is untouched"
"$CLAUDE" auth status --json > "$EVIDENCE/tc-1.19-01-guest-auth-after.json" 2>&1
echo "guest_auth_status_exit=$?"
cat "$EVIDENCE/tc-1.19-01-guest-auth-after.json"

echo "### cleanup"
"$FACTORY_HOME/bin/celestia" login --cancel --json > "$EVIDENCE/tc-1.19-01-cancel.txt" 2>&1
echo "cancel_exit=$?"
cat "$EVIDENCE/tc-1.19-01-cancel.txt"
sleep 1
pgrep -fl "claude auth login" || echo "no login child after cancel"
kill "$RUNNER_PID" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
echo "cleanup done"
