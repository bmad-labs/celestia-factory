# TC-4.2-02: A claim for a Story the plan lacks answers CF411 and writes nothing

Proves Story 4.2 acceptance criterion 1's first check (`epics.md:1256`): `can_claim` reads
`factory-plan.yaml` first, and a Story id the plan does not list is refused with `CF411`. No
`run.state-changed` is written, so the Story gains no run and no Lab.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The plan is seeded into the gate's `merge/` worktree with two Stories, `4-1` and `4-2`.
The case claims `4-9`, an id that plan does not list, which is what the Delivery Manager sends when it
reads a Story from the wrong blueprint revision. No real GitHub, keychain, product repo or User tmux
server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-4.2-02: an unknown Story is refused, and no run file appears

**Priority**: High
**Design Ref**: `designs/01-project-structure/error-codes.md:39` (`CF411`); `03-ingress-api/rpc/agent.run.set.md`
Errors; `shared/files/repositories/yaml_plan_repository.py` `story()`; `epics.md:1256`; FR-7

**Given** a fresh harness home whose runner answers, a merged plan of two Stories, and a DM shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4202-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4202-harness.txt"
. "$HARNESS/env.sh"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-1
    unit: epic-4
    title: Create and close named Labs
    kind: feature
    depends_on: []
    touches: ["src/labs/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 4-2
    unit: epic-4
    title: Claim the next ready Story
    kind: feature
    depends_on: ["4-1"]
    touches: ["src/story/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Create and close named Labs\nstatus: done\n---\n' > "$SPECS/spec-4-1-create-labs.md"
printf -- '---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-4-2-claim.md"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4202-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4202-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4202-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4202-harness.txt"` prints `1`  

**When** the DM claims Story `4-9` for `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4202-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-9:claimed:1", "story_id": "4-9", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4202-claim.json"
ls "$FACTORY_HOME/gate/state/.factory/runs" > "$RUN_DIR/evidence/tc-4202-runs.txt" 2>&1
echo "runs-ls-exit=$?" >> "$RUN_DIR/evidence/tc-4202-runs.txt"
cat "$RUN_DIR/evidence/tc-4202-runs.txt"
```  
**Then** the answer is refused with `CF411`, and its message names `factory-plan.yaml` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"], "factory-plan.yaml" in d["message"])' "$RUN_DIR/evidence/tc-4202-claim.json"` prints `refused CF411 True`  
**And** no `runs/4-9/` folder exists — verify: `grep -c '^4-9$' "$RUN_DIR/evidence/tc-4202-runs.txt"` prints `0`  
**And** no record under `runs/` names Story `4-9` — verify: `grep -rl '"story_id": "4-9"' "$FACTORY_HOME/gate/state/.factory/runs" 2>/dev/null | wc -l | tr -d ' '` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
