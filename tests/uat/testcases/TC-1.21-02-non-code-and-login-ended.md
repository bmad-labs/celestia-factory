# TC-1.21-02: A non-code clipboard value keeps waiting and the login ending stops the helper

Proves Story 1.21 acceptance criteria 3, 5 and 6 (`epics.md` Story 1.21, `FR-39`, AD-25; design
`designs/04-egress-api/macos-host.md` "Clipboard", `designs/01-project-structure/modules.md`
`WaitForLoginCodeUseCase`). Part A: a new clipboard value that is not code-shaped sends nothing, keeps
the helper waiting, prints `The clipboard value is not a code; still waiting.` once for that value and
not again while the same value stays. Part B: the runner's `login_timeout_min` ends a pending login
with no code; the helper stops with `The login ended.` and exits nonzero, and the child and
`registry/login.json` are gone.

**Status**: PASS 2026-12-17 (VM run `tests/uat/run/2026-12-17-07/`, tested tree `db1d1bd5`, product `309eb44a`).

**Harness gate**: Control YES — the agent runs the real `celestia` CLI and the real runner from a scratch
`runtime/` copy on the VM with the stand-in `claude`, `pbpaste` and `open` first on `PATH`; Part B
lowers `login_timeout_min` to `1` in the scratch copy only. Observation YES — the CLI exit code,
stdout and stderr, the stand-in call log, the `pbpaste` read counter, `registry/login.json` presence
and the runner log. No window is needed, so the VM boots headless.

**Host / environment**: the VM `factory-lab` (macOS 15), headless. A run-owned scratch root
`$CELESTIA_ROOT="$RUN_DIR/cfuat-21"` holds `$FACTORY_HOME="$CELESTIA_ROOT/home"`, a copy of `runtime/`
at `$RUNTIME_DIR` with `open_browser = false` and `login_timeout_min = 1`, the stand-in `claude` at
`$CELESTIA_ROOT/tools/claude/2.1.308/claude` copied from
`$PROJECT_ROOT/tests/uat/run/2026-11-10-02/standin-02-claude.py`, and the stand-in `pbpaste` and
`open` under `$CELESTIA_ROOT/bin`. The guest's own `~/.celestia` and `~/.claude` are never read or
changed. The stand-in `claude` keeps the same four login behaviours: `--version`, `auth status --json`
(logged out until the marker exists), `auth login` printing one OSC-8 authorize URL and waiting on
stdin, and the code line creating the logged-in marker. The stand-in `pbpaste` returns scripted files
by read number (an empty read when the file is absent); the stand-in `open` logs argv with the
authorize query redacted. No real browser, clipboard or Claude Code runs.

**Variables and redaction**: `$PROJECT_ROOT` is the Factory checkout, `$RUN_DIR` is this run's folder,
`$CELESTIA_ROOT="$RUN_DIR/cfuat-21"`, `$FACTORY_HOME="$CELESTIA_ROOT/home"`,
`$RUNTIME_DIR="$CELESTIA_ROOT/runtime"` and `$CFUAT19_STATE="$CELESTIA_ROOT/state"` (the stand-in's
fixed environment name). Raw CLI output stays in the scratch root; evidence copies are redacted with
`sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#'`, the stand-in `calls.log` copies replace every sent
code with `auth login code=<redacted>`, and `registry/login.json` is never copied raw.

## Preconditions

- [ ] `$RUN_DIR/evidence/` exists (verify: `mkdir -p "$RUN_DIR/evidence" && ls "$RUN_DIR/evidence"`)
- [ ] The runner answers (verify: `"$FACTORY_HOME/bin/celestia" status` exits 0)
- [ ] No login waits (verify: `test ! -e "$FACTORY_HOME/registry/login.json"`)
- [ ] The stand-in answers its version (verify: `"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version` prints `2.1.308 (Claude Code)`)
- [ ] The scratch config holds `open_browser = false` and `login_timeout_min = 1` (verify: `grep -q '^open_browser = false' "$RUNTIME_DIR/config/factory.toml" && grep -q '^login_timeout_min = 1$' "$RUNTIME_DIR/config/factory.toml" && echo config-ok` prints `config-ok`)
- [ ] The stand-ins are executable (verify: `test -x "$CELESTIA_ROOT/bin/pbpaste" && test -x "$CELESTIA_ROOT/bin/open" && echo standins-ok` prints `standins-ok`)
- [ ] No clipboard read has happened yet (verify: `test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo no-read-yet` prints `no-read-yet`)

---

### TC-1.21-02: Part A — a new non-code value waits and prints one line; cancelling ends it

**Priority**: High
**Design Ref**: `designs/04-egress-api/macos-host.md` "Clipboard" (Read rule, Poll, Output); `designs/01-project-structure/modules.md` `WaitForLoginCodeUseCase`; `designs/01-project-structure/shared-domain.md` `login_code_shape`; Story 1.21 AC 3, 5, 6

**Given** Claude Code is not logged in, the clipboard baseline is `baseline-21-old`, and every later clipboard value is the non-code text `prose-21-marker with words`  
```bash
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'baseline-21-old' > "$CFUAT19_STATE/pbpaste/1"
printf 'prose-21-marker with words' > "$CFUAT19_STATE/pbpaste/last"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log"
( "$FACTORY_HOME/bin/celestia" login --clipboard \
    > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"; echo "$?" > "$CFUAT19_STATE/exit" ) &
HELPER_PID=$!
```  
**When** the helper polls the clipboard and reads the same non-code value on later ticks  
```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 20 1 -- grep -qF 'The clipboard value is not a code; still waiting.' "$CFUAT19_STATE/raw.out"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 20 1 -- sh -c 'test "$(cat "$CFUAT19_STATE/pbpaste/count")" -ge 4'
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-02-waiting.out"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-02-waiting-calls.log"
```  
**Then** while it keeps waiting, stdout holds exactly the three lines: `Sign in at <url>` (redacted in evidence), `Waiting for you to click Copy code…` and one `The clipboard value is not a code; still waiting.`  
  — verify: `python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe clipboard value is not a code; still waiting.\n"; assert got==want, repr(got); print("waiting-once-ok")' "$RUN_DIR/evidence/tc-1.21-02-waiting.out"` prints `waiting-once-ok`  
**And** the same non-code value was polled at least three times after the baseline and still printed only once  
  — verify: `test "$(cat "$CFUAT19_STATE/pbpaste.calls" | wc -l | tr -d ' ')" -ge 4 && echo repeated-poll-ok` prints `repeated-poll-ok`; `test "$(wc -l < "$RUN_DIR/evidence/tc-1.21-02-waiting.out" | tr -d ' ')" = 3 && echo waiting-lines-ok` prints `waiting-lines-ok`  
**And** nothing was sent to `control.login code` (the stand-in saw no `auth login code=` line)  
  — verify: `if grep -q '^auth login code=' "$RUN_DIR/evidence/tc-1.21-02-waiting-calls.log"; then echo FAIL; else echo no-code-sent-ok; fi` prints `no-code-sent-ok`  
**When** the User cancels the waiting login with `celestia login --cancel`  
```bash
"$FACTORY_HOME/bin/celestia" login --cancel --json > "$CFUAT19_STATE/cancel.out" 2>&1
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- sh -c 'test -f "$CFUAT19_STATE/exit"'
wait "$HELPER_PID" 2>/dev/null || true
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-02-non-code.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-02-non-code.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-02-exit.txt"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-02-calls.log"
```  
**Then** the helper stops nonzero with `The login ended.` and the exact four-line stdout (`Sign in at <url>` redacted in evidence, then `Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.` and `The login ended.`)  
  — verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-02-exit.txt")" = 3 && echo exit-three-ok` prints `exit-three-ok`; `python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe clipboard value is not a code; still waiting.\nThe login ended.\n"; assert got==want, repr(got); print("ended-stdout-ok")' "$RUN_DIR/evidence/tc-1.21-02-non-code.out"` prints `ended-stdout-ok`; `test ! -s "$RUN_DIR/evidence/tc-1.21-02-non-code.err" && echo stderr-empty-ok` prints `stderr-empty-ok`  
**And** the child and `registry/login.json` are gone, and no code was ever sent  
  — verify: `test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok` prints `login-gone-ok`; `if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi` prints `no-child-ok`; `if grep -q '^auth login code=' "$RUN_DIR/evidence/tc-1.21-02-calls.log"; then echo FAIL; else echo no-code-ever-sent-ok; fi` prints `no-code-ever-sent-ok`  
**And** `open_browser = false` opened no URL (the `open` stand-in was never called) and printed the redacted sign-in URL  
  — verify: `test ! -e "$CFUAT19_STATE/open.log" && echo no-open-ok` prints `no-open-ok`  
**And** neither clipboard value appears in stdout, stderr, the calls log, the runner log or a Factory record  
  — verify: `if grep -q 'baseline-21-old\|prose-21-marker' "$RUN_DIR/evidence/tc-1.21-02-non-code.out" "$RUN_DIR/evidence/tc-1.21-02-non-code.err" "$RUN_DIR/evidence/tc-1.21-02-calls.log" "$RUN_DIR/evidence/tc-1.21-02-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'baseline-21-old\|prose-21-marker' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo non-code-secret-absent-ok; fi` prints `non-code-secret-absent-ok`  
  — evidence: `evidence/tc-1.21-02-waiting.out`, `-waiting-calls.log`, `-non-code.out`, `-non-code.err`, `-exit.txt`, `-calls.log`

---

### TC-1.21-02: Part B — the runner login timeout ends a waiting helper

**Priority**: High
**Design Ref**: `designs/04-egress-api/macos-host.md` "Clipboard" (Poll, Output); `designs/01-project-structure/modules.md` `WaitForLoginCodeUseCase`; `designs/01-project-structure/configuration.md` `login_timeout_min`; Story 1.21 AC 5, 6

**Given** no login waits, the clipboard baseline is `baseline-21-timeout`, no new clipboard value arrives, and `login_timeout_min = 1` in the scratch config  
```bash
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'baseline-21-timeout' > "$CFUAT19_STATE/pbpaste/1"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log"
```  
**When** the User runs `celestia login --clipboard` and nobody copies a code  
```bash
( "$FACTORY_HOME/bin/celestia" login --clipboard \
    > "$CFUAT19_STATE/raw.out" 2> "$CFUAT19_STATE/raw.err"; echo "$?" > "$CFUAT19_STATE/exit" ) &
HELPER_PID=$!
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 15 1 -- test -e "$FACTORY_HOME/registry/login.json"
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
wait "$HELPER_PID" 2>/dev/null || true
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-02-ended.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-02-ended.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-02-ended-exit.txt"
sed -E 's#^(auth login code=).*$#\1<redacted>#' "$CFUAT19_STATE/calls.log" \
  > "$RUN_DIR/evidence/tc-1.21-02-ended-calls.log"
```  
**Then** the pending login existed with state `pending` and an authorize URL (keys only, no URL copied)  
  — verify: `grep -qx 'state=pending' "$RUN_DIR/evidence/tc-1.21-02-login-file-state.txt" && grep -qx 'has_authorize_url=True' "$RUN_DIR/evidence/tc-1.21-02-login-file-state.txt" && echo login-pending-ok` prints `login-pending-ok`  
**And** the helper exits nonzero with the exact three lines (`Sign in at <url>` redacted in evidence, `Waiting for you to click Copy code…`, `The login ended.`)  
  — verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-02-ended-exit.txt")" = 3 && echo ended-exit-three-ok` prints `ended-exit-three-ok`; `python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe login ended.\n"; assert got==want, repr(got); print("timeout-ended-ok")' "$RUN_DIR/evidence/tc-1.21-02-ended.out"` prints `timeout-ended-ok`; `test ! -s "$RUN_DIR/evidence/tc-1.21-02-ended.err" && echo ended-stderr-empty-ok` prints `ended-stderr-empty-ok`  
**And** the child and `registry/login.json` are gone, no code was sent, and no `NOT_A_CODE` line was printed  
  — verify: `test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok` prints `login-gone-ok`; `if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi` prints `no-child-ok`; `if grep -q '^auth login code=' "$RUN_DIR/evidence/tc-1.21-02-ended-calls.log"; then echo FAIL; else echo no-code-sent-ok; fi` prints `no-code-sent-ok`; `if grep -qF 'The clipboard value is not a code; still waiting.' "$RUN_DIR/evidence/tc-1.21-02-ended.out"; then echo FAIL; else echo no-not-a-code-line-ok; fi` prints `no-not-a-code-line-ok`  
**And** the clipboard value appears in no stdout, stderr, calls log, runner log or Factory record  
  — verify: `if grep -q 'baseline-21-timeout' "$RUN_DIR/evidence/tc-1.21-02-ended.out" "$RUN_DIR/evidence/tc-1.21-02-ended.err" "$RUN_DIR/evidence/tc-1.21-02-ended-calls.log" "$RUN_DIR/evidence/tc-1.21-02-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'baseline-21-timeout' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo ended-secret-absent-ok; fi` prints `ended-secret-absent-ok`  
**And** no unredacted authorize URL query landed in this case's evidence  
  — verify: `test "$(grep -lrE 'client_id=|code_challenge=' "$RUN_DIR/evidence/"tc-1.21-02-* | wc -l | tr -d ' ')" = 0 && echo url-query-absent-ok` prints `url-query-absent-ok`  
  — evidence: `evidence/tc-1.21-02-waiting.out`, `-waiting-calls.log`, `-non-code.out`, `-non-code.err`, `-exit.txt`, `-calls.log`, `-login-file-state.txt`, `-ended.out`, `-ended.err`, `-ended-exit.txt`, `-ended-calls.log`

**Setup** (run once per case, after the plan's Setup commands):
```bash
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
```

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
pkill -f "$CELESTIA_ROOT/tools/claude" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$CELESTIA_ROOT"
```

## Observed

Not run yet on this build; the UAT Runner runs it on the VM in the fresh run folder. Part A prints the
non-code line once and the login cancelled line `The login ended.`; Part B waits about sixty seconds
for the lowered `login_timeout_min = 1` deadline. Keep `$RUN_DIR/evidence/` when the case ends.
