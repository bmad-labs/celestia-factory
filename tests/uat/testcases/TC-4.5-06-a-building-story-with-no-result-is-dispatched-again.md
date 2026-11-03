# TC-4.5-06: A `building` Story with no result and no Dev Agent session is dispatched again

Proves Story 4.5 acceptance criteria 1 and 2 together (`epics.md:1285-1286`): the result read writes nothing
for a run with no result and no live session, so the same loop's reconcile pass dispatches it again. The
order of the two loop entries is what makes a killed Dev Agent recoverable.

**Status**: NOT RUN — written by Story 4.5's build; the verifier runs it on the VM.

**Host / environment**: the VM `factory-lab`, the shared harness, the `claude` stand-in that TC-4.3-01
writes, and a scratch home served by the real `runner_app.py`. The loop runs every 60 s. No real GitHub,
keychain or User tmux server is touched.

## Preconditions

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.5-06: the reconcile recovers a build the `Stop` hook never saw

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md:154-155`; `shared/domain/rules/build_result.py`
`has_result`; `shared/domain/rules/live_session.py` `live_dev_session`; `epics.md` Story 4.5

**Given** a fresh harness home with the plan of TC-4.3-01, a `building` Story `4-5` whose log holds  
no `run.build-result`, and no Dev Agent session
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4506-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4506-harness.txt"
. "$HARNESS/env.sh"
SCRATCH=/tmp/cfuat-37/scratch-4506
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 4 context\n' > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "context"
git -C "$SCRATCH" push --quiet origin HEAD:staging
git -C "$FACTORY_HOME/gate" fetch --quiet origin
git -C "$FACTORY_HOME/gate/merge" reset --quiet --hard origin/staging
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
cat > "$PLAN/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-5
    unit: epic-4
    title: Read the build result
    kind: feature
    depends_on: []
    touches: ["src/delivery/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-5
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Read the build result\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-5-build.md"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4506-session.txt" 2>&1
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4506-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-5:claimed:1", "story_id": "4-5", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4506-claim.json"
# The Dev boot's own move, then the session is gone before any result: a killed Dev Agent.
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" <<'PY'
import json, sys
path = sys.argv[1]
rows = [json.loads(line) for line in open(path, encoding="utf-8")]
last = dict(rows[-1])
last["id"] = "0199a6f0-0460-7000-8000-000000000460"
last["request_id"] = "lab-1-dev:run:4-5:building"
last["agent"] = "lab-1-dev"
last["from"], last["to"] = "claimed", "building"
last.pop("sha", None)
rows.append(last)
open(path, "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
print("seeded building")
PY
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); [d["sessions"].remove(s) for s in list(d["sessions"]) if s["agent_id"]=="lab-1-dev"]; json.dump(d, open(sys.argv[1], "w"))' \
  "$FACTORY_HOME/registry/sessions.json"
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4506-windows-before.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4506-windows-before.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4506-harness.txt"` prints `3`)  
**And** the run log ends at `building` and holds no result (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"], len([x for x in rows if x["kind"]=="run.build-result"]))' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `building 0`)  
**And** no Dev Agent session is registered (verify: `grep -c '"agent_id": "lab-1-dev"' "$FACTORY_HOME/registry/sessions.json"` prints `0`)  

**When** the loop runs once  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
for _ in $(seq 1 40); do
  grep -q '"agent_id": "lab-1-dev"' "$FACTORY_HOME/registry/sessions.json" && break
  sleep 5
done
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4506-windows-after.txt" 2>&1
cat "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" > "$RUN_DIR/evidence/tc-4506-run.jsonl"
cat "$RUN_DIR/evidence/tc-4506-windows-after.txt"
```
**Then** a Dev Agent session runs again in the Story's worktree (verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-5$' "$RUN_DIR/evidence/tc-4506-windows-after.txt"` prints `1`)  
**And** the runner registered the session as `lab-1-dev` (verify: `grep -c '"agent_id": "lab-1-dev"' "$FACTORY_HOME/registry/sessions.json"` prints `1`)  
**And** the result read wrote nothing, because the run had no result and no live session to read (verify: `grep -c '"kind":"run.build-result"' "$RUN_DIR/evidence/tc-4506-run.jsonl"` prints `0`)  
**And** the run is still `building`, so the re-dispatched Dev Agent keeps its own state (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"])' "$RUN_DIR/evidence/tc-4506-run.jsonl"` prints `building`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4506
```
