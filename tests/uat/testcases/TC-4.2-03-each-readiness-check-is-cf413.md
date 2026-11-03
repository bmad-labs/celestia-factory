# TC-4.2-03: Each readiness check refuses with CF413 and names the check

Proves Story 4.2 acceptance criterion 1's four readiness checks (`epics.md:1256`): a work unit without
`approved_by`, a `depends_on` Story whose status is not `done`, a running Story whose `touches` overlap,
and another Lab that still holds the Story each refuse the claim with `CF413`, and the message names the
check that failed. Nothing is written for the refused Story.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The plan of three Stories and the two Story specs are seeded into the gate's `merge/`
worktree. Each check needs a different plan or run log, so the driver rewrites the one condition, calls
`celestia run set`, and restores the home before the next call; a Story's run log is a seeded line
because `celestia run set` is its only writer. No real GitHub, keychain, product repo or User tmux server
is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git`, `tmux` and `python3` are on `PATH` (verify: `uv --version`, `git --version`, `tmux -V` and `python3 -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-4.2-03: four conditions, four `CF413`, and not one record

**Priority**: Critical
**Design Ref**: `shared/domain/rules/can_claim.py`, `shared/domain/rules/touches_overlap.py`,
`shared/domain/entities/run.py` `held_elsewhere`; `designs/README.md:163` (`CF413` checks);
`01-project-structure/error-codes.md:41` (`CF413` names the failed check); `ARCHITECTURE-SPINE.md` AD-20;
`epics.md:1256`; FR-7, FR-31

**Given** a fresh harness home whose runner answers, a merged plan of three Stories, and a DM shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4203-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4203-harness.txt"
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
  - id: 4-3
    unit: epic-4
    title: Dispatch a fresh Dev Agent per Story
    kind: feature
    depends_on: []
    touches: ["src/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-3
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Create and close named Labs\nstatus: done\n---\n' > "$SPECS/spec-4-1-create-labs.md"
printf -- '---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-4-2-claim.md"
printf -- '---\ntitle: Dispatch a fresh Dev Agent per Story\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-4-3-dispatch.md"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4203-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4203-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4203-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4203-harness.txt"` prints `1`  

**When** the DM claims Story `4-2` four times, each with one readiness condition broken  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
python3 - > "$RUN_DIR/evidence/tc-4203-checks.txt" 2>&1 <<'PY'
import json, os, pathlib, shutil, subprocess

home = pathlib.Path(os.environ["FACTORY_HOME"])
specs = home / "gate/merge/.ai-aftifacts/implementation-artifacts"
runs = home / "gate/state/.factory/runs"
evidence = pathlib.Path(os.environ["RUN_DIR"]) / "evidence"
program = (specs / "factory-plan.yaml").read_text(encoding="utf-8")
approved = "    approved_by: 0199a6f0-0310-7000-8000-000000000310\n"


def seed(plan=program, lock="done", log=None, story="4-2"):
    (specs / "factory-plan.yaml").write_text(plan, encoding="utf-8")
    (specs / "spec-4-1-create-labs.md").write_text(
        f"---\ntitle: Create and close named Labs\nstatus: {lock}\n---\n", encoding="utf-8")
    shutil.rmtree(runs, ignore_errors=True)
    if log is not None:
        path = runs / story / "state.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(log) + "\n", encoding="utf-8")


def claim(tag, request_id):
    params = {"request_id": request_id, "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
    done = subprocess.run(["celestia", "run", "set"], input=json.dumps(params),
                          capture_output=True, text=True)
    (evidence / f"tc-4203-{tag}.json").write_text(done.stdout, encoding="utf-8")
    answer = json.loads(done.stdout)
    return answer["status"], answer["code"], answer["message"]


# 1. The work unit carries no `approved_by`.
seed(plan=program.replace(approved, ""))
status, code, message = claim("approved-by", "delivery-manager:run:4-2:claimed:1")
print("approved_by", status, code, "approved_by" in message, sep=" ")

# 2. The dependency `4-1` is not done.
seed(lock="in-progress")
status, code, message = claim("dependency", "delivery-manager:run:4-2:claimed:2")
print("depends_on", status, code, "4-1" in message, sep=" ")

# 3. Story `4-3` runs now and its `src/**` overlaps this Story's `src/story/**`.
seed(log={"id": "0199a6f0-0400-7000-8000-000000000400", "time": "2026-11-03T09:00:00Z",
          "agent": "lab-2-dev", "kind": "run.state-changed", "request_id": "seed:4-3:building",
          "story_id": "4-3", "from": "claimed", "to": "building", "lab_id": "lab-2",
          "lab_loop": 0, "review_cycle": 0}, story="4-3")
status, code, message = claim("touches", "delivery-manager:run:4-2:claimed:3")
print("touches", status, code, "4-3" in message, sep=" ")

# 4. `lab-2` still holds Story `4-2` in `parked`.
seed(log={"id": "0199a6f0-0401-7000-8000-000000000401", "time": "2026-11-03T09:05:00Z",
          "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "seed:4-2:parked",
          "story_id": "4-2", "from": "claimed", "to": "parked", "lab_id": "lab-2",
          "lab_loop": 0, "review_cycle": 0})
status, code, message = claim("held", "delivery-manager:run:4-2:claimed:4")
print("holder", status, code, "lab-2" in message, sep=" ")

held = (runs / "4-2/state.jsonl").read_text(encoding="utf-8").splitlines()
print("records-after-refusals", len(held), json.loads(held[0])["to"], sep=" ")
PY
cat "$RUN_DIR/evidence/tc-4203-checks.txt"
```  
**Then** a unit without `approved_by` is refused `CF413` naming `approved_by` — verify: `grep -c '^approved_by refused CF413 True$' "$RUN_DIR/evidence/tc-4203-checks.txt"` prints `1`  
**And** a dependency that is not `done` is refused `CF413` naming Story `4-1` — verify: `grep -c '^depends_on refused CF413 True$' "$RUN_DIR/evidence/tc-4203-checks.txt"` prints `1`  
**And** a running Story with overlapping `touches` is refused `CF413` naming Story `4-3` — verify: `grep -c '^touches refused CF413 True$' "$RUN_DIR/evidence/tc-4203-checks.txt"` prints `1`  
**And** another Lab holding the Story is refused `CF413` naming `lab-2` — verify: `grep -c '^holder refused CF413 True$' "$RUN_DIR/evidence/tc-4203-checks.txt"` prints `1`  
**And** no refusal wrote a claim: the Story's log still holds the one seeded move — verify: `grep -c '^records-after-refusals 1 parked$' "$RUN_DIR/evidence/tc-4203-checks.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
