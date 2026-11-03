# TC-4.2-04: A paused Factory refuses a claim with CF410, and resume lets it through

Proves Story 4.2 acceptance criterion 1's pause check (`epics.md:1256`, "the Factory is not paused
(`CF410`)") and its place in the order: the pause answers after the four readiness checks and before the
two guards. While paused the claim writes nothing; `celestia resume` then lets the same claim through and
one `run.state-changed` lands.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The plan and the two Story specs are seeded into the gate's `merge/` worktree. This case
needs two callers, because `control.pause` and `control.resume` are for the User only
(`designs/03-ingress-api/rpc/control.pause.md:8,40`; `rpc_server.py:199` refuses `CF201` from inside any
Agent session): the case's own shell is the User and sends the pause and the resume, and each claim runs in
a child shell that registers itself as `delivery-manager` first, so the claim is the DM call. Both go
through the real CLI, so `control.json` and the run log are the files the product itself writes. No real
GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] The case's own shell is the User: nothing has registered its pid as a session (verify: `test -z "$SESSION_PID"; echo $?` prints `0` before `env.sh` is sourced)  

---

### TC-4.2-04: paused, refused with `CF410`, resumed, claimed

**Priority**: Critical
**Design Ref**: `shared/domain/rules/budget_guard.py` `claim_refusal` (`CF410` before `CF408`/`CF409`);
`designs/README.md:163`; `01-project-structure/error-codes.md:38` (`CF410`); `01-project-structure/modules.md`
`control`; `03-ingress-api/rpc/control.pause.md:8,40` and `control.resume.md:8,40` (User only);
`shared/transports/rpc/rpc_server.py:199`; `ARCHITECTURE-SPINE.md` AD-2; `epics.md:1256`; FR-2, FR-7

**Given** a fresh harness home whose runner answers, a merged plan of two Stories, a paused Factory, and a DM child shell that registers itself  
```bash
export RUN_DIR
export PROJECT_ROOT
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
export HARNESS
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4204-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4204-harness.txt"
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
cat > "$RUN_DIR/dm-claim.sh" <<'SH'
# The Delivery Manager's own shell: it registers its own pid as the DM session, then claims in that session.
# The case's shell stays the User, which is the only caller `control.pause` and `control.resume` accept.
set -u
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4204-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4204-session.txt"
celestia run set <<JSON > "$RUN_DIR/evidence/tc-4204-claim-$1.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:$2", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4204-claim-$1.json"
SH
celestia pause > "$RUN_DIR/evidence/tc-4204-pause.txt" 2>&1
echo "pause-exit=$?" >> "$RUN_DIR/evidence/tc-4204-pause.txt"
cat "$RUN_DIR/evidence/tc-4204-pause.txt"
cp "$FACTORY_HOME/gate/state/.factory/control.json" "$RUN_DIR/evidence/tc-4204-control-paused.json"
cat "$RUN_DIR/evidence/tc-4204-control-paused.json"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4204-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4204-harness.txt"` prints `1`  
**And** the User's `celestia pause` exited 0 — verify: `grep -c '^pause-exit=0$' "$RUN_DIR/evidence/tc-4204-pause.txt"` prints `1`  
**And** `control.json` reads `"paused": true` — verify: `grep -c '"paused": true' "$RUN_DIR/evidence/tc-4204-control-paused.json"` prints `1`  

**When** the DM claims Story `4-2` while paused, then the User resumes and the DM claims it again  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl"
bash "$RUN_DIR/dm-claim.sh" paused 1
test -e "$STATE"
echo "state-exit=$?" > "$RUN_DIR/evidence/tc-4204-state-after-paused.txt"
cat "$RUN_DIR/evidence/tc-4204-state-after-paused.txt"
celestia resume > "$RUN_DIR/evidence/tc-4204-resume.txt" 2>&1
echo "resume-exit=$?" >> "$RUN_DIR/evidence/tc-4204-resume.txt"
cat "$RUN_DIR/evidence/tc-4204-resume.txt"
cp "$FACTORY_HOME/gate/state/.factory/control.json" "$RUN_DIR/evidence/tc-4204-control-resumed.json"
bash "$RUN_DIR/dm-claim.sh" resumed 2
cp "$STATE" "$RUN_DIR/evidence/tc-4204-state.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-4204-state.jsonl"
```  
**Then** the paused claim is refused with `CF410` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"])' "$RUN_DIR/evidence/tc-4204-claim-paused.json"` prints `refused CF410`  
**And** the paused claim wrote no run file — verify: `cat "$RUN_DIR/evidence/tc-4204-state-after-paused.txt"` prints `state-exit=1`  
**And** `celestia resume` exited 0 and `control.json` reads `"paused": false` — verify: `grep -c '^resume-exit=0$' "$RUN_DIR/evidence/tc-4204-resume.txt"` prints `1` and `grep -c '"paused": false' "$RUN_DIR/evidence/tc-4204-control-resumed.json"` prints `1`  
**And** the same claim after the resume answers `ok` with `to: claimed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["from"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4204-claim-resumed.json"` prints `ok None claimed`  
**And** exactly one `run.state-changed` landed, written by the Delivery Manager for `lab-1` — verify: `python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print(len(rs), rs[0]["agent"], rs[0]["lab_id"], rs[0]["to"])' "$RUN_DIR/evidence/tc-4204-state.jsonl"` prints `1 delivery-manager lab-1 claimed`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -f "$RUN_DIR/dm-claim.sh"
```
