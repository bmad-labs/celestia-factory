#!/bin/sh
# TC-1.19-01 on the UAT guest, commands as written in the case.
set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-12-17-03"
export EVIDENCE="$RUN_DIR/evidence"
export CELESTIA_ROOT="$HOME/.celestia"
export FACTORY_HOME="$CELESTIA_ROOT/uat-cf19"
export RUNTIME_DIR="$RUN_DIR/runtime"
export PRODUCT_ROOT="$RUN_DIR/product"
mkdir -p "$EVIDENCE" "$RUN_DIR"

echo "### preconditions"
test -d "$PROJECT_ROOT/runtime/celestia"; echo "pre_runtime_tree_exit=$?"
test ! -e "$FACTORY_HOME"; echo "pre_home_absent_exit=$?"
"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version; echo "pre_pin_version_exit=$?"
tail -1 "$CELESTIA_ROOT/tools/claude/2.1.308/smoke-test.jsonl" | grep -q '"passed": true'; echo "pre_smoke_passed_exit=$?"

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
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/runner.log" 2>&1 &
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-1.19-01-windows-before.txt"
test ! -e "$FACTORY_HOME/claude/settings.json"; echo "setup_no_settings_exit=$?"
test -f "$RUNTIME_DIR/config/quality.toml"; echo "pre_quality_toml_exit=$?"
test -d "$PRODUCT_ROOT/blueprint/architecture/designs"; echo "pre_blueprint_exit=$?"
grep -E "^(budget_usd_per_day|open_browser|claude_code_version|login_timeout_min)" "$RUNTIME_DIR/config/factory.toml" > "$EVIDENCE/tc-1.19-01-config.txt"
cat "$EVIDENCE/tc-1.19-01-config.txt"
echo "windows-before:"; cat "$RUN_DIR/evidence/tc-1.19-01-windows-before.txt"

echo "### given: claude auth status --json in the fresh config dir"
CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CELESTIA_ROOT/tools/claude/2.1.308/claude" auth status --json > "$EVIDENCE/tc-1.19-01-auth-status-before.txt" 2>&1
echo "auth_status_before_exit=$?"
cat "$EVIDENCE/tc-1.19-01-auth-status-before.txt"
test ! -e "$FACTORY_HOME/claude/settings.json"; echo "given_no_settings_exit=$?"

echo "### when: celestia start"
cd "$PRODUCT_ROOT" && "$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json \
  | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-01-cf612.txt"
echo "start_pipe_exit=$?"

echo "### then: refused CF612 with redacted URL and code hint"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); m=d["message"]; assert d["status"]=="refused" and d["code"]=="CF612"; assert "https://claude.com/cai/oauth/authorize?<redacted>" in m and "celestia login --code <code>" in m; assert "client_id=" not in m and "code_challenge=" not in m; print("cf612-ok")' "$RUN_DIR/evidence/tc-1.19-01-cf612.txt"
echo "cf612_check_exit=$?"

echo "### and: registry/login.json mode and keys"
stat -f %Lp "$FACTORY_HOME/registry/login.json" | tee "$RUN_DIR/evidence/tc-1.19-01-login-mode.txt"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert sorted(d)==["deadline","started_at","state","url"] and d["state"]=="pending" and d["deadline"]>d["started_at"]; assert d["url"].startswith("https://claude.com/cai/oauth/authorize?") and not any(ord(c)<32 or ord(c)==127 for c in d["url"]); print("login-file-ok")' "$FACTORY_HOME/registry/login.json" | tee "$RUN_DIR/evidence/tc-1.19-01-login-check.txt"
echo "login_file_check_exit=$?"

echo "### and: no tmux window opened"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-1.19-01-windows-after.txt"
diff "$RUN_DIR/evidence/tc-1.19-01-windows-before.txt" "$RUN_DIR/evidence/tc-1.19-01-windows-after.txt"
echo "windows_diff_exit=$?"
echo "windows-after:"; cat "$RUN_DIR/evidence/tc-1.19-01-windows-after.txt"

echo "### and: no session.started record / no session"
{ test ! -d "$FACTORY_HOME/gate/state/.factory" && echo ".factory absent"; } > "$RUN_DIR/evidence/tc-1.19-01-session-started.txt"
if test ! -e "$FACTORY_HOME/registry/sessions.json"; then echo "sessions.json absent" >> "$RUN_DIR/evidence/tc-1.19-01-session-started.txt"; else cat "$FACTORY_HOME/registry/sessions.json" >> "$RUN_DIR/evidence/tc-1.19-01-session-started.txt"; fi
cat "$RUN_DIR/evidence/tc-1.19-01-session-started.txt"
echo "### done"
