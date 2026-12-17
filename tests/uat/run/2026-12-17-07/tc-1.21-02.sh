export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-12-17-07"
mkdir -p "$RUN_DIR/evidence"
CHECKS="$RUN_DIR/evidence/tc-1.21-02-checks.txt"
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
  -e 's|^open_browser = true|open_browser = false|' \
  -e 's|^login_timeout_min = 10.*$|login_timeout_min = 1|' \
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
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
export PATH="$CELESTIA_ROOT/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export CFUAT19_STATE
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat \
  > "$RUN_DIR/evidence/tc-1.21-02-runner.log" 2>&1 &
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status
say "setup-wait-until-rc=$?"

# Preconditions
"$FACTORY_HOME/bin/celestia" status >/dev/null; say "pre-status-rc=$?"
test ! -e "$FACTORY_HOME/registry/login.json" && say "pre-no-login-ok"
"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version
grep -q '^open_browser = false' "$RUNTIME_DIR/config/factory.toml" && grep -q '^login_timeout_min = 1$' "$RUNTIME_DIR/config/factory.toml" && echo config-ok | tee -a "$CHECKS"
test -x "$CELESTIA_ROOT/bin/pbpaste" && test -x "$CELESTIA_ROOT/bin/open" && echo standins-ok | tee -a "$CHECKS"
test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo no-read-yet | tee -a "$CHECKS"

# ---- Part A ----
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'baseline-21-old' > "$CFUAT19_STATE/pbpaste/1"
printf 'prose-21-marker with words' > "$CFUAT19_STATE/pbpaste/last"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log"
( "$FACTORY_HOME/bin/celestia" login --clipboard \
    > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"; echo "$?" > "$CFUAT19_STATE/exit" ) &
HELPER_PID=$!

"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 20 1 -- grep -qF 'The clipboard value is not a code; still waiting.' "$CFUAT19_STATE/raw.out"
say "A-wait-line-rc=$?"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 20 1 -- sh -c 'test "$(cat "$CFUAT19_STATE/pbpaste/count")" -ge 4'
say "A-wait-count-rc=$?"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-02-waiting.out"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-02-waiting-calls.log"

python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe clipboard value is not a code; still waiting.\n"; assert got==want, repr(got); print("waiting-once-ok")' "$RUN_DIR/evidence/tc-1.21-02-waiting.out" 2>&1 | tee -a "$CHECKS"
say "A-waiting-once-rc=$?"
test "$(cat "$CFUAT19_STATE/pbpaste.calls" | wc -l | tr -d ' ')" -ge 4 && echo repeated-poll-ok | tee -a "$CHECKS"
test "$(wc -l < "$RUN_DIR/evidence/tc-1.21-02-waiting.out" | tr -d ' ')" = 3 && echo waiting-lines-ok | tee -a "$CHECKS"
if grep -q '^auth login code=' "$RUN_DIR/evidence/tc-1.21-02-waiting-calls.log"; then echo FAIL; else echo no-code-sent-ok; fi | tee -a "$CHECKS"

"$FACTORY_HOME/bin/celestia" login --cancel --json > "$CFUAT19_STATE/cancel.out" 2>&1
say "A-cancel-rc=$?"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- sh -c 'test -f "$CFUAT19_STATE/exit"'
say "A-wait-exit-rc=$?"
wait "$HELPER_PID" 2>/dev/null || true
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-02-non-code.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-02-non-code.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-02-exit.txt"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-02-calls.log"

test "$(cat "$RUN_DIR/evidence/tc-1.21-02-exit.txt")" = 3 && echo exit-three-ok | tee -a "$CHECKS"
python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe clipboard value is not a code; still waiting.\nThe login ended.\n"; assert got==want, repr(got); print("ended-stdout-ok")' "$RUN_DIR/evidence/tc-1.21-02-non-code.out" 2>&1 | tee -a "$CHECKS"
say "A-ended-stdout-rc=$?"
test ! -s "$RUN_DIR/evidence/tc-1.21-02-non-code.err" && echo stderr-empty-ok | tee -a "$CHECKS"
test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok | tee -a "$CHECKS"
if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi | tee -a "$CHECKS"
if grep -q '^auth login code=' "$RUN_DIR/evidence/tc-1.21-02-calls.log"; then echo FAIL; else echo no-code-ever-sent-ok; fi | tee -a "$CHECKS"
test ! -e "$CFUAT19_STATE/open.log" && echo no-open-ok | tee -a "$CHECKS"
if grep -q 'baseline-21-old\|prose-21-marker' "$RUN_DIR/evidence/tc-1.21-02-non-code.out" "$RUN_DIR/evidence/tc-1.21-02-non-code.err" "$RUN_DIR/evidence/tc-1.21-02-calls.log" "$RUN_DIR/evidence/tc-1.21-02-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'baseline-21-old\|prose-21-marker' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo non-code-secret-absent-ok; fi | tee -a "$CHECKS"

# ---- Part B ----
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'baseline-21-timeout' > "$CFUAT19_STATE/pbpaste/1"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log"

( "$FACTORY_HOME/bin/celestia" login --clipboard \
    > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"; echo "$?" > "$CFUAT19_STATE/exit" ) &
HELPER_PID=$!
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 15 1 -- test -e "$FACTORY_HOME/registry/login.json"
say "B-wait-login-rc=$?"
python3 - "$FACTORY_HOME/registry/login.json" <<'PY' > "$RUN_DIR/evidence/tc-1.21-02-login-file-state.txt"
import json, sys
document = json.load(open(sys.argv[1]))
print("state=%s" % document["state"])
print("keys=%s" % sorted(document))
print("has_authorize_url=%s" % document["url"].startswith("https://claude.com/cai/oauth/authorize?"))
PY
if ! "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 120 2 -- sh -c 'test -f "$CFUAT19_STATE/exit"'; then
  kill "$HELPER_PID" 2>/dev/null || true
fi
say "B-wait-exit-rc=$?"
wait "$HELPER_PID" 2>/dev/null || true
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-02-ended.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-02-ended.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-02-ended-exit.txt"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-02-ended-calls.log"

grep -qx 'state=pending' "$RUN_DIR/evidence/tc-1.21-02-login-file-state.txt" && grep -qx 'has_authorize_url=True' "$RUN_DIR/evidence/tc-1.21-02-login-file-state.txt" && echo login-pending-ok | tee -a "$CHECKS"
test "$(cat "$RUN_DIR/evidence/tc-1.21-02-ended-exit.txt")" = 3 && echo ended-exit-three-ok | tee -a "$CHECKS"
python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe login ended.\n"; assert got==want, repr(got); print("timeout-ended-ok")' "$RUN_DIR/evidence/tc-1.21-02-ended.out" 2>&1 | tee -a "$CHECKS"
say "B-timeout-ended-rc=$?"
test ! -s "$RUN_DIR/evidence/tc-1.21-02-ended.err" && echo ended-stderr-empty-ok | tee -a "$CHECKS"
test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok | tee -a "$CHECKS"
if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi | tee -a "$CHECKS"
if grep -q '^auth login code=' "$RUN_DIR/evidence/tc-1.21-02-ended-calls.log"; then echo FAIL; else echo no-code-sent-ok; fi | tee -a "$CHECKS"
if grep -qF 'The clipboard value is not a code; still waiting.' "$RUN_DIR/evidence/tc-1.21-02-ended.out"; then echo FAIL; else echo no-not-a-code-line-ok; fi | tee -a "$CHECKS"
if grep -q 'baseline-21-timeout' "$RUN_DIR/evidence/tc-1.21-02-ended.out" "$RUN_DIR/evidence/tc-1.21-02-ended.err" "$RUN_DIR/evidence/tc-1.21-02-ended-calls.log" "$RUN_DIR/evidence/tc-1.21-02-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'baseline-21-timeout' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo ended-secret-absent-ok; fi | tee -a "$CHECKS"
test "$(grep -lrE 'client_id=|code_challenge=' "$RUN_DIR/evidence/"tc-1.21-02-* | wc -l | tr -d ' ')" = 0 && echo url-query-absent-ok | tee -a "$CHECKS"

# Cleanup
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
pkill -f "$CELESTIA_ROOT/tools/claude" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$CELESTIA_ROOT"
say "cleanup-done"
