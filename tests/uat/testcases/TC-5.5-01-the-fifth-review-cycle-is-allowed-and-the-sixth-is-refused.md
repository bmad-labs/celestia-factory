# TC-5.5-01: The fifth Review Cycle is allowed and the sixth is refused

Proves Story 5.5 acceptance criterion 1 and the spec's `FIFTH_CYCLE`, `SIXTH_REFUSED` and `D8` rows
(`epics.md:1561-1565`, `designs/README.md:171`, AD-21, FR-11): the DM's claim from `reviewing` at
`review_cycle` 4 lands and writes `review_cycle` 5, and the next claim from 5 writes no record and answers
`CF413` whose message names `review_cycle`, the five cycles and the rescue, which is the only way the DM
learns to rescue. `celestia records tail --record run-state --story-id 5-5 --n 1` shows that count.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-08/`), 19/19 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds the run because the four earlier moves are the precondition. No real
GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.5-01 (first part): the fifth cycle lands and the newest record holds it

**Priority**: Critical
**Design Ref**: `designs/README.md:171` "reviewing → claimed"; `shared/domain/rules/can_claim.py`
`REVIEW_STATES`; `shared/domain/entities/run.py:46,114`; `00-project-structure/configuration.md:83`;
`shared/domain/constants/timings.py:8`; AD-21; FR-11

**Given** a harness home, the Story `5-5` in the plan, and its run at `reviewing` with `review_cycle` 4  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5501-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5501-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The review loop and the rescue share one design.
    approved_by: 0199a6f0-0550-7000-8000-000000000550
stories:
  - id: 5-5
    unit: epic-5
    title: Rescue after five Review Cycles
    kind: feature
    depends_on: []
    touches: ["src/review/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-5
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
STAGING_SHA=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
python3 - "$FACTORY" "$STAGING_SHA" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, staging, pr_sha = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
state = factory / "runs/5-5/state.jsonl"
state.parent.mkdir(parents=True, exist_ok=True)
rows = [
    (None, "claimed", "delivery-manager", {"lab_id": "lab-1", "sha": staging}),
    ("claimed", "building", "lab-1-dev", {}),
    ("building", "validating", "lab-1-validator", {"lab_id": "lab-1", "sha": pr_sha}),
    ("validating", "reviewing", "review-lead", {"lab_id": "lab-1", "sha": pr_sha}),
]
lines = []
for index, (before, after, agent, extra) in enumerate(rows):
    row = {
        "id": f"0199a6f0-0550-7000-8000-0000000005{index:02d}",
        "time": f"2026-11-04T09:0{index}:00Z",
        "agent": agent,
        "kind": "run.state-changed",
        "request_id": f"seed:5-5:{after}",
        "story_id": "5-5",
        "from": before,
        "to": after,
        "lab_loop": 0,
        "review_cycle": 4,
        **extra,
    }
    lines.append(json.dumps(row) + "\n")
state.write_text("".join(lines), encoding="utf-8")
print("seeded 4 moves at review_cycle 4, staging", staging)
PY
grep -qx 'runs/5-5/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/5-5/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
  > "$RUN_DIR/evidence/tc-5501-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5501-session.txt"
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5501-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5501-harness.txt"` prints `1`)  
**And** the run log ends at `reviewing` with 4 cycles spent (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"], r["review_cycle"])' "$FACTORY/runs/5-5/state.jsonl"` prints `reviewing 4`)  
**And** the Delivery Manager shell is registered as a session (verify: `grep -c 'registered delivery-manager delivery-manager Nahida' "$RUN_DIR/evidence/tc-5501-session.txt"` prints `1`)  

**When** the Delivery Manager claims the Story back  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5501-fifth-body.json" 2>&1
{"request_id": "delivery-manager:run:5-5:review:5", "story_id": "5-5", "to": "claimed", "lab_id": "lab-1"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-5501-fifth-exit.txt"
cat "$RUN_DIR/evidence/tc-5501-fifth-body.json" "$RUN_DIR/evidence/tc-5501-fifth-exit.txt"
tail -n 1 "$FACTORY/runs/5-5/state.jsonl" > "$RUN_DIR/evidence/tc-5501-fifth-record.json"
```  
**Then** the call answered `ok` with exit code `0` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5501-fifth-body.json"` prints `1` and `grep -c '^exit=0$' "$RUN_DIR/evidence/tc-5501-fifth-exit.txt"` prints `1`)  
**And** the claim wrote one `reviewing → claimed` record that spends the fifth cycle (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["from"], r["to"], r["lab_id"])' "$RUN_DIR/evidence/tc-5501-fifth-record.json"` prints `reviewing claimed lab-1` and `python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["review_cycle"], r["lab_loop"])' "$RUN_DIR/evidence/tc-5501-fifth-record.json"` prints `5 0`)  

### TC-5.5-01 (second part): the sixth claim is `CF413` and writes nothing

**Priority**: Critical
**Design Ref**: `shared/domain/rules/can_claim.py` `REVIEW_STATES` and the `review_cycle` refusal;
`01-project-structure/error-codes.md:41` `CF413`; `modules/story/usecases/set_run_state_usecase.py`
`_check_claim`; FR-11

**Given** the same Story back at `reviewing` with 5 cycles spent, and the earlier log to compare with  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
STAGING_SHA=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
python3 - "$FACTORY" "$STAGING_SHA" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, staging, pr_sha = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
state = factory / "runs/5-5/state.jsonl"
rows = [
    (None, "claimed", "delivery-manager", {"lab_id": "lab-1", "sha": staging}),
    ("claimed", "building", "lab-1-dev", {}),
    ("building", "validating", "lab-1-validator", {"lab_id": "lab-1", "sha": pr_sha}),
    ("validating", "reviewing", "review-lead", {"lab_id": "lab-1", "sha": pr_sha}),
]
lines = []
for index, (before, after, agent, extra) in enumerate(rows):
    row = {
        "id": f"0199a6f0-0551-7000-8000-0000000005{index:02d}",
        "time": f"2026-11-04T10:0{index}:00Z",
        "agent": agent,
        "kind": "run.state-changed",
        "request_id": f"seed:5-5:spent:{after}",
        "story_id": "5-5",
        "from": before,
        "to": after,
        "lab_loop": 0,
        "review_cycle": 5,
        **extra,
    }
    lines.append(json.dumps(row) + "\n")
state.write_text("".join(lines), encoding="utf-8")
print("seeded 4 moves at review_cycle 5")
PY
wc -l < "$FACTORY/runs/5-5/state.jsonl" > "$RUN_DIR/evidence/tc-5501-lines-before.txt"
cat "$RUN_DIR/evidence/tc-5501-lines-before.txt"
```  
**Then** the run log ends at `reviewing` with 5 cycles spent (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"], r["review_cycle"])' "$FACTORY/runs/5-5/state.jsonl"` prints `reviewing 5`)  

**When** the Delivery Manager claims the sixth cycle  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5501-sixth-body.json" 2>&1
{"request_id": "delivery-manager:run:5-5:review:6", "story_id": "5-5", "to": "claimed", "lab_id": "lab-1"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-5501-sixth-exit.txt"
cat "$RUN_DIR/evidence/tc-5501-sixth-body.json" "$RUN_DIR/evidence/tc-5501-sixth-exit.txt"
wc -l < "$FACTORY/runs/5-5/state.jsonl" > "$RUN_DIR/evidence/tc-5501-lines-after.txt"
diff "$RUN_DIR/evidence/tc-5501-lines-before.txt" "$RUN_DIR/evidence/tc-5501-lines-after.txt" \
  > "$RUN_DIR/evidence/tc-5501-lines.diff"
cat "$RUN_DIR/evidence/tc-5501-lines.diff"
python3 - "$RUN_DIR/evidence/tc-5501-sixth-body.json" > "$RUN_DIR/evidence/tc-5501-refusal.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
message = answer["message"]
print("status:", answer["status"])
print("code:", answer["code"])
print("names-review_cycle:", "review_cycle" in message)
print("names-the-five:", "has spent 5 Review Cycles" in message)
print("names-the-cap:", "the cap of 5" in message)
print("names-the-rescue:", "`rescue` Escalation" in message)
PY
cat "$RUN_DIR/evidence/tc-5501-refusal.txt"
celestia records tail --record run-state --story-id 5-5 --n 1 \
  > "$RUN_DIR/evidence/tc-5501-run-state-tail.json" 2>&1
cat "$RUN_DIR/evidence/tc-5501-run-state-tail.json"
python3 - "$RUN_DIR/evidence/tc-5501-run-state-tail.json" \
  > "$RUN_DIR/evidence/tc-5501-tail-facts.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
[record] = answer["data"]["records"]
print("tail-move:", record["from"], record["to"])
print("tail-count:", record["review_cycle"])
PY
cat "$RUN_DIR/evidence/tc-5501-tail-facts.txt"
```  
**Then** the claim is refused `CF413` with exit code `3` (verify: `grep -c '^status: refused$' "$RUN_DIR/evidence/tc-5501-refusal.txt"` prints `1`, `grep -c '^code: CF413$' "$RUN_DIR/evidence/tc-5501-refusal.txt"` prints `1` and `grep -c '^exit=3$' "$RUN_DIR/evidence/tc-5501-sixth-exit.txt"` prints `1`)  
**And** the message names `review_cycle`, the five cycles, the cap and the rescue (verify: `grep -c '^names-review_cycle: True$' "$RUN_DIR/evidence/tc-5501-refusal.txt"` prints `1`, `grep -c '^names-the-five: True$' "$RUN_DIR/evidence/tc-5501-refusal.txt"` prints `1`, `grep -c '^names-the-cap: True$' "$RUN_DIR/evidence/tc-5501-refusal.txt"` prints `1` and `grep -c '^names-the-rescue: True$' "$RUN_DIR/evidence/tc-5501-refusal.txt"` prints `1`)  
**And** no record was written (verify: `test -s "$RUN_DIR/evidence/tc-5501-lines.diff"; echo $?` prints `1`)  
**And** the run-state tail the DM reads before it rescues answers the count and the move (verify: `grep -c '^tail-count: 5$' "$RUN_DIR/evidence/tc-5501-tail-facts.txt"` prints `1` and `grep -c '^tail-move: validating reviewing$' "$RUN_DIR/evidence/tc-5501-tail-facts.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
