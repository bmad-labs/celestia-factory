#!/bin/sh
# TC-1.19-02 on the UAT guest, commands as written in the case.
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
  "$RUNTIME_DIR/config/factory.toml"
grep -E "^(budget_usd_per_day|open_browser|login_timeout_min|claude_code_version)" "$RUNTIME_DIR/config/factory.toml" > "$EVIDENCE/tc-1.19-02-config.txt"
cat "$EVIDENCE/tc-1.19-02-config.txt"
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
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status

echo "### preconditions"
"$FACTORY_HOME/bin/celestia" status; echo "pre_status_exit=$?"
test ! -e "$LOGIN"; echo "pre_no_login_json_exit=$?"
test -x "$CLAUDE"; echo "pre_standin_exec_exit=$?"
"$CLAUDE" --version; echo "standin_version_exit=$?"

echo "### when: celestia login --json"
"$FACTORY_HOME/bin/celestia" login --json \
  | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-02-login-ok.txt"
echo "login_pipe_exit=$?"

echo "### then: state pending and redacted authorize URL"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); x=d["data"]; assert x["state"]=="pending" and x["url"].startswith("https://claude.com/cai/oauth/authorize?<redacted>"); print("pending-url-ok")' "$RUN_DIR/evidence/tc-1.19-02-login-ok.txt"
echo "pending_check_exit=$?"

echo "### observe: registry/login.json mode and keys (never copied raw)"
python3 - "$LOGIN" > "$EVIDENCE/tc-1.19-02-login-file-check.txt" <<'PY'
import json, os, stat, sys
path = sys.argv[1]
document = json.load(open(path))
mode = stat.S_IMODE(os.stat(path).st_mode)
print("login_json_mode=%o" % mode)
print("keys=%s" % sorted(document))
print("state=%s" % document["state"])
print("has_authorize_url=%s" % document["url"].startswith("https://claude.com/cai/oauth/authorize?"))
print("no_control=%s" % (not any(ord(c) < 32 or ord(c) == 127 for c in document["url"])))
assert mode == 0o600 and sorted(document) == ["deadline", "started_at", "state", "url"] and document["state"] == "pending"
print("login-file-mode-keys-ok")
PY
echo "login_file_observe_exit=$?"
cat "$EVIDENCE/tc-1.19-02-login-file-check.txt"

echo "### when: celestia login --code example-code --json"
"$FACTORY_HOME/bin/celestia" login --code example-code --json \
  | tee "$RUN_DIR/evidence/tc-1.19-02-code.txt"
echo "code_pipe_exit=$?"

echo "### then: answer is ok with state verified"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["code"]=="CF000" and d["data"]["state"]=="verified"; print("verified-ok")' "$RUN_DIR/evidence/tc-1.19-02-code.txt"
echo "verified_check_exit=$?"

echo "### and: claude auth status read again after the code, loggedIn: true"
cp "$CFUAT19_STATE/calls.log" "$EVIDENCE/tc-1.19-02-calls.log"
cat "$EVIDENCE/tc-1.19-02-calls.log"
python3 -c 'import sys; l=[x.strip() for x in open(sys.argv[1]) if x.strip()]; s=[i for i,x in enumerate(l) if x.startswith("auth status")]; c=[i for i,x in enumerate(l) if "code=" in x]; assert len(s)>=2 and c and s[-1]>c[0] and l[s[-1]].endswith("loggedIn=true"); print("status-after-code-ok")' "$CFUAT19_STATE/calls.log"
echo "status_after_code_check_exit=$?"

echo "### and: registry/login.json is gone and the login child ended"
test ! -e "$LOGIN"; echo "login_json_gone_exit=$?"
pgrep -fl "claude auth login" > "$EVIDENCE/tc-1.19-02-child-after.txt" 2>&1; echo "pgrep_exit=$? (1=no child)"
cat "$EVIDENCE/tc-1.19-02-child-after.txt"
find "$EVIDENCE" -name 'login.json' -print > "$EVIDENCE/tc-1.19-02-evidence-login-json.txt"; echo "evidence_login_json_count=$(wc -l < "$EVIDENCE/tc-1.19-02-evidence-login-json.txt" | tr -d ' ')"

echo "### when: celestia start <blueprint>"
cd "$PRODUCT_ROOT" || exit 1
"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json \
  | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-02-start.txt"
echo "start_pipe_exit=$?"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); m=d.get("message") or ""; print("start_status=%s" % d.get("status")); print("start_code=%s" % d.get("code")); print("start_message=%s" % m); assert d.get("code") != "CF612" and "not logged in" not in m; print("past-login-gate-ok")' "$RUN_DIR/evidence/tc-1.19-02-start.txt"
echo "start_check_exit=$?"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$EVIDENCE/tc-1.19-02-windows.txt"; cat "$EVIDENCE/tc-1.19-02-windows.txt"
if test ! -e "$FACTORY_HOME/registry/sessions.json"; then echo "sessions.json absent" > "$EVIDENCE/tc-1.19-02-sessions.txt"; else cat "$FACTORY_HOME/registry/sessions.json" > "$EVIDENCE/tc-1.19-02-sessions.txt"; fi
cat "$EVIDENCE/tc-1.19-02-sessions.txt"
echo "### done"
