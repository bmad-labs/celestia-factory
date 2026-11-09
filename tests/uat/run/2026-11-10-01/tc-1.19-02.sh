#!/bin/sh
# TC-1.19-02 on the UAT guest: the pasted code verifies the login and clears the pending state.
# A stand-in `claude` sits in the scratch tools folder; the runner and the CLI are the real ones.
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
cp "$RUN_DIR/standin-02-claude.py" "$CLAUDE"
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
  "$RUNTIME_DIR/config/factory.toml"
grep -E "^(budget_usd_per_day|open_browser|login_timeout_min|claude_code_version) " "$RUNTIME_DIR/config/factory.toml"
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

echo "### precondition: the runner answers"
"$FACTORY_HOME/bin/celestia" status > /dev/null
echo "status_exit=$?"
echo "### precondition: no login waits"
test ! -e "$FACTORY_HOME/registry/login.json"
echo "no_login_json_exit=$?"

echo "### when: celestia login --json"
"$FACTORY_HOME/bin/celestia" login --json | tee "$EVIDENCE/tc-1.19-02-login-start.txt"
echo "### then: the answer holds state pending and the URL"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-login-start.txt" <<'PY'
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
data = document.get("data") or {}
print("status=%r code=%r" % (document.get("status"), document.get("code")))
print("state=%r" % data.get("state"))
print("url=%r" % data.get("url"))
print("url_is_authorize=%s" % str(data.get("url", "")).startswith("https://claude.com/cai/oauth/authorize"))
PY
LOGIN="$FACTORY_HOME/registry/login.json"
echo "login_json_mode=$(stat -f %Lp "$LOGIN")"
cp "$LOGIN" "$EVIDENCE/tc-1.19-02-login.json"
cat "$EVIDENCE/tc-1.19-02-login.json"
echo "calls after the start:"; cat "$CFUAT19_STATE/calls.log"

echo "### when: celestia login --code example-code --json"
"$FACTORY_HOME/bin/celestia" login --code example-code --json | tee "$EVIDENCE/tc-1.19-02-login-code.txt"
echo "### then: the answer is ok with state verified"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-login-code.txt" <<'PY'
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
data = document.get("data") or {}
print("status=%r code=%r" % (document.get("status"), document.get("code")))
print("state=%r message=%r" % (data.get("state"), document.get("message")))
PY
echo "### then: the stand-in's call log"
cp "$CFUAT19_STATE/calls.log" "$EVIDENCE/tc-1.19-02-calls.log"
cat "$EVIDENCE/tc-1.19-02-calls.log"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-calls.log" <<'PY'
import sys
lines = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
statuses = [index for index, line in enumerate(lines) if line.startswith("auth status")]
codes = [index for index, line in enumerate(lines) if "code=" in line]
print("statuses=%r code_lines=%r" % ([lines[i] for i in statuses], [lines[i] for i in codes]))
print("second_status_after_code=%s" % (len(statuses) >= 3 and len(codes) == 1 and statuses[-1] > codes[0]))
print("last_status_logged_in=%s" % lines[statuses[-1]].endswith("loggedIn=true"))
PY
echo "### then: login.json is gone and the child ended"
test ! -e "$LOGIN"
echo "login_json_gone_exit=$?"
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-02-child.txt" 2>&1
echo "pgrep_exit=$? (1 = no child)"
cat "$EVIDENCE/tc-1.19-02-child.txt"

echo "### when: celestia start (past the login gate)"
cd "$PRODUCT_ROOT" || exit 1
"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json > "$EVIDENCE/tc-1.19-02-start.txt" 2>&1
echo "start_exit=$?"
cat "$EVIDENCE/tc-1.19-02-start.txt"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-start.txt" <<'PY'
import json, sys
raw = open(sys.argv[1], encoding="utf-8").read().strip()
document = json.loads(raw.splitlines()[0])
print("start_status=%r start_code=%r" % (document.get("status"), document.get("code")))
print("start_past_login_gate=%s" % (document.get("code") != "CF612"))
print("start_message=%s" % document.get("message"))
PY
echo "tmux windows:"; tmux -L celestia list-windows -t factory -F '#{window_name}' | tee "$EVIDENCE/tc-1.19-02-windows.txt"
echo "sessions: $(cat "$FACTORY_HOME/registry/sessions.json" 2>/dev/null || echo absent)"
echo "factory root: $(ls -d "$FACTORY_HOME/gate/state/.factory" 2>/dev/null || echo absent)"

echo "### cleanup"
kill "$RUNNER_PID" 2>/dev/null || true
sleep 1
tmux -L celestia kill-server 2>/dev/null || true
pkill -f "/tmp/cfuat-19/tools/claude" 2>/dev/null || true
echo "cleanup done"
