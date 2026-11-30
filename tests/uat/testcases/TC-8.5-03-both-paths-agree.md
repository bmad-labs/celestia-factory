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

## Preconditions

- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py"; echo $?` prints `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The VM `factory-lab` is running with its window up (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No runner serves the home (verify: `pgrep -f "runner_app.py --home $FACTORY_HOME"` prints nothing)  

---

### TC-8.5-03: A runner answers the method, the local read answers the state, and the states agree

**Priority**: Critical
**Design Ref**: `epics.md:2144-2145` (Story 8.5, FR-44); `designs/01-project-structure/modules.md:56`
(`control.auth`), `:71` (`ReadAuthStatusUseCase` has no `method`); `designs/01-project-structure/README.md:148`

**Given** a runner brought up with an empty Blueprint, so the court never starts  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence" "$PRODUCT_ROOT/uat-empty-blueprint"
cd "$PRODUCT_ROOT"
"$CELESTIA" start "$PRODUCT_ROOT/uat-empty-blueprint" > "$RUN_DIR/evidence/tc-8503-start.txt" 2>&1
echo $? > "$RUN_DIR/evidence/tc-8503-start-exit.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 90 2 -- test -S "$FACTORY_HOME/registry/runner.sock"
cat "$RUN_DIR/evidence/tc-8503-start.txt" "$RUN_DIR/evidence/tc-8503-start-exit.txt"
```  
**Then** the start refuses the empty Blueprint and the runner stays listening  
(verify: `cat "$RUN_DIR/evidence/tc-8503-start.txt"` holds `CF604`, and the wait prints `met after <n>s`)  
**And** the Factory is signed in  
(verify: `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" auth status --json` holds `"loggedIn": true`)  

**When** the User asks `auth` with the runner up, stops, and asks again with no runner  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
cd "$PRODUCT_ROOT"
"$CELESTIA" auth --json > "$RUN_DIR/evidence/tc-8503-runner.json" 2>&1
"$CELESTIA" stop > "$RUN_DIR/evidence/tc-8503-stop.txt" 2>&1
"$CELESTIA" auth --json > "$RUN_DIR/evidence/tc-8503-local.json" 2>&1
python3 -c 'import json,sys
runner = json.load(open(sys.argv[1]))
local = json.load(open(sys.argv[2]))
print("runner-state", runner["data"]["state"])
print("local-state", local["data"]["state"])
print("states-agree", runner["data"]["state"] == local["data"]["state"])' \
  "$RUN_DIR/evidence/tc-8503-runner.json" "$RUN_DIR/evidence/tc-8503-local.json" \
  > "$RUN_DIR/evidence/tc-8503-compare.txt"
cat "$RUN_DIR/evidence/tc-8503-runner.json" "$RUN_DIR/evidence/tc-8503-local.json" \
  "$RUN_DIR/evidence/tc-8503-compare.txt"
```  
**Then** the runner answer is the `control.auth` shape  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"]); print("method" in d)' "$RUN_DIR/evidence/tc-8503-runner.json"` prints `verified` and `True`)  
**And** the local answer is the CLI shape, with no `method` and no `url`  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"]); print("method" in d); print("url" in d)' "$RUN_DIR/evidence/tc-8503-local.json"` prints `verified`, `False` and `False`)  
**And** the two paths agree  
(verify: `grep -c '^states-agree True$' "$RUN_DIR/evidence/tc-8503-compare.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
rm -rf "$PRODUCT_ROOT/uat-empty-blueprint"
"$CELESTIA" stop > /dev/null 2>&1 || true
```
