export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-12-17-07"
mkdir -p "$RUN_DIR/evidence"
CHECKS="$RUN_DIR/evidence/tc-1.21-01-checks.txt"
: > "$CHECKS"
say() { printf '%s\n' "$*" | tee -a "$CHECKS"; }

# Setup
export CELESTIA_ROOT="$RUN_DIR/cfuat-21"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$CELESTIA_ROOT/runtime"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
mkdir -p "$FACTORY_HOME/bin" "$CELESTIA_ROOT/bin" "$CFUAT19_STATE/pbpaste" \
  "$CELESTIA_ROOT/tools/claude/2.1.308" "$RUN_DIR/evidence"
cp "$PROJECT_ROOT/tests/uat/run/2026-11-10-02/standin-02-claude.py" \
  "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
chmod 755 "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
printf '{"pin": "2.1.308", "passed": true}\n' > "$CELESTIA_ROOT/tools/claude/2.1.308/smoke-test.jsonl"
cp -R "$PROJECT_ROOT/runtime" "$RUNTIME_DIR"
cp "$PROJECT_ROOT/installer/presets/node/quality.toml" "$RUNTIME_DIR/config/quality.toml"
sed -i '' \
  -e 's|^budget_usd_per_day = ""|budget_usd_per_day = 20|' \
  -e "s|^user_priorities_path = \"\"|user_priorities_path = \"$CELESTIA_ROOT/priorities.md\"|" \
  -e 's|^user_github_login = ""|user_github_login = "acme"|' \
  -e 's|^github_app_id = ""|github_app_id = 1|' \
  -e 's|^github_installation_id = ""|github_installation_id = 1|' \
  -e 's|^board_project_number = ""|board_project_number = 1|' \
  "$RUNTIME_DIR/config/factory.toml"
printf '# Priorities\n' > "$CELESTIA_ROOT/priorities.md"
cat > "$CELESTIA_ROOT/bin/pbpaste" <<'SH'
#!/bin/sh
STATE="${CFUAT19_STATE:?}"
dir="$STATE/pbpaste"
mkdir -p "$dir"
n=0
test -f "$dir/count" && n=$(cat "$dir/count")
n=$((n + 1))
printf '%s\n' "$n" > "$dir/count"
printf '%s\n' "$n" >> "$STATE/pbpaste.calls"
if test -f "$dir/$n"; then
  cat "$dir/$n"
elif test -f "$dir/last"; then
  cat "$dir/last"
fi
SH
cat > "$CELESTIA_ROOT/bin/open" <<'SH'
#!/bin/sh
printf '%s\n' "$*" | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' >> "${CFUAT19_STATE:?}/open.log"
SH
chmod 755 "$CELESTIA_ROOT/bin/pbpaste" "$CELESTIA_ROOT/bin/open"
printf 'old-code' > "$CFUAT19_STATE/pbpaste/1"
printf '  example-code-21\n' > "$CFUAT19_STATE/pbpaste/2"
printf '  example-code-21\n' > "$CFUAT19_STATE/pbpaste/last"
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
export PATH="$CELESTIA_ROOT/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export CFUAT19_STATE
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat \
  > "$RUN_DIR/evidence/tc-1.21-01-runner.log" 2>&1 &
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status
say "setup-wait-until-rc=$?"

# Preconditions
"$FACTORY_HOME/bin/celestia" status >/dev/null; say "pre-status-rc=$?"
test ! -e "$FACTORY_HOME/registry/login.json" && say "pre-no-login-ok"
"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version
grep -q '^open_browser = true' "$RUNTIME_DIR/config/factory.toml" && say "pre-open-browser-true-ok"
test -x "$CELESTIA_ROOT/bin/pbpaste" && test -x "$CELESTIA_ROOT/bin/open" && test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo standins-ok | tee -a "$CHECKS"
test -f "$CFUAT19_STATE/pbpaste/1" && test -f "$CFUAT19_STATE/pbpaste/2" && echo scripted-ok | tee -a "$CHECKS"

# Given already arranged by Setup (logged out, no login waits, baseline old-code, open_browser true)

# When
"$FACTORY_HOME/bin/celestia" login --clipboard \
  > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"
echo "$?" > "$CFUAT19_STATE/exit"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-01-clipboard.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-01-clipboard.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-01-exit.txt"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-01-calls.log"
cp "$CFUAT19_STATE/open.log" "$RUN_DIR/evidence/tc-1.21-01-open.log"
cp "$CFUAT19_STATE/pbpaste.calls" "$RUN_DIR/evidence/tc-1.21-01-pbpaste-calls.txt"
say "when-rc=$(cat "$CFUAT19_STATE/exit")"

# Then
test "$(cat "$RUN_DIR/evidence/tc-1.21-01-exit.txt")" = 0 && echo exit-ok | tee -a "$CHECKS"
python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Waiting for you to click Copy code\u2026\nClaude Code is logged in.\n"; assert got==want, repr(got); print("stdout-ok")' "$RUN_DIR/evidence/tc-1.21-01-clipboard.out" 2>&1 | tee -a "$CHECKS"
say "stdout-check-rc=$?"
test ! -s "$RUN_DIR/evidence/tc-1.21-01-clipboard.err" && echo stderr-empty-ok | tee -a "$CHECKS"
test "$(wc -l < "$RUN_DIR/evidence/tc-1.21-01-open.log" | tr -d ' ')" = 1 && grep -q '^https://claude.com/cai/oauth/authorize?<redacted>$' "$RUN_DIR/evidence/tc-1.21-01-open.log" && echo open-once-ok | tee -a "$CHECKS"
test "$(cat "$CFUAT19_STATE/pbpaste/count")" = 2 && echo reads-two-ok | tee -a "$CHECKS"
python3 - "$CFUAT19_STATE/calls.log" <<'PY' 2>&1 | tee -a "$CHECKS"
import sys
lines = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
codes = [line for line in lines if line.startswith("auth login code=")]
starts = [line for line in lines if line == "auth login start"]
statuses = [line for line in lines if line.startswith("auth status ")]
assert codes == ["auth login code=example-code-21"], codes
assert len(starts) == 1, starts
assert statuses[0] == "auth status loggedIn=false" and statuses[-1] == "auth status loggedIn=true", statuses
assert not any("old-code" in line for line in lines), lines
print("code-once-ok")
PY
say "code-once-check-rc=$?"
grep -qx 'auth login code=<redacted>' "$RUN_DIR/evidence/tc-1.21-01-calls.log" && echo calls-redacted-ok | tee -a "$CHECKS"
test ! -e "$FACTORY_HOME/registry/login.json" && echo login-cleared-ok | tee -a "$CHECKS"
if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi | tee -a "$CHECKS"
if grep -q 'example-code-21\|old-code' "$RUN_DIR/evidence/tc-1.21-01-clipboard.out" "$RUN_DIR/evidence/tc-1.21-01-clipboard.err" "$RUN_DIR/evidence/tc-1.21-01-calls.log" "$RUN_DIR/evidence/tc-1.21-01-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'example-code-21\|old-code' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo secret-absent-ok; fi | tee -a "$CHECKS"
test "$(grep -lrE 'client_id=|code_challenge=' "$RUN_DIR/evidence/"tc-1.21-01-* | wc -l | tr -d ' ')" = 0 && echo url-query-absent-ok | tee -a "$CHECKS"

# Cleanup
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
pkill -f "$CELESTIA_ROOT/tools/claude" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$CELESTIA_ROOT"
say "cleanup-done"
