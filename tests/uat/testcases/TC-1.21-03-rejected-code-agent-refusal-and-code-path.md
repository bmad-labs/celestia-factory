# TC-1.21-03: A rejected code stops the helper, an Agent caller is refused CF201, and `--code` needs no clipboard

Proves Story 1.21 acceptance criteria 4, 6 and 7 (`epics.md` Story 1.21, `FR-39`, AD-25; design
`designs/04-egress-api/macos-host.md` "Clipboard", `designs/01-project-structure/modules.md`
`WaitForLoginCodeUseCase`, `designs/01-project-structure/configuration.md` `open_browser`). Part A:
Claude Code refuses the code (`CF612`); the helper stops without retrying, exits nonzero and prints
exactly `The code was rejected; run \`celestia login --clipboard\` again.`, replacing the runner's own
message, and the code remains hidden. Part B: a caller registered as a Factory Agent session gets
`CF201`, exits nonzero, prints only the refusal, and the clipboard is read zero times and no URL is
opened. Part C: plain `celestia login` starts a pending login and `celestia login --code <code>` works
with no `pbpaste` on `PATH` and no code file, using the same code path a VM or container uses; a second
pending login then runs `--code` with a trapping `pbpaste` first on `PATH` and its marker stays absent.

**Status**: PASS 2026-12-17 (VM run `tests/uat/run/2026-12-17-07/`, tested tree `db1d1bd5`, product `309eb44a`).

**Harness gate**: Control YES — the agent runs the real `celestia` CLI and the real runner from a scratch
`runtime/` copy on the VM. Part A uses a run-owned stand-in `claude` with the same four login
behaviours as `2026-11-10-02/standin-02-claude.py` whose `auth login` refuses a code other than the
scripted valid one and exits before the logged-in marker exists; Part B seeds a registered session
entry whose `pid` is the case's own shell so the runner binds the caller by process tree (no live
Claude turn); Part C uses no
`pbpaste` on `PATH` for the first `--code` call, and a trapping `pbpaste` first on `PATH` for a second
`--code` call. Observation YES — CLI exit
codes, stdout and stderr, the stand-in call log, the `pbpaste` read counter, the `open` log,
`registry/login.json` presence, the runner log and records. No window is needed, so the VM boots
headless.

**Host / environment**: the VM `factory-lab` (macOS 15), headless. A run-owned scratch root
`$CELESTIA_ROOT="$RUN_DIR/cfuat-21"` holds `$FACTORY_HOME="$CELESTIA_ROOT/home"`, the copied runtime
`$RUNTIME_DIR` with `open_browser = false`, the stand-in `claude`, and the stand-in `pbpaste`, trapping `pbpaste` and `open`
scripts under `$CELESTIA_ROOT/bin` and `$CELESTIA_ROOT/trap-bin`. The guest's own `~/.celestia` and `~/.claude` are never
read or changed. The scripted valid code for the rejecting stand-in is `paste-code-21`; the wrong
code in Part A is `wrong-code-21`. The stand-in `pbpaste` returns scripted files by read number and
logs only the read number; the stand-in `open` logs argv with the authorize query redacted.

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
- [ ] The scratch config holds `open_browser = false` (verify: `grep -q '^open_browser = false' "$RUNTIME_DIR/config/factory.toml" && echo config-ok` prints `config-ok`)
- [ ] The stand-ins are executable and no clipboard read has happened yet (verify: `test -x "$CELESTIA_ROOT/bin/pbpaste" && test -x "$CELESTIA_ROOT/bin/open" && test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo standins-ok` prints `standins-ok`)

---

### TC-1.21-03: Part A — a rejected code stops the helper with the plain message

**Priority**: High
**Design Ref**: `designs/04-egress-api/macos-host.md` "Clipboard" (Read rule, Output); `designs/01-project-structure/modules.md` `WaitForLoginCodeUseCase`; `designs/01-project-structure/error-codes.md` `CF612`; Story 1.21 AC 4, 6

**Given** Claude Code is not logged in, the clipboard baseline is `old`, the next clipboard value is the code-shaped `wrong-code-21`, and the stand-in `claude auth login` refuses any code other than `paste-code-21`  
```bash
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'old' > "$CFUAT19_STATE/pbpaste/1"
printf 'wrong-code-21' > "$CFUAT19_STATE/pbpaste/2"
printf 'wrong-code-21' > "$CFUAT19_STATE/pbpaste/last"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log" "$CFUAT19_STATE/logged-in" \
  "$CFUAT19_STATE/calls.log"
```  
**When** the User runs `celestia login --clipboard`  
```bash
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
```  
**Then** it exits 3 and stdout is exactly `Sign in at <url>` (redacted in evidence) followed by the two plain sentences, not the runner's message  
  — verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-03-rejected-exit.txt")" = 3 && echo exit-three-ok` prints `exit-three-ok`; `python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Sign in at https://claude.com/cai/oauth/authorize?<redacted>\nWaiting for you to click Copy code\u2026\nThe code was rejected; run `celestia login --clipboard` again.\n"; assert got==want, repr(got); assert "did not accept" not in got and "new sign-in URL" not in got; print("rejected-stdout-ok")' "$RUN_DIR/evidence/tc-1.21-03-rejected.out"` prints `rejected-stdout-ok`; `test ! -s "$RUN_DIR/evidence/tc-1.21-03-rejected.err" && echo stderr-empty-ok` prints `stderr-empty-ok`  
**And** the code was sent exactly once and never retried; the stand-in never became logged in  
  — verify: `python3 - "$CFUAT19_STATE/calls.log" <<'PY'` prints `sent-once-ok`; `grep -qx 'auth login code=<redacted>' "$RUN_DIR/evidence/tc-1.21-03-calls.log" && echo calls-redacted-ok` prints `calls-redacted-ok`  
```python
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
```  
**And** the clipboard was read twice (baseline and the one new value), the child is gone and `registry/login.json` is cleared  
  — verify: `test "$(cat "$CFUAT19_STATE/pbpaste/count")" = 2 && echo reads-two-ok` prints `reads-two-ok`; `if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi` prints `no-child-ok`; `test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok` prints `login-gone-ok`; `test ! -e "$CFUAT19_STATE/logged-in" && echo still-logged-out-ok` prints `still-logged-out-ok`  
**And** the code appears in no stdout, stderr, calls log, runner log or Factory record  
  — verify: `if grep -q 'wrong-code-21' "$RUN_DIR/evidence/tc-1.21-03-rejected.out" "$RUN_DIR/evidence/tc-1.21-03-rejected.err" "$RUN_DIR/evidence/tc-1.21-03-calls.log" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'wrong-code-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo secret-absent-ok; fi` prints `secret-absent-ok`  
  — evidence: `evidence/tc-1.21-03-rejected.out`, `-rejected.err`, `-rejected-exit.txt`, `-calls.log`, `-runner.log`

---

### TC-1.21-03: Part B — a Factory Agent caller is refused `CF201` before any clipboard read

**Priority**: High
**Design Ref**: `designs/04-egress-api/macos-host.md` "Clipboard" (Caller, Starter); `designs/01-project-structure/modules.md` `WaitForLoginCodeUseCase`; Story 1.21 AC 6

**Given** a registered session entry with `agent_id` `lab-1-dev` and `role` `dev` whose `pid` is the shell that invokes the CLI, and no clipboard read has happened yet  
```bash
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
```  
**When** the registered Agent shell runs `celestia login --clipboard`  
```bash
sh "$CFUAT19_STATE/agent_caller.sh"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-03-agent.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$CFUAT19_STATE/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-03-agent.err"
cp "$CFUAT19_STATE/exit" "$RUN_DIR/evidence/tc-1.21-03-agent-exit.txt"
cp "$CFUAT19_STATE/agent-caller.txt" "$RUN_DIR/evidence/tc-1.21-03-agent-caller.txt"
```  
**Then** it exits 3 and stdout is only the one refusal sentence  
  — verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-03-agent-exit.txt")" = 3 && echo agent-exit-three-ok` prints `agent-exit-three-ok`; `python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); assert got=="Your Role cannot use this command\n", repr(got); print("agent-refusal-ok")' "$RUN_DIR/evidence/tc-1.21-03-agent.out"` prints `agent-refusal-ok`; `test ! -s "$RUN_DIR/evidence/tc-1.21-03-agent.err" && echo agent-stderr-empty-ok` prints `agent-stderr-empty-ok`  
**And** the clipboard was read zero times, no URL was opened, and `registry/login.json` was never created  
  — verify: `test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo no-clipboard-read-ok` prints `no-clipboard-read-ok`; `test ! -e "$CFUAT19_STATE/open.log" && echo no-open-ok` prints `no-open-ok`; `test ! -e "$FACTORY_HOME/registry/login.json" && echo no-login-file-ok` prints `no-login-file-ok`  
**And** the clipboard value is absent from stdout, stderr, the runner log and Factory records  
  — verify: `if grep -q 'clipboard-secret-21' "$RUN_DIR/evidence/tc-1.21-03-agent.out" "$RUN_DIR/evidence/tc-1.21-03-agent.err" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'clipboard-secret-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo agent-secret-absent-ok; fi` prints `agent-secret-absent-ok`  
  — evidence: `evidence/tc-1.21-03-agent.out`, `-agent.err`, `-agent-exit.txt`, `-agent-caller.txt`

---

### TC-1.21-03: Part C — `celestia login --code` works with no `pbpaste` on `PATH` and no file

**Priority**: High
**Design Ref**: `designs/04-egress-api/macos-host.md` "Clipboard" (Caller: CLI only; the VM uses `--code`); `designs/01-project-structure/README.md` CLI row; Story 1.21 AC 7

**Given** Claude Code is not logged in, no login waits, and the clipboard stand-in is set to a secret value that no `--code` call may read  
```bash
rm -rf "$CFUAT19_STATE/pbpaste"; mkdir -p "$CFUAT19_STATE/pbpaste"
printf 'clipboard-secret-21' > "$CFUAT19_STATE/pbpaste/1"
printf 'clipboard-secret-21' > "$CFUAT19_STATE/pbpaste/last"
rm -f "$CFUAT19_STATE/pbpaste.calls" "$CFUAT19_STATE/pbpaste.trap" "$CFUAT19_STATE/raw.out" "$CFUAT19_STATE/raw.err" \
  "$CFUAT19_STATE/exit" "$CFUAT19_STATE/open.log" "$CFUAT19_STATE/logged-in" \
  "$CFUAT19_STATE/calls.log"
mkdir -p "$CELESTIA_ROOT/empty-bin"
test ! -e "$CELESTIA_ROOT/empty-bin/pbpaste"
test -x "$CELESTIA_ROOT/trap-bin/pbpaste"
```  
**When** plain `celestia login` starts the pending login and the User runs `celestia login --code paste-code-21` with `PATH` set to an empty directory (no `pbpaste` anywhere on `PATH`)  
```bash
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
```  
**Then** the plain login started pending with a redacted authorize URL and exit 0  
  — verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-03-plain-login-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); x=d["data"]; assert d["status"]=="ok" and x["state"]=="pending" and x["url"].startswith("https://claude.com/cai/oauth/authorize?<redacted>"); print("pending-url-ok")' "$RUN_DIR/evidence/tc-1.21-03-plain-login.txt"` prints `pending-url-ok`  
**And** the `--code` call with no `pbpaste` on `PATH` exits 0 with `status: ok`, `code: CF000`, `message: Claude Code is logged in.`, `data.state: verified` and empty stderr  
  — verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-03-code-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["code"]=="CF000" and d["message"]=="Claude Code is logged in." and d["data"]=={"state":"verified"}, d; print("code-verified-ok")' "$RUN_DIR/evidence/tc-1.21-03-code-json.txt"` prints `code-verified-ok`; `test ! -s "$RUN_DIR/evidence/tc-1.21-03-code-json.err" && echo code-stderr-empty-ok` prints `code-stderr-empty-ok`  
**And** no clipboard program was on `PATH` for the `--code` call and the clipboard stand-in was never read  
  — verify: `test ! -e "$CELESTIA_ROOT/empty-bin/pbpaste" && echo empty-bin-ok` prints `empty-bin-ok`; `test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo no-clipboard-ok` prints `no-clipboard-ok`  
**And** the stand-in received `paste-code-21` once and `auth status` then answered logged in; no login file or pending child remains  
  — verify: `grep -qx 'auth login code=<redacted>' "$RUN_DIR/evidence/tc-1.21-03-code-calls.log" && echo calls-redacted-ok` prints `calls-redacted-ok`; `python3 - "$CFUAT19_STATE/calls.log" <<'PY'` prints `code-path-ok`  
```python
import sys
lines = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
codes = [line for line in lines if line.startswith("auth login code=")]
statuses = [line for line in lines if line.startswith("auth status ")]
assert codes == ["auth login code=paste-code-21"], codes
assert statuses and statuses[-1] == "auth status loggedIn=true", statuses
print("code-path-ok")
PY
```  
  — verify: `test ! -e "$FACTORY_HOME/registry/login.json" && echo login-gone-ok` prints `login-gone-ok`; `if pgrep -f "$CELESTIA_ROOT/tools/claude" >/dev/null; then echo FAIL; else echo no-child-ok; fi` prints `no-child-ok`  
**And** neither the code nor the clipboard secret appears in stdout, stderr, the calls log, the runner log or a Factory record, and no User code file exists  
  — verify: `if grep -q 'paste-code-21\|clipboard-secret-21' "$RUN_DIR/evidence/tc-1.21-03-code-json.txt" "$RUN_DIR/evidence/tc-1.21-03-code-json.err" "$RUN_DIR/evidence/tc-1.21-03-code-calls.log" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'paste-code-21\|clipboard-secret-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo code-path-secret-absent-ok; fi` prints `code-path-secret-absent-ok`  
**When** the stand-in is logged out again, a second pending login starts, and the User runs `celestia login --code paste-code-21` with the trapping `pbpaste` first on `PATH`  
```bash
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
```  
**Then** the trapping `pbpaste` was never called (marker absent), the second pending login started, and the second `--code` call exits 0 with `data.state: verified` and empty stderr  
  — verify: `if test -e "$CFUAT19_STATE/pbpaste.trap"; then echo FAIL; else echo trap-pbpaste-absent-ok; fi` prints `trap-pbpaste-absent-ok`; `test "$(cat "$RUN_DIR/evidence/tc-1.21-03-trap-plain-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["data"]["state"]=="pending", d; print("trap-pending-ok")' "$RUN_DIR/evidence/tc-1.21-03-trap-plain-login.txt"` prints `trap-pending-ok`; `test "$(cat "$RUN_DIR/evidence/tc-1.21-03-trap-code-exit.txt")" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["code"]=="CF000" and d["message"]=="Claude Code is logged in." and d["data"]=={"state":"verified"}, d; print("trap-code-verified-ok")' "$RUN_DIR/evidence/tc-1.21-03-trap-code.json"` prints `trap-code-verified-ok`; `test ! -s "$RUN_DIR/evidence/tc-1.21-03-trap-code.err" && echo trap-code-stderr-empty-ok` prints `trap-code-stderr-empty-ok`; `test ! -e "$FACTORY_HOME/registry/login.json" && echo trap-login-gone-ok` prints `trap-login-gone-ok`  
**And** neither the code nor the clipboard secret appears in the trapping-call evidence, runner log or a Factory record  
  — verify: `if grep -q 'paste-code-21\|clipboard-secret-21' "$RUN_DIR/evidence/tc-1.21-03-trap-code.json" "$RUN_DIR/evidence/tc-1.21-03-trap-code.err" "$RUN_DIR/evidence/tc-1.21-03-trap-plain-login.txt" "$RUN_DIR/evidence/tc-1.21-03-runner.log"; then echo FAIL; elif test -d "$FACTORY_HOME/gate/state/.factory" && grep -rq 'paste-code-21\|clipboard-secret-21' "$FACTORY_HOME/gate/state/.factory"; then echo FAIL; else echo trap-secret-absent-ok; fi` prints `trap-secret-absent-ok`  
**And** no unredacted authorize URL query landed in this case's evidence  
  — verify: `test "$(grep -lrE 'client_id=|code_challenge=' "$RUN_DIR/evidence/"tc-1.21-03-* | wc -l | tr -d ' ')" = 0 && echo url-query-absent-ok` prints `url-query-absent-ok`  
  — evidence: `evidence/tc-1.21-03-plain-login.txt`, `-plain-login-exit.txt`, `-code-json.txt`, `-code-json.err`, `-code-exit.txt`, `-code-calls.log`, `-trap-plain-login.txt`, `-trap-plain-exit.txt`, `-trap-code.json`, `-trap-code.err`, `-trap-code-exit.txt`

**Setup** (run once per case, after the plan's Setup commands):
```bash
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

Not run yet on this build; the UAT Runner runs it on the VM in the fresh run folder. Part B must run
the `agent_caller.sh` helper from the same shell; its registered session pid is that script's own
`$$` and the CLI runs as its child. Keep `$RUN_DIR/evidence/` when the case ends: cleanup removes only
the run-owned scratch root `$CELESTIA_ROOT`.
