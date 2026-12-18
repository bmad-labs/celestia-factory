export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-12-17-07"
mkdir -p "$RUN_DIR/evidence"
CHECKS="$RUN_DIR/evidence/tc-1.21-03-checks.txt"
: > "$CHECKS"
say() { printf '%s\n' "$*" | tee -a "$CHECKS"; }

# Setup
export CELESTIA_ROOT="$RUN_DIR/cfuat-21"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$CELESTIA_ROOT/runtime"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
export CFUAT21_EXPECTED_CODE="paste-code-21"
mkdir -p "$FACTORY_HOME/bin" "$CELESTIA_ROOT/bin" "$CFUAT19_STATE/pbpaste" \
  "$CELESTIA_ROOT/tools/claude/2.1.308" "$CELESTIA_ROOT/empty-bin" "$CELESTIA_ROOT/trap-bin" "$RUN_DIR/evidence"
cat > "$CELESTIA_ROOT/tools/claude/2.1.308/claude" <<'PY'
#!/usr/bin/env python3
"""Stand-in `claude` for TC-1.21-03: the same four login behaviours as standin-02-claude.py, with
`auth login` accepting only the scripted expected code and ending without the marker otherwise."""
import json
import os
import sys
from pathlib import Path

STATE = Path(os.environ.get("CFUAT19_STATE", "/tmp/cfuat-21/state"))
MARKER = STATE / "logged-in"
CALLS = STATE / "calls.log"
URL = "https://claude.com/cai/oauth/authorize?code=true&client_id=cfuat-standin&state=cfuat-standin"
EXPECTED = os.environ.get("CFUAT21_EXPECTED_CODE", "paste-code-21")


def log(line):
    STATE.mkdir(parents=True, exist_ok=True)
    with CALLS.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def main(argv):
    if argv[:1] == ["--version"]:
        print("2.1.308 (Claude Code)")
        return 0
    if argv[:2] == ["auth", "status"]:
        logged_in = MARKER.exists()
        print(json.dumps({"loggedIn": logged_in, "authMethod": "oauth" if logged_in else "none"}))
        log(f"auth status loggedIn={str(logged_in).lower()}")
        return 0 if logged_in else 1
    if argv[:2] == ["auth", "login"]:
        log("auth login start")
        print(f"Sign in at \x1b]8;;{URL}\x07{URL}\x1b]8;;\x07", flush=True)
        code = sys.stdin.readline().strip()
        log(f"auth login code={code}")
        if code == EXPECTED:
            MARKER.write_text("verified\n", encoding="utf-8")
            print("Login successful.", flush=True)
            return 0
        print("Login failed: The code is wrong.", flush=True)
        return 1
    log("other " + " ".join(argv))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
PY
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
cat > "$CELESTIA_ROOT/trap-bin/pbpaste" <<'SH'
#!/bin/sh
printf 'read\n' >> "${CFUAT19_STATE:?}/pbpaste.trap"
exit 1
SH
chmod 755 "$CELESTIA_ROOT/trap-bin/pbpaste"
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
export PATH="$CELESTIA_ROOT/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export CFUAT19_STATE CFUAT21_EXPECTED_CODE
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat \
  > "$RUN_DIR/evidence/tc-1.21-03-runner.log" 2>&1 &
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status
say "setup-wait-until-rc=$?"

# Preconditions
"$FACTORY_HOME/bin/celestia" status >/dev/null; say "pre-status-rc=$?"
test ! -e "$FACTORY_HOME/registry/login.json" && say "pre-no-login-ok"
"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version
grep -q '^open_browser = false' "$RUNTIME_DIR/config/factory.toml" && echo config-ok | tee -a "$CHECKS"
test -x "$CELESTIA_ROOT/bin/pbpaste" && test -x "$CELESTIA_ROOT/bin/open" && test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo standins-ok | tee -a "$CHECKS"

# ---- Part A ----
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'old' > "$CFUAT19_STATE/pbpaste/1"
printf 'wrong-code-21' > "$CFUAT19_STATE/pbpaste/2"
printf 'wrong-code-21' > "$CFUAT19_STATE/pbpaste/last"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log" "$CFUAT19_STATE/logged-in" \
  "$CFUAT19_STATE/calls.log"

"$FACTORY_HOME/bin/celestia" login --clipboard \
  > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"
echo "$?" > "$CFUAT19_STATE/exit"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-03-rejected.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-03-rejected.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-03-rejected-exit.txt"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-03-calls.log"
say "A-when-exit=$(cat "$CFUAT19_STATE/exit")"

test "$(cat "$RUN_DIR/evidence/tc-1.21-03-rejected-exit.txt")" = 3 && echo exit-three-ok | tee -a "$CHECKS"
python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe code was rejected; run `celestia login --clipboard` again.\n"; assert got==want, repr(got); assert "did not accept" not in got and "new sign-in URL" not in got; print("rejected-stdout-ok")' "$RUN_DIR/evidence/tc-1.21-03-rejected.out" 2>&1 | tee -a "$CHECKS"
say "A-rejected-stdout-rc=$?"
test ! -s "$RUN_DIR/evidence/tc-1.21-03-rejected.err" && echo stderr-empty-ok | tee -a "$CHECKS"
python3 - "$CFUAT19_STATE/calls.log" <<'PY' 2>&1 | tee -a "$CHECKS"
import sys
lines = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
codes = [line for line in lines if line.startswith("auth login code=")]
starts = [line for line in lines if line == "auth login start"]
statuses = [line for line in lines if line.startswith("auth status ")]
assert codes == ["auth login code=wrong-code-21"], codes
assert len(starts) == 1, starts
assert statuses and all(line == "auth status loggedIn=false" for line in statuses), statuses
print("sent-once-ok")
PY
say "A-sent-once-rc=$?"
grep -qx 'auth login code=<redacted>' "$RUN_DIR/evidence/tc-1.21-03-calls.log" && echo calls-redacted-ok | tee -a "$CHECKS"
test "$(cat "$CFUAT19_STATE/pbpaste/count")" = 2 && echo reads-two-ok | tee -a "$CHECKS"
if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi | tee -a "$CHECKS"
test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok | tee -a "$CHECKS"
test ! -e "$CFUAT19_STATE/logged-in" && echo still-logged-out-ok | tee -a "$CHECKS"
if grep -q 'wrong-code-21' "$RUN_DIR/evidence/tc-1.21-03-rejected.out" "$RUN_DIR/evidence/tc-1.21-03-rejected.err" "$RUN_DIR/evidence/tc-1.21-03-calls.log" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'wrong-code-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo secret-absent-ok; fi | tee -a "$CHECKS"

# ---- Part B ----
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'clipboard-secret-21' > "$CFUAT19_STATE/pbpaste/1"
printf 'clipboard-secret-21' > "$CFUAT19_STATE/pbpaste/last"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log"
cat > "$CFUAT19_STATE/agent_caller.sh" <<'SH'
#!/bin/sh
WIN_ID="$(tmux -L celestia list-panes -t factory -F '#{window_id}' | head -1)"
printf 'registered_pid=%s window=%s\n' "$$" "$WIN_ID" > "$CFUAT19_STATE/agent-caller.txt"
python3 - "$FACTORY_HOME/registry/sessions.json" "$$" "$WIN_ID" <<'PY'
import json, sys
path, pid, window = sys.argv[1], int(sys.argv[2]), sys.argv[3]
doc = {"sessions": [{
    "agent_id": "lab-1-dev", "role": "dev", "session_id": "tc-121-03-b",
    "display_name": "Dev", "pid": pid, "window_id": window, "marker": "tc-1.21-03-b",
    "runtime_sha": "uat", "started_at": "2026-12-17T00:00:00Z",
    "status": "idle", "compactions": 0, "compactions_unplanned": 0,
}], "updated_at": "2026-12-17T00:00:00Z"}
with open(path, "w", encoding="utf-8") as handle:
    handle.write(json.dumps(doc, indent=2) + "\n")
PY
"$FACTORY_HOME/bin/celestia" login --clipboard > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"
echo "$?" > "$CFUAT19_STATE/exit"
rm -f "$FACTORY_HOME/registry/sessions.json"
SH
chmod 755 "$CFUAT19_STATE/agent_caller.sh"

sh "$CFUAT19_STATE/agent_caller.sh"
say "B-agent-caller-rc=$?"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-03-agent.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-03-agent.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-03-agent-exit.txt"
cp "$CFUAT19_STATE/agent-caller.txt" "$RUN_DIR/evidence/tc-1.21-03-agent-caller.txt"

test "$(cat "$RUN_DIR/evidence/tc-1.21-03-agent-exit.txt")" = 3 && echo agent-exit-three-ok | tee -a "$CHECKS"
python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); assert got=="Your Role cannot use this command\n", repr(got); print("agent-refusal-ok")' "$RUN_DIR/evidence/tc-1.21-03-agent.out" 2>&1 | tee -a "$CHECKS"
say "B-agent-refusal-rc=$?"
test ! -s "$RUN_DIR/evidence/tc-1.21-03-agent.err" && echo agent-stderr-empty-ok | tee -a "$CHECKS"
test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo no-clipboard-read-ok | tee -a "$CHECKS"
test ! -e "$CFUAT19_STATE/open.log" && echo no-open-ok | tee -a "$CHECKS"
test ! -e "$FACTORY_HOME/registry/login.json" && echo no-login-file-ok | tee -a "$CHECKS"
if grep -q 'clipboard-secret-21' "$RUN_DIR/evidence/tc-1.21-03-agent.out" "$RUN_DIR/evidence/tc-1.21-03-agent.err" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'clipboard-secret-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo agent-secret-absent-ok; fi | tee -a "$CHECKS"

# ---- Part C ----
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'clipboard-secret-21' > "$CFUAT19_STATE/pbpaste/1"
printf 'clipboard-secret-21' > "$CFUAT19_STATE/pbpaste/last"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/pbpaste.trap" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log" "$CFUAT19_STATE/logged-in" \
  "$CFUAT19_STATE/calls.log"
mkdir -p "$CELESTIA_ROOT/empty-bin"
test ! -e "$CELESTIA_ROOT/empty-bin/pbpaste" && echo C-empty-bin-ok | tee -a "$CHECKS"
test -x "$CELESTIA_ROOT/trap-bin/pbpaste" && echo C-trap-bin-ok | tee -a "$CHECKS"

"$FACTORY_HOME/bin/celestia" login --json \
  > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"
echo "$?" > "$CFUAT19_STATE/exit"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-03-plain-login.txt"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-03-plain-login-exit.txt"
PATH="$CELESTIA_ROOT/empty-bin" "$FACTORY_HOME/bin/celestia" login --code paste-code-21 --json \
  > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"
echo "$?" > "$CFUAT19_STATE/exit"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-03-code-json.txt"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-03-code-json.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-03-code-exit.txt"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-03-code-calls.log"
say "C-first-plain-exit=$(cat "$RUN_DIR/evidence/tc-1.21-03-plain-login-exit.txt") C-first-code-exit=$(cat "$RUN_DIR/evidence/tc-1.21-03-code-exit.txt")"

test "$(cat "$RUN_DIR/evidence/tc-1.21-03-plain-login-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); x=d["data"]; assert d["status"]=="ok" and x["state"]=="pending" and x["url"].startswith("https://claude.com/cai/oauth/authorize?<redacted>"); print("pending-url-ok")' "$RUN_DIR/evidence/tc-1.21-03-plain-login.txt" 2>&1 | tee -a "$CHECKS"
say "C-pending-url-rc=$?"
test "$(cat "$RUN_DIR/evidence/tc-1.21-03-code-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["code"]=="CF000" and d["message"]=="Claude Code is logged in." and d["data"]=={"state":"verified"}, d; print("code-verified-ok")' "$RUN_DIR/evidence/tc-1.21-03-code-json.txt" 2>&1 | tee -a "$CHECKS"
say "C-code-verified-rc=$?"
test ! -s "$RUN_DIR/evidence/tc-1.21-03-code-json.err" && echo code-stderr-empty-ok | tee -a "$CHECKS"
test ! -e "$CELESTIA_ROOT/empty-bin/pbpaste" && echo empty-bin-ok | tee -a "$CHECKS"
test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo no-clipboard-ok | tee -a "$CHECKS"
grep -qx 'auth login code=<redacted>' "$RUN_DIR/evidence/tc-1.21-03-code-calls.log" && echo calls-redacted-ok | tee -a "$CHECKS"
python3 - "$CFUAT19_STATE/calls.log" <<'PY' 2>&1 | tee -a "$CHECKS"
import sys
lines = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
codes = [line for line in lines if line.startswith("auth login code=")]
statuses = [line for line in lines if line.startswith("auth status ")]
assert codes == ["auth login code=paste-code-21"], codes
assert statuses and statuses[-1] == "auth status loggedIn=true", statuses
print("code-path-ok")
PY
say "C-code-path-rc=$?"
test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok | tee -a "$CHECKS"
if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi | tee -a "$CHECKS"
if grep -q 'paste-code-21\|clipboard-secret-21' "$RUN_DIR/evidence/tc-1.21-03-code-json.txt" "$RUN_DIR/evidence/tc-1.21-03-code-json.err" "$RUN_DIR/evidence/tc-1.21-03-code-calls.log" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'paste-code-21\|clipboard-secret-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo code-path-secret-absent-ok; fi | tee -a "$CHECKS"

rm -f "$CFUAT19_STATE/logged-in"
"$FACTORY_HOME/bin/celestia" login --json \
  > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"
echo "$?" > "$CFUAT19_STATE/exit"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-03-trap-plain-login.txt"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-03-trap-plain-exit.txt"
PATH="$CELESTIA_ROOT/trap-bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
  "$FACTORY_HOME/bin/celestia" login --code paste-code-21 --json \
  > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"
echo "$?" > "$CFUAT19_STATE/exit"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-03-trap-code.json"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-03-trap-code.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-03-trap-code-exit.txt"
say "C-trap-plain-exit=$(cat "$RUN_DIR/evidence/tc-1.21-03-trap-plain-exit.txt") C-trap-code-exit=$(cat "$RUN_DIR/evidence/tc-1.21-03-trap-code-exit.txt")"

if test -e "$CFUAT19_STATE/pbpaste.trap"; then echo FAIL; else echo trap-pbpaste-absent-ok; fi | tee -a "$CHECKS"
test "$(cat "$RUN_DIR/evidence/tc-1.21-03-trap-plain-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["data"]["state"]=="pending", d; print("trap-pending-ok")' "$RUN_DIR/evidence/tc-1.21-03-trap-plain-login.txt" 2>&1 | tee -a "$CHECKS"
say "C-trap-pending-rc=$?"
test "$(cat "$RUN_DIR/evidence/tc-1.21-03-trap-code-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["code"]=="CF000" and d["message"]=="Claude Code is logged in." and d["data"]=={"state":"verified"}, d; print("trap-code-verified-ok")' "$RUN_DIR/evidence/tc-1.21-03-trap-code.json" 2>&1 | tee -a "$CHECKS"
say "C-trap-code-verified-rc=$?"
test ! -s "$RUN_DIR/evidence/tc-1.21-03-trap-code.err" && echo trap-code-stderr-empty-ok | tee -a "$CHECKS"
test ! -e "$FACTORY_HOME/registry/login.json" && echo trap-login-gone-ok | tee -a "$CHECKS"
if grep -q 'paste-code-21\|clipboard-secret-21' "$RUN_DIR/evidence/tc-1.21-03-trap-code.json" "$RUN_DIR/evidence/tc-1.21-03-trap-code.err" "$RUN_DIR/evidence/tc-1.21-03-trap-plain-login.txt" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'paste-code-21\|clipboard-secret-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo trap-secret-absent-ok; fi | tee -a "$CHECKS"
test "$(grep -lrE 'client_id=|code_challenge=' "$RUN_DIR/evidence/"tc-1.21-03-* | wc -l | tr -d ' ')" = 0 && echo url-query-absent-ok | tee -a "$CHECKS"

# Cleanup
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
pkill -f "$CELESTIA_ROOT/tools/claude" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$CELESTIA_ROOT"
say "cleanup-done"
