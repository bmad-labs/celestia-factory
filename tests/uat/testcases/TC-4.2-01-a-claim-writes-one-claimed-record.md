# TC-4.2-01: A Lab claim answers `claimed` and writes one `run.state-changed`

Proves Story 4.2 acceptance criterion 1's success path (`epics.md:1254-1257`): the Delivery Manager runs
`celestia run set` with `to: claimed` for a ready Story and `lab-1`. Every `can_claim` check passes, and
the runner appends exactly one `run.state-changed` to
`.factory/runs/<story-id>/state.jsonl` with `from: null`, `to: claimed`, the Lab, the `origin/staging`
commit the Story worktree will start from, and both counters at 0.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` (its `README.md` names every file), a scratch home
`/tmp/cfuat-37/home` served by the real `runner_app.py`. The harness lays out a local bare `origin` with
`staging` and `main`, the gate clone with its `merge/` worktree, a `gh` stand-in and a `claude` stand-in.
The plan and the two Story specs are seeded into the gate's `merge/` worktree, because the PO's Plan PR
is the plan's only writer and this case must start from a plan that has already merged. The claim reads
the plan from that tree and the SHA from the clone's `origin/staging`, both of which the harness already
provides. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.2-01: one claim, one record, the staging SHA and two zero counters

**Priority**: Critical
**Design Ref**: `designs/README.md:163` (the canon `—` → `claimed` row and its DM writer);
`02-factory-records/run.state-changed.md` and `P_RUN_STATE.schema.json` (`lab_id` and `sha` required for
`claimed`); `03-ingress-api/rpc/agent.run.set.md`; `01-project-structure/modules.md` `story`;
`ARCHITECTURE-SPINE.md` AD-11, AD-20; FR-7, FR-31; `epics.md` Story 4.2

**Given** a fresh harness home whose runner answers, a merged plan of two Stories, and a DM shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4201-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4201-harness.txt"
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
  > "$RUN_DIR/evidence/tc-4201-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4201-session.txt"
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-4201-staging-sha.txt"
cat "$RUN_DIR/evidence/tc-4201-staging-sha.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4201-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4201-harness.txt"` prints `1`  
**And** the DM shell is registered as a session — verify: `grep -c 'registered delivery-manager delivery-manager Domain Keeper' "$RUN_DIR/evidence/tc-4201-session.txt"` prints `1`  

**When** the DM claims Story `4-2` for `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4201-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1", "reason": "Next ready Story in the global order"}
JSON
cat "$RUN_DIR/evidence/tc-4201-claim.json"
cp "$STATE" "$RUN_DIR/evidence/tc-4201-state.jsonl"
python3 - "$RUN_DIR/evidence/tc-4201-state.jsonl" \
  "$(cat "$RUN_DIR/evidence/tc-4201-staging-sha.txt")" > "$RUN_DIR/evidence/tc-4201-fields.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
print("records", len(rows))
one = rows[0]
print(one["kind"], one["agent"], one["from"], one["to"], one["lab_id"],
      one["sha"] == sys.argv[2].strip(), one["lab_loop"], one["review_cycle"])
PY
cat "$RUN_DIR/evidence/tc-4201-fields.txt"
```  
**Then** the answer is `ok`, and its data reads `from: null` and `to: claimed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"], d["data"]["from"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4201-claim.json"` prints `ok CF000 None claimed`  
**And** `.factory/runs/4-2/state.jsonl` holds exactly one `run.state-changed` written by the Delivery Manager — verify: `grep -c '^records 1$' "$RUN_DIR/evidence/tc-4201-fields.txt"` prints `1` and `grep -c '^run.state-changed delivery-manager' "$RUN_DIR/evidence/tc-4201-fields.txt"` prints `1`  
**And** it reads `from: null`, `to: claimed`, `lab_id: lab-1`, both counters at 0, and the SHA of `origin/staging` — verify: `grep -c '^run.state-changed delivery-manager None claimed lab-1 True 0 0$' "$RUN_DIR/evidence/tc-4201-fields.txt"` prints `1`  
**And** the record id the answer names is that record's id — verify: `python3 -c 'import json,sys; a=json.load(open(sys.argv[1]))["data"]["record_id"]; r=json.loads(open(sys.argv[2]).readline()); print(a==r["id"], r["request_id"])' "$RUN_DIR/evidence/tc-4201-claim.json" "$RUN_DIR/evidence/tc-4201-state.jsonl"` prints `True delivery-manager:run:4-2:claimed:1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
