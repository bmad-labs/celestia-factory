#!/bin/sh
# TC-1.19-02 rerun on the UAT guest: the pasted code verifies the login and clears the pending state.
# A stand-in `claude` sits in the scratch tools folder and prints the URL as an OSC-8 hyperlink, like
# Claude Code 2.1.308 does. The runner and the CLI are the real ones; every scratch tree is under
# /tmp/cfuat-19, so the run folder keeps only its evidence.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-11-10-02"
export EVIDENCE="$RUN_DIR/evidence"
export CELESTIA_ROOT="/tmp/cfuat-19"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$CELESTIA_ROOT/runtime-login"
export PRODUCT_ROOT="$CELESTIA_ROOT/product"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
CLAUDE="$CELESTIA_ROOT/tools/claude/2.1.308/claude"
LOGIN="$FACTORY_HOME/registry/login.json"

echo "### setup"
rm -rf "$CELESTIA_ROOT"
mkdir -p "$FACTORY_HOME/bin" "$CFUAT19_STATE" "$CELESTIA_ROOT/tools/claude/2.1.308" "$EVIDENCE"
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
grep -E "^(budget_usd_per_day|open_browser|login_timeout_min|claude_code_version) " "$RUNTIME_DIR/config/factory.toml" \
  | tee "$EVIDENCE/tc-1.19-02-config.txt"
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
"$CLAUDE" --version | tee "$EVIDENCE/tc-1.19-02-standin-version.txt"
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$EVIDENCE/runner.log" 2>&1 &
RUNNER_PID=$!
echo "runner_pid=$RUNNER_PID" | tee "$EVIDENCE/tc-1.19-02-runner-pid.txt"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
for _ in $(seq 1 30); do
  "$FACTORY_HOME/bin/celestia" status > /dev/null 2>&1 && break
  sleep 1
done

echo "### precondition: the runner answers"
"$FACTORY_HOME/bin/celestia" status | tee "$EVIDENCE/tc-1.19-02-status.txt"
echo "status_exit=$?"
echo "### precondition: no login waits"
test ! -e "$LOGIN"
echo "no_login_json_exit=$?"

echo "### when: celestia login --json"
"$FACTORY_HOME/bin/celestia" login --json > "$EVIDENCE/tc-1.19-02-login-start.txt" 2>&1
echo "login_exit=$?"
cat "$EVIDENCE/tc-1.19-02-login-start.txt"

echo "### then: the answer holds state pending and the authorize URL"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-login-start.txt" <<'PY' | tee "$EVIDENCE/tc-1.19-02-login-answer-check.txt"
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
data = document.get("data") or {}
url = data.get("url") or ""
print("status=%r code=%r" % (document.get("status"), document.get("code")))
print("state=%r" % data.get("state"))
print("url=%r" % url)
print("url_length=%d" % len(url))
print("url_copies=%d" % url.count("https://claude.com"))
print("url_control_bytes=%r" % [c for c in url if ord(c) < 0x20 or ord(c) == 0x7f])
print("message=%r" % document.get("message"))
print("message_copies=%d" % (document.get("message") or "").count("https://claude.com"))
print("answer_state_pending=%s" % (data.get("state") == "pending"))
print("answer_url_is_authorize=%s" % url.startswith("https://claude.com/cai/oauth/authorize"))
PY

echo "### then: registry/login.json, mode 0600, one clean URL"
echo "login_json_mode=$(stat -f %Lp "$LOGIN")"
cp "$LOGIN" "$EVIDENCE/tc-1.19-02-login.json"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-login.json" "$EVIDENCE/tc-1.19-02-login-start.txt" <<'PY' | tee "$EVIDENCE/tc-1.19-02-login-json-check.txt"
import json, sys
raw = open(sys.argv[1], "rb").read()
document = json.loads(raw.decode("utf-8"))
answer = json.load(open(sys.argv[2], encoding="utf-8"))
url = document.get("url") or ""
print("keys=%r" % sorted(document))
print("state=%r" % document.get("state"))
print("started_at=%r deadline=%r" % (document.get("started_at"), document.get("deadline")))
print("url=%r" % url)
print("url_length=%d" % len(url))
print("url_copies=%d" % url.count("https://claude.com"))
print("url_control_bytes=%r" % [c for c in url if ord(c) < 0x20 or ord(c) == 0x7f])
print("file_control_bytes=%r" % [b for b in raw if b < 0x20 and b not in (0x0a, 0x0d) or b == 0x7f])
print("url_matches_answer=%s" % (url == (answer.get("data") or {}).get("url")))
print("one_clean_url=%s" % (url.count("https://claude.com") == 1 and not [c for c in url if ord(c) < 0x20 or ord(c) == 0x7f]))
PY
echo "calls after the start:"; cat "$CFUAT19_STATE/calls.log" | tee "$EVIDENCE/tc-1.19-02-calls-after-start.log"
echo "child before the code:"
pgrep -fl "cfuat-19/tools/claude" | tee "$EVIDENCE/tc-1.19-02-child-before.txt"

echo "### when: celestia login --code example-code --json"
"$FACTORY_HOME/bin/celestia" login --code example-code --json > "$EVIDENCE/tc-1.19-02-login-code.txt" 2>&1
echo "code_exit=$?"
cat "$EVIDENCE/tc-1.19-02-login-code.txt"

echo "### then: the answer is ok with state verified"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-login-code.txt" <<'PY' | tee "$EVIDENCE/tc-1.19-02-code-answer-check.txt"
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
data = document.get("data") or {}
print("status=%r code=%r" % (document.get("status"), document.get("code")))
print("state=%r message=%r" % (data.get("state"), document.get("message")))
print("answer_ok_verified=%s" % (document.get("status") == "ok" and document.get("code") == "CF000" and data.get("state") == "verified"))
PY

echo "### then: the stand-in's call log shows the code and the second status"
cp "$CFUAT19_STATE/calls.log" "$EVIDENCE/tc-1.19-02-calls.log"
cat "$EVIDENCE/tc-1.19-02-calls.log"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-calls.log" <<'PY' | tee "$EVIDENCE/tc-1.19-02-calls-check.txt"
import sys
lines = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
statuses = [index for index, line in enumerate(lines) if line.startswith("auth status")]
codes = [index for index, line in enumerate(lines) if "code=" in line]
print("statuses=%r code_lines=%r" % ([lines[i] for i in statuses], [lines[i] for i in codes]))
print("code_fed=%s" % (len(codes) == 1 and lines[codes[0]].endswith("code=example-code")))
print("second_status_after_code=%s" % (len(statuses) >= 2 and len(codes) == 1 and statuses[-1] > codes[0]))
print("last_status_logged_in=%s" % lines[statuses[-1]].endswith("loggedIn=true"))
PY

echo "### then: login.json is gone and the child ended"
test ! -e "$LOGIN"
echo "login_json_gone_exit=$?"
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-02-child-after.txt" 2>&1
echo "pgrep_exit=$? (1 = no child)"
cat "$EVIDENCE/tc-1.19-02-child-after.txt"

echo "### then: the runner log holds no failure on the login path"
grep -nE "PermissionError|CF999|Traceback|Unexpected error" "$EVIDENCE/runner.log" > "$EVIDENCE/tc-1.19-02-runner-errors.txt" 2>&1
echo "runner_error_lines=$(wc -l < "$EVIDENCE/tc-1.19-02-runner-errors.txt" | tr -d ' ')"
cat "$EVIDENCE/tc-1.19-02-runner-errors.txt"
grep -n "a Claude Code login waits for its code\|login" "$EVIDENCE/runner.log" | tail -20

echo "### when: celestia start (past the login gate)"
cd "$PRODUCT_ROOT" || exit 1
"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json > "$EVIDENCE/tc-1.19-02-start.txt" 2>&1
echo "start_exit=$?"
cat "$EVIDENCE/tc-1.19-02-start.txt"
/usr/bin/python3 - "$EVIDENCE/tc-1.19-02-start.txt" <<'PY' | tee "$EVIDENCE/tc-1.19-02-start-check.txt"
import json, sys
raw = open(sys.argv[1], encoding="utf-8").read().strip()
document = json.loads(raw.splitlines()[0])
message = document.get("message") or ""
print("start_status=%r start_code=%r" % (document.get("status"), document.get("code")))
print("start_message=%s" % message)
print("start_past_login_gate=%s" % (document.get("code") != "CF612" and "not logged in" not in message))
PY
echo "tmux windows:"; tmux -L celestia list-windows -t factory -F '#{window_name}' | tee "$EVIDENCE/tc-1.19-02-windows.txt"
echo "sessions: $(cat "$FACTORY_HOME/registry/sessions.json" 2>/dev/null || echo absent)"
echo "factory root: $(ls -d "$FACTORY_HOME/gate/state/.factory" 2>/dev/null || echo absent)"
grep -rc "session.started" "$FACTORY_HOME/gate/state/.factory" > "$EVIDENCE/tc-1.19-02-session-started.txt" 2>&1
echo "session_started_grep_exit=$?"

echo "### cleanup"
kill "$RUNNER_PID" 2>/dev/null || true
sleep 1
pkill -f "/tmp/cfuat-19/tools/claude" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
echo "cleanup done"
