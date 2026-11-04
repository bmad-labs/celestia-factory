# TC-5.4-01: A send-back wakes the DM and spends one Review Cycle

Proves Story 5.4 acceptance criterion 5 and the Review Cycle half of criterion 1 (`epics.md:1544-1546`,
`epics.md:1551-1555`, AD-21, FR-10): when the Review Lead writes one verdict, the runner writes exactly one
`verdict` `inbox.item` to the Delivery Manager whose `ref` is the verdict path and follows it with one wake,
and the DM's claim moves `reviewing → claimed` with `review_cycle` +1 and no Lab loop.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds the moves before the verdict because they are the precondition. No real
GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.4-01: one verdict item, one wake, one Review Cycle

**Priority**: Critical
**Design Ref**: `02-factory-records/inbox.item.md`; `02-factory-records/review.verdict.md` "Read by";
`01-project-structure/modules.md` `SubmitVerdictUseCase`; `shared/domain/rules/review_verdict.py`; AD-11,
AD-21; FR-10

**Given** a harness home with green checks, one passing Scenario, the Story at `reviewing`, and a `review-lead` session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5401-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5401-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0540-7000-8000-000000000540
stories:
  - id: 4-2
    unit: epic-4
    title: The Delivery Manager settles review comments
    kind: feature
    depends_on: []
    touches: ["src/story/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
python3 - "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, sys
path, sha = sys.argv[1], sys.argv[2]
state = json.load(open(path, encoding="utf-8"))
state["checks"] = {sha: [{"name": "factory-quality", "status": "completed", "conclusion": "success",
                          "app": {"slug": "celestia-factory"}}]}
json.dump(state, open(path, "w", encoding="utf-8"), indent=2)
PY
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0540-7000-8000-000000000540", "time": "2026-11-04T09:00:00Z", "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "seed:4-2:claimed", "story_id": "4-2", "from": null, "to": "claimed", "lab_id": "lab-1", "sha": "$(git --git-dir "$UAT_ORIGIN" rev-parse staging)", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0540-7000-8000-000000000541", "time": "2026-11-04T09:01:00Z", "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "seed:4-2:building", "story_id": "4-2", "from": "claimed", "to": "building", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0540-7000-8000-000000000542", "time": "2026-11-04T09:02:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0540-7000-8000-000000000544", "time": "2026-11-04T09:02:30Z", "agent": "review-lead", "kind": "run.state-changed", "request_id": "seed:4-2:reviewing", "story_id": "4-2", "from": "validating", "to": "reviewing", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0540-7000-8000-000000000543", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5401-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5401-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5401-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5401-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5401-session.txt"` prints `1`  

**When** the Review Lead sends back one finding, then the DM claims the Story back  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
celestia review verdict <<'JSON' > "$RUN_DIR/evidence/tc-5401-verdict.json" 2>&1
{"request_id": "review-lead:verdict:42:3f9a1c2b7d4e", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 1 finding.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends; the User decides the unlock rule."}]}
JSON
cat "$RUN_DIR/evidence/tc-5401-verdict.json"
sh -c '
  . "$HARNESS/env.sh"
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
    > "$RUN_DIR/evidence/tc-5401-dm-session.txt" 2>&1
  celestia run set <<"JSON"
{"request_id": "delivery-manager:claim:4-2:review", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-5401-claim.json" 2>&1
cat "$RUN_DIR/evidence/tc-5401-claim.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-5401-dm-inbox.jsonl"
tail -n 1 "$FACTORY/runs/4-2/state.jsonl" > "$RUN_DIR/evidence/tc-5401-claim-record.json"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-5401-dm-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence/tc-5401-dm-inbox.jsonl" "$RUN_DIR/evidence/tc-5401-claim-record.json" \
  "$PR_SHA" "$RUN_DIR/evidence/tc-5401-dm-bell.txt" > "$RUN_DIR/evidence/tc-5401-facts.txt" <<'PY'
import json, sys
items = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
item = [entry for entry in items if entry["kind"] == "inbox.item"][0]
record = json.load(open(sys.argv[2], encoding="utf-8"))
try:
    bell = open(sys.argv[4], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("item", item["to"], item["item"])
print("ref", item["ref"])
print("summary", item["summary"])
print("items", len([entry for entry in items if entry["kind"] == "inbox.item"]))
print("move", record["from"], record["to"], record["lab_id"])
print("cycles", record["review_cycle"], record["lab_loop"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
print("path", f"reviews/42/{sys.argv[3]}.json")
PY
cat "$RUN_DIR/evidence/tc-5401-facts.txt"
```  
**Then** the verdict call answered `ok` with its path — verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5401-verdict.json"` prints `1`  
**And** the DM's inbox holds exactly one `verdict` item pointing at the verdict file — verify: `grep -c '^item delivery-manager verdict$' "$RUN_DIR/evidence/tc-5401-facts.txt"` prints `1`, `grep -c '^items 1$' "$RUN_DIR/evidence/tc-5401-facts.txt"` prints `1` and `grep -c '^ref reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json$' "$RUN_DIR/evidence/tc-5401-facts.txt"` prints `1`  
**And** the runner rang the DM's doorbell once for that item — verify: `grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-5401-facts.txt"` prints `1`  
**And** the item's summary names the verdict and its finding count — verify: `grep -c '^summary Review verdict: send-back, 1 finding.$' "$RUN_DIR/evidence/tc-5401-facts.txt"` prints `1`  
**And** the claim moved the run `reviewing → claimed` in the same Lab — verify: `grep -c '^move reviewing claimed lab-1$' "$RUN_DIR/evidence/tc-5401-facts.txt"` prints `1`  
**And** that claim spent one Review Cycle and no Lab loop — verify: `grep -c '^cycles 1 0$' "$RUN_DIR/evidence/tc-5401-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
