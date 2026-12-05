# TC-9.13-01: The runner runs the code it deployed

Proves Story 9.13 (`epics.md:2506-2520`; CAP-13 `SPEC.md:168-173`; FR-25, AD-1): the first
`celestia start` writes a launchd job that names the deployed runtime, and a runner change merged to
`main` reloads the running runner after its sessions restarted, so the next request runs the new code
with the live Agents undisturbed.

**Status**: **NOT RUN** — drivable on `factory-lab`, not scheduled. No court was started for this Story.

**Host / environment**: the VM `factory-lab`, with the real runner, the real court and the guest's scratch
product repo. The host is not the test bed.

**Harness gate**: Control FULL — the agent can start the VM, a court on the scratch repo, a real
`celestia start`, and merge a Proposal PR on the scratch repo. Observation FULL — the plist,
`registry/runtime.json`, `registry/sessions.json`, the runner pid, the runner log and
`celestia status --json` are readable; the reload shows as a changed pid and a changed `runtime_sha`.
The gate is unmeasured until the case runs; no run is scheduled. The product's own report is never the
observation.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the guest checkout of this branch (verify: `grep -c "reload_after_exit" "$PROJECT_ROOT/runtime/celestia/shared/domain/apis/launchd_api.py"` prints `1`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The product's `origin/main` holds this runtime (verify: `git -C "$PRODUCT_ROOT" show origin/main:.factory-runtime/VERSION` equals `cat "$PROJECT_ROOT/runtime/VERSION"`)  
- [ ] The court's launchd job is not loaded (verify: `launchctl print "gui/$(id -u)/dev.celestia.$(basename "$FACTORY_HOME").runner"` exits non-zero)  

---

### Scenario 1: The first start writes a job that names the deployed runtime

**Priority**: Critical
**Design Ref**: `epics.md:2512-2513`; CAP-13 `SPEC.md:168-173`; AD-1, AD-9; G1

**Given** a Factory home with no runner loaded and a product `origin/main` that holds `.factory-runtime/`  
```bash
export FACTORY_HOME PRODUCT_ROOT RUN_DIR
test ! -e "$FACTORY_HOME/registry/runtime.json" && echo "no record yet"
git -C "$PRODUCT_ROOT" rev-parse origin/main > "$RUN_DIR/evidence/tc-91301-main.txt"
```  
**When** `celestia start <blueprint path>` runs  
```bash
export FACTORY_HOME PRODUCT_ROOT RUN_DIR
PRODUCT_NAME="$(basename "$FACTORY_HOME")"
LABEL="dev.celestia.${PRODUCT_NAME}.runner"
celestia start "$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/tc-91301-start.txt" 2>&1 || true
plutil -extract ProgramArguments json -o "$RUN_DIR/evidence/tc-91301-plist.json" \
  "$HOME/Library/LaunchAgents/$LABEL.plist"
jq -r .sha "$FACTORY_HOME/registry/runtime.json" > "$RUN_DIR/evidence/tc-91301-sha.txt"
```  
**Then** the job's program is the deployed tree and no argument names the User's checkout  
(verify: `jq -r '.[3]' "$RUN_DIR/evidence/tc-91301-plist.json"` equals
`$FACTORY_HOME/runtime/<sha>/celestia/apps/runner_app.py`, where `<sha>` is
`$RUN_DIR/evidence/tc-91301-sha.txt`, and `grep -c "$PRODUCT_ROOT" "$RUN_DIR/evidence/tc-91301-plist.json"` prints `0`)  

**And** `celestia status --json` names that same SHA and the runner answers  
(verify: `celestia status --json | jq -r .data.runtime_sha` equals `<sha>` from
`$RUN_DIR/evidence/tc-91301-sha.txt`)  

---

### Scenario 2: A merged runner change reloads the runner and the next request runs it

**Priority**: Critical
**Design Ref**: `epics.md:2515-2520`; CAP-13 `SPEC.md:171-173`; AD-1, G2, G3

**Given** a live court whose runner serves the current deploy, and a Proposal PR that changes the runner with a marker line in `runtime/celestia/` merged to `main`, then copied into the product's `.factory-runtime/celestia/` and pushed  
```bash
export PROJECT_ROOT FACTORY_HOME RUN_DIR
OLD_SHA="$(jq -r .sha "$FACTORY_HOME/registry/runtime.json")"
OLD_PID="$(pgrep -f "runner_app.py --home $(printf %s "$FACTORY_HOME")" | head -1)"
printf '%s\n%s\n' "$OLD_SHA" "$OLD_PID" > "$RUN_DIR/evidence/tc-91302-before.txt"
jq -r '.sessions[] | [.agent_id, .session_id] | @tsv' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/tc-91302-sessions-before.json"
git -C "$PRODUCT_ROOT" show origin/main:.factory-runtime/celestia/apps/runner_app.py \
  | grep -c "MARKER_9_13" > "$RUN_DIR/evidence/tc-91302-marker-source.txt"
```  
**When** the deploy installs the merge, the deploy's sessions restart, and one `loop` runs  
```bash
export FACTORY_HOME RUN_DIR
python3 - <<'PY'
import json, pathlib, time
home = pathlib.Path(__import__('os').environ['FACTORY_HOME'])
old = open(pathlib.Path(__import__('os').environ['RUN_DIR']) / 'evidence/tc-91302-before.txt').read().split()
sha = json.loads((home / 'registry/runtime.json').read_text())['sha']
deadline = time.time() + 180
while time.time() < deadline:
    pid = __import__('subprocess').run(
        ['pgrep', '-f', f'runner_app.py --home {home}'], capture_output=True, text=True
    ).stdout.split()
    if pid and pid[0] != old[1]:
        print(sha, pid[0])
        break
    time.sleep(2)
PY
```  
**Then** `celestia status --json` names the new SHA and the deployed tree holds the marker  
(verify: `celestia status --json | jq -r .data.runtime_sha` differs from
`$RUN_DIR/evidence/tc-91302-before.txt` line 1, and
`grep -c "MARKER_9_13" "$FACTORY_HOME/runtime/<new sha>/celestia/apps/runner_app.py"` prints `1`)  

**And** the live sessions are still registered with their own ids, so the reload adopted them  
(verify: `jq -r '.sessions[] | [.agent_id, .session_id] | @tsv' "$FACTORY_HOME/registry/sessions.json"`
still names every Agent that was live in `$RUN_DIR/evidence/tc-91302-sessions-before.json`)  

**And** the plist names the new tree  
(verify: `plutil -extract ProgramArguments json -o - "$HOME/Library/LaunchAgents/dev.celestia.$(basename "$FACTORY_HOME").runner.plist" | jq -r '.[3]'`
holds `/runtime/<new sha>/`)  

## Cleanup

- [ ] Stop the court with `celestia stop`; leave its records in place.  
- [ ] Close the Proposal PR if the run opened one, and delete its branch.  
- [ ] Keep the run's evidence folder.  
- [ ] Restore any config value lowered for the run, and say so in the summary.  
- [ ] Stop the VM with `tart-box stop`, then write the result after `tart-box status` says it is off.  
