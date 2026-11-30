# TC-8.5-01: The sign-in reads before the first start

Proves Story 8.5 acceptance criterion 1 (`epics.md:2137-2139`, FR-44): with no runner, `celestia auth`
answers the sign-in state from the Factory's own `claude auth status`, exits 0, and never answers
`CF601`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`; a guest Terminal window driven
through `cua-vm`, because the guest's Claude credential sits in the login keychain and an SSH session
reads `loggedIn: false`. The guest product repo and Factory home are the ones this run already
installed; no scratch home is used. No GitHub write, no product edit and no Agent turn.

**Harness gate**: Control YES — the case runs the real `celestia` shim in a GUI Terminal. Observation
YES — it reads the `--json` output, the exit code, the Factory binary's own `auth status`, and a
screenshot of the GUI session.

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
- [ ] The VM `factory-lab` is running with its window up (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The deployed runtime the shim runs carries this Story (verify: `grep -c "^def _auth_without_runner" "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py"` prints `1`, and `grep -c "^def auth_before_runner" "$PRODUCT_ROOT/.factory-runtime/celestia/shared/transports/cli/login_command.py"` prints `1`)  

---

### TC-8.5-01: No runner, a signed-in Factory, so the CLI reads the state itself

**Priority**: Critical
**Design Ref**: `epics.md:2137-2139` (Story 8.5, FR-44); `designs/01-project-structure/modules.md:71`
(`ReadAuthStatusUseCase` read by `auth.status`); `designs/01-project-structure/README.md:141`, `:148`
(the CLI entry); `designs/01-project-structure/error-codes.md:57` (`celestia start` names the URL)

**Given** the guest product repo and Factory home, with no runner  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"
cd "$PRODUCT_ROOT"
"$CELESTIA" stop > "$RUN_DIR/evidence/tc-8501-stop.txt" 2>&1 || true
pgrep -f "runner_app.py --home $FACTORY_HOME" > "$RUN_DIR/evidence/tc-8501-runner-pids.txt" || true
cat "$RUN_DIR/evidence/tc-8501-runner-pids.txt"
```  
**Then** no runner serves this home  
(verify: `cat "$RUN_DIR/evidence/tc-8501-runner-pids.txt"` prints nothing)  
**And** the GUI session reads the Factory's sign-in  
(verify: `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" auth status --json > "$RUN_DIR/evidence/tc-8501-status.json"; cat "$RUN_DIR/evidence/tc-8501-status.json"` holds `"loggedIn": true`)  

**When** the User runs `celestia auth` with no runner, in a GUI Terminal  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
cd "$PRODUCT_ROOT"
"$CELESTIA" auth --json > "$RUN_DIR/evidence/tc-8501-auth.json" 2> "$RUN_DIR/evidence/tc-8501-auth-err.txt"
echo $? > "$RUN_DIR/evidence/tc-8501-exit.txt"
"$CELESTIA" auth > "$RUN_DIR/evidence/tc-8501-auth.txt" 2>> "$RUN_DIR/evidence/tc-8501-auth-err.txt"
echo $? > "$RUN_DIR/evidence/tc-8501-plain-exit.txt"
cat "$RUN_DIR/evidence/tc-8501-auth.json" "$RUN_DIR/evidence/tc-8501-exit.txt" \
  "$RUN_DIR/evidence/tc-8501-auth.txt" "$RUN_DIR/evidence/tc-8501-auth-err.txt"
```  
**Then** it answers the signed-in state and exits 0  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"], d["data"]["state"])' "$RUN_DIR/evidence/tc-8501-auth.json"` prints `CF000 verified`, and `cat "$RUN_DIR/evidence/tc-8501-exit.txt"` prints `0`)  
**And** the plain sentence says the Factory is logged in  
(verify: `cat "$RUN_DIR/evidence/tc-8501-auth.txt"` prints `Claude Code is logged in.`)  
**And** it never answers `CF601`  
(verify: `grep -c CF601 "$RUN_DIR/evidence/tc-8501-auth.json" "$RUN_DIR/evidence/tc-8501-auth.txt"` prints `0` for each file and `grep` exits 1)  
**And** the answer is the CLI's own read, not `control.auth`  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("method" in d["data"])' "$RUN_DIR/evidence/tc-8501-auth.json"` prints `False`, because the runner's `control.auth` carries `method` and the CLI presenter does not)  
**And** the GUI session is the session that read true  
(verify: `cua-vm` screenshot `$RUN_DIR/evidence/tc-8501-screen.png` shows the Terminal window and its
prompt; one line states that the window is a GUI session and its `auth status` matches
`tc-8501-status.json`)  

**Cleanup**:
```bash
: # the case changes no product state; the evidence files stay
```
