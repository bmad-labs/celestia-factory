# TC-5.2-01: A ready PR moves to `reviewing` with its packet

Proves Story 5.2 acceptance criteria 1 and 2 (`epics.md:1496-1504`, AD-21): given a Story PR whose SHA
carries `factory-quality` and `factory-quality/tests` `success` and one Holdout Scenario `pass`, the Review
Lead's `celestia run set` with `to: reviewing` writes one `validating → reviewing` record, and its answer
carries `data.review_packet` naming both checks and `HS-07: pass`.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` (its `README.md` names every file), a scratch home
`/tmp/cfuat-37/home` served by the real `runner_app.py`. The case seeds the three moves before the review
(`claimed`, `building`, `validating`) because they are the precondition, not the behaviour under test, and
it replaces the harness's `gh` shim with one that answers `commits/<sha>/check-runs` from a file. No real
GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.2-01: one `reviewing` move, one record, a packet of two checks and one Scenario

**Priority**: Critical
**Design Ref**: `designs/README.md` canon `validating → reviewing` row; `01-project-structure/modules.md`
`story` (`SetRunStateUseCase`); `07-sequences/02-validate-and-review.puml`; `02-factory-records/run.state-changed.md`;
`04-egress-api/github.md` "CI results by SHA"; `shared/domain/rules/review_packet.py`; AD-14, AD-18, AD-21

**Given** a harness home with a merged plan, green check runs, one passing Scenario, and the Story at
`validating` on the PR SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5201-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5201-harness.txt"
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
cat > "$RUN_DIR/evidence/tc-5201-checks.json" <<'JSON'
{"check_runs": [
  {"name": "factory-quality", "status": "completed", "conclusion": "success",
   "app": {"slug": "celestia-factory"}},
  {"name": "factory-quality/tests", "status": "completed", "conclusion": "success",
   "app": {"slug": "celestia-factory"}}
]}
JSON
cat > /tmp/cfuat-37/bin/gh <<SH
#!/bin/sh
case "\$*" in
  *"/check-runs"*)
    python3 -c 'import json, os, sys, time
with open(os.environ["UAT_GH_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"argv": sys.argv[1:], "time": time.time()}) + "\n")' "\$@"
    cat "$RUN_DIR/evidence/tc-5201-checks.json" ;;
  *) exec python3 "$HARNESS/fake-gh.py" "\$@" ;;
esac
SH
chmod +x /tmp/cfuat-37/bin/gh
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0520-7000-8000-000000000520", "time": "2026-11-04T09:00:00Z", "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "seed:4-2:claimed", "story_id": "4-2", "from": null, "to": "claimed", "lab_id": "lab-1", "sha": "$(git --git-dir "$UAT_ORIGIN" rev-parse staging)", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0520-7000-8000-000000000521", "time": "2026-11-04T09:01:00Z", "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "seed:4-2:building", "story_id": "4-2", "from": "claimed", "to": "building", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0520-7000-8000-000000000522", "time": "2026-11-04T09:02:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0520-7000-8000-000000000523", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5201-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5201-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5201-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5201-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5201-session.txt"` prints `1`  

**When** the Review Lead moves the run to `reviewing` at that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl"
celestia run set <<JSON > "$RUN_DIR/evidence/tc-5201-reviewing.json" 2>&1
{"request_id": "review-lead:run:4-2:reviewing", "story_id": "4-2", "to": "reviewing", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "pr": 42}
JSON
cat "$RUN_DIR/evidence/tc-5201-reviewing.json"
cp "$STATE" "$RUN_DIR/evidence/tc-5201-state.jsonl"
grep 'repos/acme/uat37/commits/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345/check-runs' \
  "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-5201-gh-check-runs.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-5201-gh-check-runs.jsonl"
python3 - "$RUN_DIR/evidence/tc-5201-reviewing.json" "$RUN_DIR/evidence/tc-5201-state.jsonl" \
  > "$RUN_DIR/evidence/tc-5201-facts.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
data = answer["data"]
last = rows[-1]
print("answer", answer["status"], answer["code"], data["from"], data["to"])
print("records", len(rows))
print("last", last["agent"], last["from"], last["to"], last["sha"], last["pr"])
print("packet:")
print(data["review_packet"])
PY
cat "$RUN_DIR/evidence/tc-5201-facts.txt"
```  
**Then** the answer is `ok` and the move is `validating → reviewing` — verify: `grep -c '^answer ok CF000 validating reviewing$' "$RUN_DIR/evidence/tc-5201-facts.txt"` prints `1`  
**And** one record was appended, written by the Review Lead, naming the SHA and the PR — verify: `grep -c '^records 4$' "$RUN_DIR/evidence/tc-5201-facts.txt"` prints `1` and `grep -c '^last review-lead validating reviewing 3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345 42$' "$RUN_DIR/evidence/tc-5201-facts.txt"` prints `1`  
**And** the answer's `data.review_packet` names both checks and the Scenario — verify: `grep -c '^factory-quality: success$' "$RUN_DIR/evidence/tc-5201-facts.txt"` prints `1`, `grep -c '^factory-quality/tests: success$' "$RUN_DIR/evidence/tc-5201-facts.txt"` prints `1`, `grep -c '^HS-07: pass$' "$RUN_DIR/evidence/tc-5201-facts.txt"` prints `1`  
**And** the packet holds nothing else — verify: `python3 -c 'import json,sys; p=json.load(open(sys.argv[1]))["data"]["review_packet"].splitlines(); print(p)' "$RUN_DIR/evidence/tc-5201-reviewing.json"` prints `['## CI at 3f9a1c2', 'factory-quality: success', 'factory-quality/tests: success', '', '## Holdout Scenarios at 3f9a1c2', 'HS-07: pass']`  
**And** the runner read the check runs once, at that SHA, through `gh` — verify: `python3 -c 'import json,sys; a=json.loads(open(sys.argv[1]).readline())["argv"]; print(a)' "$RUN_DIR/evidence/tc-5201-gh-check-runs.jsonl"` prints `['api', 'repos/acme/uat37/commits/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345/check-runs', '--paginate']`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
