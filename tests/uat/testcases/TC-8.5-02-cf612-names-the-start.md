# TC-8.5-02: `CF612` names `celestia start`

Proves Story 8.5 acceptance criterion 2 (`epics.md:2141-2142`, FR-44): with no runner and no sign-in,
`celestia auth` answers `CF612` naming `celestia start` as the next step; no URL and no `--code` exist
before a runner does, and a seeded stale `registry/login.json` comes through the call unchanged.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, an SSH session, because the guest's Factory credential
does not read there and the same binary reports `loggedIn: false`. The guest product repo and Factory
home are the ones this run already installed. No GitHub write, no product edit and no Agent turn.

**Harness gate**: Control YES — the case runs the real `celestia` shim. Observation YES — it reads the
`--json` output, the exit code, the Factory binary's own `auth status`, and the seeded login file byte
for byte.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py"; echo $?` prints `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The deployed runtime the shim runs carries this Story (verify: `grep -c auth_before_runner "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py"` prints `1`)  
- [ ] This SSH session reads no sign-in, so the local read has a false to report (verify: `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" auth status --json` holds `"loggedIn": false`)  

---

### TC-8.5-02: No runner and no sign-in, so the answer names the start

**Priority**: Critical
**Design Ref**: `epics.md:2141-2142` (Story 8.5, FR-44); `designs/01-project-structure/error-codes.md:57`
(`CF612` on `celestia auth` names `celestia start`); `designs/01-project-structure/modules.md:71` (no
`url`, no `registry/login.json`)

**Given** a stale login file left from an earlier runner, with no runner serving the home  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence" "$FACTORY_HOME/registry"
"$CELESTIA" stop > "$RUN_DIR/evidence/tc-8502-stop.txt" 2>&1 || true
pgrep -f "runner_app.py --home $FACTORY_HOME" > "$RUN_DIR/evidence/tc-8502-runner-pids.txt" || true
printf '{"url":"https://claude.com/cai/oauth/authorize?state=stale"}\n' \
  > "$FACTORY_HOME/registry/login.json"
chmod 600 "$FACTORY_HOME/registry/login.json"
cp "$FACTORY_HOME/registry/login.json" "$RUN_DIR/evidence/tc-8502-login-file.txt"
CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" auth status --json \
  > "$RUN_DIR/evidence/tc-8502-status.json"
cat "$RUN_DIR/evidence/tc-8502-status.json" "$RUN_DIR/evidence/tc-8502-runner-pids.txt"
```  
**Then** no runner serves the home  
(verify: `cat "$RUN_DIR/evidence/tc-8502-runner-pids.txt"` prints nothing)  
**And** the Factory binary reports no sign-in  
(verify: `cat "$RUN_DIR/evidence/tc-8502-status.json"` holds `"loggedIn": false`)  
**And** a stale authorize URL sits in the login file  
(verify: `grep -c 'https://claude.com/cai/oauth/authorize' "$RUN_DIR/evidence/tc-8502-login-file.txt"` prints `1`)  

**When** the User runs `celestia auth` with no runner  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
cd "$PRODUCT_ROOT"
"$CELESTIA" auth --json > "$RUN_DIR/evidence/tc-8502-auth.json" 2> "$RUN_DIR/evidence/tc-8502-auth-err.txt"
echo $? > "$RUN_DIR/evidence/tc-8502-exit.txt"
cat "$RUN_DIR/evidence/tc-8502-auth.json" "$RUN_DIR/evidence/tc-8502-exit.txt" \
  "$RUN_DIR/evidence/tc-8502-auth-err.txt"
```  
**Then** it answers `CF612` naming `celestia start` and exits 3  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"]); print("celestia start" in d["message"])' "$RUN_DIR/evidence/tc-8502-auth.json"` prints `CF612` and `True`, and `cat "$RUN_DIR/evidence/tc-8502-exit.txt"` prints `3`)  
**And** the answer holds no URL and no `--code`, and no `data`  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("http" in d["message"]); print("--code" in d["message"]); print("data" in d)' "$RUN_DIR/evidence/tc-8502-auth.json"` prints `False` three times)  
**And** the stale login file is byte-identical after the call  
(verify: `cmp -s "$FACTORY_HOME/registry/login.json" "$RUN_DIR/evidence/tc-8502-login-file.txt"` exits 0, so the CLI neither rewrote nor cleared it)  

**Cleanup**:
```bash
export RUN_DIR PROJECT_ROOT
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
rm -f "$FACTORY_HOME/registry/login.json"
```
