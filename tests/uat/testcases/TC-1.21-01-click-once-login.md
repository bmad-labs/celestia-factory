# TC-1.21-01: One click on the page's Copy code button completes the login

Proves Story 1.21 acceptance criteria 1, 2, 5 and 6 (`epics.md` Story 1.21, `FR-39`, AD-25; design
`designs/04-egress-api/macos-host.md` "Clipboard", `designs/01-project-structure/modules.md`
`WaitForLoginCodeUseCase`). `celestia login --clipboard` starts the pending login, reads and ignores a
code-shaped clipboard baseline, opens the authorize URL once through the `open_browser` path, waits,
reads a new clipboard value once, trims it, sends it once through `control.login code`, lets `claude
auth status` verify, prints only the two sentences (`Waiting for you to click Copy code…` and
`Claude Code is logged in.`), and exits 0. The code and clipboard value never reach stdout, stderr,
the runner log or any record.

**Status**: PASS 2026-12-17 (VM run `tests/uat/run/2026-12-17-07/`, tested tree `db1d1bd5`, product `309eb44a`).

**Harness gate**: Control YES — the agent runs the real `celestia` CLI and the real runner from a scratch
`runtime/` copy on the VM, with stand-in `pbpaste` and `open` first on `PATH` and the stand-in `claude`
the four login behaviours use. Observation YES — the CLI exit code, stdout and stderr, the stand-in
call log (which code reached `auth login`), the `open` argv log, `registry/login.json` presence and the
runner log. No window is needed, so the VM boots headless.

**Host / environment**: the VM `factory-lab` (macOS 15), headless. A run-owned scratch root
`$CELESTIA_ROOT="$RUN_DIR/cfuat-21"` holds `$FACTORY_HOME="$CELESTIA_ROOT/home"`, the copied runtime
`$RUNTIME_DIR`, the stand-in `claude` at `$CELESTIA_ROOT/tools/claude/2.1.308/claude` and the stand-in
`pbpaste` and `open` scripts under `$CELESTIA_ROOT/bin`. The guest's own `~/.celestia` and `~/.claude`
are never read or changed. The stand-in `claude` is
`$PROJECT_ROOT/tests/uat/run/2026-11-10-02/standin-02-claude.py`: `--version`, `auth status --json`
(logged out until the marker exists), `auth login` printing one OSC-8 authorize URL and waiting on
stdin, and the code line creating the logged-in marker (same four behaviours as the 1.19 cases). The
stand-in `pbpaste` returns scripted files by read number and logs only the read number; the stand-in
`open` logs argv with the authorize query redacted. No real browser, clipboard or Claude Code runs.

**Variables and redaction**: `$PROJECT_ROOT` is the Factory checkout, `$RUN_DIR` is this run's folder,
`$CELESTIA_ROOT="$RUN_DIR/cfuat-21"`, `$FACTORY_HOME="$CELESTIA_ROOT/home"`,
`$RUNTIME_DIR="$CELESTIA_ROOT/runtime"` and `$CFUAT19_STATE="$CELESTIA_ROOT/state"` (the stand-in's
fixed environment name). Raw CLI output and the runner log stay in the scratch root; every saved
answer is redacted before it reaches `$RUN_DIR/evidence/` with
`sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#'`, the stand-in `calls.log` copy replaces every
sent code with `auth login code=<redacted>`, and `registry/login.json` is never copied raw.

## Preconditions

- [ ] `$RUN_DIR/evidence/` exists (verify: `mkdir -p "$RUN_DIR/evidence" && ls "$RUN_DIR/evidence"`)
- [ ] The runner answers (verify: `"$FACTORY_HOME/bin/celestia" status` exits 0)
- [ ] No login waits (verify: `test ! -e "$FACTORY_HOME/registry/login.json"`)
- [ ] The stand-in answers its version (verify: `"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version` prints `2.1.308 (Claude Code)`)
- [ ] `open_browser = true` in the scratch config (verify: `grep -q '^open_browser = true' "$RUNTIME_DIR/config/factory.toml"`)
- [ ] The stand-ins are executable and no clipboard read has happened yet (verify: `test -x "$CELESTIA_ROOT/bin/pbpaste" && test -x "$CELESTIA_ROOT/bin/open" && test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo standins-ok` prints `standins-ok`)
- [ ] Scripted clipboard: read 1 baseline `old-code`, read 2 and later `"  example-code-21\n"` (verify: `test -f "$CFUAT19_STATE/pbpaste/1" && test -f "$CFUAT19_STATE/pbpaste/2" && echo scripted-ok` prints `scripted-ok`)

---

### TC-1.21-01: One click on Copy code logs in

**Priority**: Critical
**Design Ref**: `designs/04-egress-api/macos-host.md` "Clipboard" (Command, Poll, Read rule, Output, Starter); `designs/01-project-structure/modules.md` `WaitForLoginCodeUseCase`; `designs/01-project-structure/configuration.md` `open_browser`; Story 1.21 AC 1, 2, 5, 6

**Given** Claude Code is not logged in, no login waits, the clipboard baseline is the code-shaped value `old-code`, and `open_browser = true`  
**When** the User runs `celestia login --clipboard`  
```bash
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
```  
**Then** it exits 0 (verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-01-exit.txt")" = 0 && echo exit-ok` prints `exit-ok`)  
**And** stdout is exactly the two plain sentences and nothing else  
  — verify: `python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Waiting for you to click Copy code\u2026\nClaude Code is logged in.\n"; assert got==want, repr(got); print("stdout-ok")' "$RUN_DIR/evidence/tc-1.21-01-clipboard.out"` prints `stdout-ok`  
**And** stderr is empty (verify: `test ! -s "$RUN_DIR/evidence/tc-1.21-01-clipboard.err" && echo stderr-empty-ok` prints `stderr-empty-ok`)  
**And** the authorize URL was opened once through the `open` command and redacted in evidence  
  — verify: `test "$(wc -l < "$RUN_DIR/evidence/tc-1.21-01-open.log" | tr -d ' ')" = 1 && grep -q '^https://claude.com/cai/oauth/authorize?<redacted>$' "$RUN_DIR/evidence/tc-1.21-01-open.log" && echo open-once-ok` prints `open-once-ok`  
**And** the clipboard was read twice: the ignored code-shaped baseline and the new value once  
  — verify: `test "$(cat "$CFUAT19_STATE/pbpaste/count")" = 2 && echo reads-two-ok` prints `reads-two-ok`  
**And** the new value was trimmed and sent once through `control.login code`; the baseline was never sent  
  — verify: `python3 - "$CFUAT19_STATE/calls.log" <<'PY'` prints `code-once-ok`, and `grep -qx 'auth login code=<redacted>' "$RUN_DIR/evidence/tc-1.21-01-calls.log" && echo calls-redacted-ok` prints `calls-redacted-ok`  
```python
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
```  
**And** `claude auth status` verified after the code, the login state is cleared and no login child remains  
  — verify: `test ! -e "$FACTORY_HOME/registry/login.json" && echo login-cleared-ok` prints `login-cleared-ok`; `if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi` prints `no-child-ok`  
**And** neither the code nor the clipboard value appears in stdout, stderr, the runner log, the evidence calls log or a Factory record  
  — verify: `if grep -q 'example-code-21\|old-code' "$RUN_DIR/evidence/tc-1.21-01-clipboard.out" "$RUN_DIR/evidence/tc-1.21-01-clipboard.err" "$RUN_DIR/evidence/tc-1.21-01-calls.log" "$RUN_DIR/evidence/tc-1.21-01-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'example-code-21\|old-code' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo secret-absent-ok; fi` prints `secret-absent-ok`  
**And** no unredacted authorize URL query landed in this case's evidence  
  — verify: `test "$(grep -lrE 'client_id=|code_challenge=' "$RUN_DIR/evidence/"tc-1.21-01-* | wc -l | tr -d ' ')" = 0 && echo url-query-absent-ok` prints `url-query-absent-ok`  
  — evidence: `evidence/tc-1.21-01-clipboard.out`, `-clipboard.err`, `-exit.txt`, `-calls.log`, `-open.log`, `-pbpaste-calls.txt`, `-runner.log`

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

Not run yet on this build; the UAT Runner runs it on the VM in the fresh run folder. Keep
`$RUN_DIR/evidence/` when the case ends: cleanup removes only the run-owned scratch root `$CELESTIA_ROOT`.
