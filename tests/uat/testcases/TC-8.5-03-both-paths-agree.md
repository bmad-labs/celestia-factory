# TC-8.5-03: Both paths agree on the same machine

Proves Story 8.5 acceptance criterion 3 (`epics.md:2144-2145`, FR-44): with a runner running,
`celestia auth` answers from `control.auth` as it does today, and the two paths name the same login
state on the same machine.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`; a guest Terminal window driven
through `cua-vm`, because the guest's Claude credential sits in the login keychain and an SSH session
reads `loggedIn: false`. The guest product repo and Factory home are the ones this run already
installed. No GitHub write, no product edit and no Agent turn.

**Harness gate**: Control YES — the case runs the real `celestia start`, `auth` and `stop` in a GUI
Terminal. Observation YES — it reads both `--json` answers and compares their `state`.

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
- [ ] No runner serves the home (verify: `pgrep -f "runner_app.py --home $FACTORY_HOME"` prints nothing)  

---

### TC-8.5-03: A runner answers `control.auth`, the CLI answers `auth.status`, and the states agree

**Priority**: Critical
**Design Ref**: `epics.md:2144-2145` (Story 8.5, FR-44); `designs/01-project-structure/modules.md:56`
(`control.auth`), `:71` (`ReadAuthStatusUseCase` returns `state` and no `method`); `designs/01-project-structure/README.md:148`

**Given** a runner brought up with an empty Blueprint, so the court never starts  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence" "$PRODUCT_ROOT/uat-empty-blueprint"
cd "$PRODUCT_ROOT"
"$CELESTIA" start --json "$PRODUCT_ROOT/uat-empty-blueprint" \
  > "$RUN_DIR/evidence/tc-8503-start.json" 2> "$RUN_DIR/evidence/tc-8503-start-err.txt"
echo $? > "$RUN_DIR/evidence/tc-8503-start-exit.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 90 2 -- test -S "$FACTORY_HOME/registry/runner.sock"
cat "$RUN_DIR/evidence/tc-8503-start.json" "$RUN_DIR/evidence/tc-8503-start-exit.txt" \
  "$RUN_DIR/evidence/tc-8503-start-err.txt"
```  
**Then** the start refuses the empty Blueprint with `CF604` and the runner stays listening  
(verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["code"])' "$RUN_DIR/evidence/tc-8503-start.json"` prints `CF604`, the wait prints `met after <n>s`, and `cat "$RUN_DIR/evidence/tc-8503-start-err.txt"` prints nothing)  
**And** the Factory is signed in  
(verify: `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" auth status --json` holds `"loggedIn": true`)  

**When** the User asks `auth` with the runner up, stops, and asks again with no runner  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
cd "$PRODUCT_ROOT"
"$CELESTIA" auth --json > "$RUN_DIR/evidence/tc-8503-runner.json" 2> "$RUN_DIR/evidence/tc-8503-runner-err.txt"
"$CELESTIA" stop > "$RUN_DIR/evidence/tc-8503-stop.txt" 2>&1
"$CELESTIA" auth --json > "$RUN_DIR/evidence/tc-8503-local.json" 2> "$RUN_DIR/evidence/tc-8503-local-err.txt"
python3 -c 'import json,sys
runner = json.load(open(sys.argv[1]))
local = json.load(open(sys.argv[2]))
print("runner-state", runner["data"]["state"])
print("local-state", local["data"]["state"])
print("states-agree", runner["data"]["state"] == local["data"]["state"])' \
  "$RUN_DIR/evidence/tc-8503-runner.json" "$RUN_DIR/evidence/tc-8503-local.json" \
  > "$RUN_DIR/evidence/tc-8503-compare.txt"
cat "$RUN_DIR/evidence/tc-8503-runner.json" "$RUN_DIR/evidence/tc-8503-local.json" \
  "$RUN_DIR/evidence/tc-8503-compare.txt" "$RUN_DIR/evidence/tc-8503-runner-err.txt" \
  "$RUN_DIR/evidence/tc-8503-local-err.txt"
```  
**Then** the runner answer is the `control.auth` shape: `state` and `method`, no `url`  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"]); print(d["data"]["state"]); print("method" in d["data"]); print("url" in d["data"])' "$RUN_DIR/evidence/tc-8503-runner.json"` prints `CF000`, `verified`, `True` and `False`)  
**And** the local answer is the `auth.status` shape, with no `method` and no `url`  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"]); print(d["data"]["state"]); print("method" in d["data"]); print("url" in d["data"])' "$RUN_DIR/evidence/tc-8503-local.json"` prints `CF000`, `verified`, `False` and `False`)  
**And** the two paths agree  
(verify: `grep -c '^states-agree True$' "$RUN_DIR/evidence/tc-8503-compare.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
rm -rf "$PRODUCT_ROOT/uat-empty-blueprint"
cd "$PRODUCT_ROOT"
"$CELESTIA" stop > /dev/null 2>&1 || true
```
