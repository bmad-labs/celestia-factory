# TC-4.2-05: A budget at 90 % answers CF408, and a plan window at 90 % answers CF409

Proves Story 4.2 acceptance criterion 1's two guards (`epics.md:1256`, "budget and plan limits are under
90 % (`CF408`, `CF409`)"): the daily budget at 90 % or more refuses the claim with `CF408`, and a plan
window at 90 % or more refuses it with `CF409`. Both answer after the pause and after every readiness
check, and neither writes a `run.state-changed`.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The plan and the two Story specs are seeded into the gate's `merge/` worktree. The meter
pass rewrites `budget.json` on every 60 s `loop` tick, so the case writes the seeded line and sends the
claim in one block, and copies the file back to show the line the runner read. The two cases need
different lines, so the second writes before its own claim. No real GitHub, keychain, product repo or User
tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] The Factory is not paused (verify: `grep -c '"paused": false' /tmp/cfuat-37/home/gate/state/.factory/control.json` prints `1` after the Given)  

---

### TC-4.2-05: the daily line, then the plan window, each answering its own code

**Priority**: High
**Design Ref**: `shared/domain/rules/budget_guard.py` `claim_refusal`; `shared/domain/constants/limits.py`
`CLAIM_STOP_SHARE`; `shared/domain/entities/budget.py` `spend_share()`, `RateWindow`;
`01-project-structure/error-codes.md:36-37` (`CF408`, `CF409`); `ARCHITECTURE-SPINE.md` AD-13; `epics.md:1256`; FR-7

**Given** a fresh harness home whose runner answers, a merged plan of two Stories, and a DM shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4205-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4205-harness.txt"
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
  > "$RUN_DIR/evidence/tc-4205-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4205-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4205-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4205-harness.txt"` prints `1`  

**When** the DM claims Story `4-2` with the day at 92 % of its line, then with a plan window at 95 %  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
cat > "$FACTORY/budget.json" <<'JSON'
{"day": "2026-11-03", "budget_usd": 25.0, "spent_usd": 23.0, "by_role": {},
 "guard": "claims-stopped", "guard_reason": "budget", "updated_at": "2026-11-03T09:00:00Z"}
JSON
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4205-claim-budget.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4205-claim-budget.json"
cp "$FACTORY/budget.json" "$RUN_DIR/evidence/tc-4205-budget-read.json"
test -e "$FACTORY/runs/4-2/state.jsonl"
echo "state-exit=$?" > "$RUN_DIR/evidence/tc-4205-state-after-budget.txt"
cat "$RUN_DIR/evidence/tc-4205-state-after-budget.txt"
cat > "$FACTORY/budget.json" <<'JSON'
{"day": "2026-11-03", "budget_usd": 25.0, "spent_usd": 2.0, "by_role": {},
 "guard": "claims-stopped", "guard_reason": "plan", "updated_at": "2026-11-03T09:01:00Z",
 "five_hour": {"used_pct": 95.0, "resets_at": "2026-11-03T12:00:00Z"}}
JSON
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4205-claim-window.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:2", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4205-claim-window.json"
cp "$FACTORY/budget.json" "$RUN_DIR/evidence/tc-4205-window-read.json"
test -e "$FACTORY/runs/4-2/state.jsonl"
echo "state-exit=$?" > "$RUN_DIR/evidence/tc-4205-state-after-window.txt"
cat "$RUN_DIR/evidence/tc-4205-state-after-window.txt"
```  
**Then** the runner read the seeded day line: `spent_usd` 23 of `budget_usd` 25 — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["spent_usd"], d["budget_usd"])' "$RUN_DIR/evidence/tc-4205-budget-read.json"` prints `23.0 25.0`  
**And** the claim is refused with `CF408`, and the message names the daily budget — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"], "budget" in d["message"])' "$RUN_DIR/evidence/tc-4205-claim-budget.json"` prints `refused CF408 True`  
**And** no `run.state-changed` was written — verify: `cat "$RUN_DIR/evidence/tc-4205-state-after-budget.txt"` prints `state-exit=1`  
**And** the runner read the seeded plan window: `five_hour.used_pct` 95 — verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["five_hour"]["used_pct"])' "$RUN_DIR/evidence/tc-4205-window-read.json"` prints `95.0`  
**And** the claim is refused with `CF409`, and the message names the plan limit — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"], "plan" in d["message"])' "$RUN_DIR/evidence/tc-4205-claim-window.json"` prints `refused CF409 True`  
**And** no `run.state-changed` was written — verify: `cat "$RUN_DIR/evidence/tc-4205-state-after-window.txt"` prints `state-exit=1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
