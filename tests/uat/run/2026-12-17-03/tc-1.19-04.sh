#!/bin/sh
# TC-1.19-04 on the UAT guest, commands as written in the case.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-12-17-03"
export EVIDENCE="$RUN_DIR/evidence"
export CELESTIA_ROOT="$RUN_DIR/cfuat-19"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$CELESTIA_ROOT/runtime"
export PRODUCT_ROOT="$RUN_DIR/product"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
CLAUDE="$CELESTIA_ROOT/tools/claude/2.1.308/claude"
LOGIN="$FACTORY_HOME/registry/login.json"
mkdir -p "$EVIDENCE" "$RUN_DIR"

echo "### setup"
rm -rf "$CELESTIA_ROOT" "$PRODUCT_ROOT"
mkdir -p "$FACTORY_HOME/bin" "$CFUAT19_STATE" "$CELESTIA_ROOT/tools/claude/2.1.308"
cp "$PROJECT_ROOT/tests/uat/run/2026-11-10-02/standin-02-claude.py" "$CLAUDE"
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
grep -E "^(login_timeout_min|open_browser|claude_code_version|budget_usd_per_day)" "$RUNTIME_DIR/config/factory.toml" > "$EVIDENCE/tc-1.19-04-config.txt"
cat "$EVIDENCE/tc-1.19-04-config.txt"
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
"$CLAUDE" --version | tee "$EVIDENCE/tc-1.19-04-standin-version.txt"
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$EVIDENCE/runner.log" 2>&1 &
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status

echo "### preconditions"
grep "^login_timeout_min = 1$" "$RUNTIME_DIR/config/factory.toml"; echo "pre_timeout_grep_exit=$?"
test ! -e "$LOGIN"; echo "pre_no_login_json_exit=$?"
test -x "$CLAUDE"; echo "pre_standin_exec_exit=$?"

echo "### given: a login that waits for a code"
"$FACTORY_HOME/bin/celestia" login --json \
  | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-04-login-start.txt"
echo "login_start_pipe_exit=$?"
DEADLINE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["deadline"])' "$LOGIN")
echo "deadline=$DEADLINE"
python3 - "$LOGIN" <<'PY'
import json, os, stat, sys
path = sys.argv[1]
document = json.load(open(path))
mode = stat.S_IMODE(os.stat(path).st_mode)
print("login_json_mode=%o" % mode)
print("keys=%s" % sorted(document))
print("state=%s" % document["state"])
print("started_at=%s deadline=%s" % (document["started_at"], document["deadline"]))
print("has_authorize_url=%s" % document["url"].startswith("https://claude.com/cai/oauth/authorize?"))
print("no_control=%s" % (not any(ord(c) < 32 or ord(c) == 127 for c in document["url"])))
PY
pgrep -fl "claude auth login" | tee "$EVIDENCE/tc-1.19-04-child-before.txt"

echo "### when: nobody answers for more than login_timeout_min (wait past the deadline)"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- python3 -c 'import datetime,sys; d=datetime.datetime.fromisoformat(sys.argv[1].replace("Z","+00:00")); sys.exit(0 if datetime.datetime.now(datetime.timezone.utc) > d + datetime.timedelta(seconds=5) else 1)' "$DEADLINE"
echo "wait_past_deadline_exit=$?"
python3 -c 'import datetime; print("now_utc=%s" % datetime.datetime.now(datetime.timezone.utc).isoformat())'
test -e "$LOGIN"; echo "login_json_exists_after_deadline=$? (0=yes, 1=gone)"
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-04-child-after-deadline.txt" 2>&1; echo "pgrep_after_deadline_exit=$? (1=no child)"
cat "$EVIDENCE/tc-1.19-04-child-after-deadline.txt"

echo "### then: the next celestia login --code <code> answers CF612"
"$FACTORY_HOME/bin/celestia" login --code stale-code --json | tee "$RUN_DIR/evidence/tc-1.19-04-timeout-code.txt"
echo "timeout_code_pipe_exit=$?"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["code"]=="CF612" and d["message"]=="No login waits; run " + chr(96) + "celestia login" + chr(96) + " first"; print("timeout-code-ok")' "$RUN_DIR/evidence/tc-1.19-04-timeout-code.txt"
echo "timeout_code_check_exit=$?"

echo "### and: the child is stopped and registry/login.json is gone"
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-04-child-after-timeout.txt" 2>&1; echo "pgrep_after_timeout_exit=$? (1=no child)"
cat "$EVIDENCE/tc-1.19-04-child-after-timeout.txt"
test ! -e "$LOGIN"; echo "login_json_gone_after_timeout_exit=$?"

echo "### and: celestia start still answers CF612 and launches no session"
cd "$PRODUCT_ROOT" || exit 1
"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json \
  | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-04-start.txt"
echo "start_pipe_exit=$?"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["code"]=="CF612"; print("start-still-cf612-ok")' "$RUN_DIR/evidence/tc-1.19-04-start.txt"
echo "start_cf612_check_exit=$?"
if test ! -e "$FACTORY_HOME/registry/sessions.json"; then echo "sessions.json absent" > "$EVIDENCE/tc-1.19-04-sessions.txt"; else cat "$FACTORY_HOME/registry/sessions.json" > "$EVIDENCE/tc-1.19-04-sessions.txt"; fi
cat "$EVIDENCE/tc-1.19-04-sessions.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$EVIDENCE/tc-1.19-04-windows.txt"; cat "$EVIDENCE/tc-1.19-04-windows.txt"

echo "### when: a new login waits and the User runs celestia login --cancel"
"$FACTORY_HOME/bin/celestia" login --json \
  | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-04-login-again.txt"
echo "login_again_pipe_exit=$?"
pgrep -fl "claude auth login" | tee "$EVIDENCE/tc-1.19-04-child-again.txt"
"$FACTORY_HOME/bin/celestia" login --cancel --json \
  | tee "$RUN_DIR/evidence/tc-1.19-04-cancel.txt"
echo "cancel_pipe_exit=$?"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["data"]["state"]=="none"; print("cancel-ok")' "$RUN_DIR/evidence/tc-1.19-04-cancel.txt"
echo "cancel_check_exit=$?"
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-04-child-after-cancel.txt" 2>&1; echo "pgrep_after_cancel_exit=$? (1=no child)"
cat "$EVIDENCE/tc-1.19-04-child-after-cancel.txt"
test ! -e "$LOGIN"; echo "login_json_gone_after_cancel_exit=$?"
echo "### done"
