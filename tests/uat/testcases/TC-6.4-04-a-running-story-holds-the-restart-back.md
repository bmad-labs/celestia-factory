# TC-6.4-04: A Story of the unit still running keeps the Epic restart waiting

Proves Story 6.4 acceptance criterion 4 (`epics.md:1755-1757`, FR-35, D5): the restart happens only after
the last Story of the Epic is merged or parked. A re-planned unit can gain work after its Retro PR merged, so
a Story of the unit that still occupies a Lab makes the runner write no restart record, send no notice, and
keep the merge's ask in `registry/epic-restart.json`; that ask refuses the Delivery Manager's claim of the next
unit's first Story (`CF413`, reason `epic-restart`), the `loop` entry asks again, and the restart lands once the
Delivery Manager parks that Story through `celestia run set`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds a
plan whose unit has one Story in `building`, `retro/epic-6` adds one retrospective document, and two shells
stand in for the Role sessions. No real GitHub, keychain, product repo, Claude Code turn or User tmux server
is touched.

**Harness gate**: Control YES — the case drives the real runner and the real `celestia request` and
`celestia run set` CLIs on the VM, each from the Role's own process, and waits up to 150 s for the `loop`
entry. Every state move goes through the runner: the journal discards a state file the case edits by hand. Observation YES — it reads `registry/stop.json`,
`registry/epic-restart.json`, both inbox logs and the runner log, never the product's own report. Verdict:
runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.4-04: the unit's running Story holds the restart back, and the ask survives it

**Priority**: High
**Design Ref**: `shared/domain/rules/epic_restart.py` `unit_still_running`;
`modules/sessions/usecases/epic_restart_usecase.py` `_guard`, `_hold`, `retry`;
`shared/domain/entities/epic_restart_ask.py`; `shared/files/repositories/json_epic_restart_repository.py`;
`shared/domain/rules/can_claim.py` `restart_pending`; `modules/story/usecases/set_run_state_usecase.py`
`_restart_pending`; `sessions_module.py` `loop` entry `sessions.epic-restart`; AD-1; FR-35

**Given** a harness home, a plan whose unit has a `building` Story, a `retro/epic-6` PR with its `approve` verdict, and two registered Role sessions  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6404-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6404-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS" "$FACTORY_HOME/work/delivery-manager" "$FACTORY_HOME/work/review-lead"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature ends the Epic.
    approved_by: 0199a6f0-0640-7000-8000-000000000640
  - id: epic-7
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The next Epic starts.
    approved_by: 0199a6f0-0640-7000-8000-000000000641
stories:
  - id: 6-2
    unit: epic-6
    title: Problems the User files become Stories
    kind: feature
    depends_on: []
    touches: ["src/observe/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 7-1
    unit: epic-7
    title: The next Epic starts here
    kind: feature
    depends_on: []
    touches: ["src/next/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-7-1
        sha256: 2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a
YAML
mkdir -p "$FACTORY/runs/6-2"
cat > "$FACTORY/runs/6-2/state.jsonl" <<'JSON'
{"id":"0199a6f0-0640-7000-8000-000000000644","time":"2026-11-07T09:00:00Z","agent":"lab-1-dev","kind":"run.state-changed","request_id":"lab-1-dev:run:6-2:6404","story_id":"6-2","from":"claimed","to":"building","lab_id":"lab-1"}
JSON
SCRATCH=/tmp/cfuat-37/scratch-6404
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b retro/epic-6 origin/staging
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 6 retrospective\n\n## Findings\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
printf 'last_updated: 11-07-2026 10:00\ndevelopment_status:\n  epic-6-retrospective: done\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective"
git -C "$SCRATCH" push -q origin retro/epic-6
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0640-7000-8000-000000000004", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6404",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6404",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "retro/epic-6", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Epic 6 retrospective"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6404-restart.txt" 2>&1
printf '%s\n' "{\"request_id\": \"delivery-manager:request:merge:51:${PR_SHA:0:12}:retro\", \"action\": \"merge\", \"pr\": 51, \"sha\": \"$PR_SHA\", \"work_unit\": \"epic-6\"}" \
  > "$RUN_DIR/evidence/tc-6404-merge-request.json"
printf '%s\n' '{"request_id": "delivery-manager:run:7-1:claim:6404", "story_id": "7-1", "to": "claimed", "lab_id": "lab-1"}' \
  > "$RUN_DIR/evidence/tc-6404-claim-request.json"
printf '%s\n' '{"request_id": "delivery-manager:run:6-2:park:6404", "story_id": "6-2", "to": "parked", "reason": "the last Story of the unit ends"}' \
  > "$RUN_DIR/evidence/tc-6404-park-request.json"
# The merge, the claim and the park run inside the Delivery Manager's own process, so the runner binds the
# caller to that session; a call from the case's shell would answer CF207. The stand-in waits for each go file.
(
  while [ ! -e "$RUN_DIR/evidence/tc-6404-go" ]; do sleep 1; done
  celestia request < "$RUN_DIR/evidence/tc-6404-merge-request.json" \
    > "$RUN_DIR/evidence/tc-6404-merge.json" 2>&1
  sleep 12
  celestia run set < "$RUN_DIR/evidence/tc-6404-claim-request.json" \
    > "$RUN_DIR/evidence/tc-6404-claim.json" 2>&1
  while [ ! -e "$RUN_DIR/evidence/tc-6404-park-go" ]; do sleep 1; done
  celestia run set < "$RUN_DIR/evidence/tc-6404-park-request.json" \
    > "$RUN_DIR/evidence/tc-6404-park.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
sleep 3600 & STANDIN_LEAD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6404-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_LEAD python3 "$HARNESS/write-session.py" review-lead review-lead "Ashblade" \
  > "$RUN_DIR/evidence/tc-6404-lead-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DM" "$STANDIN_LEAD" > "$RUN_DIR/evidence/tc-6404-standins.txt"
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6404-sha.txt"
cat "$RUN_DIR/evidence/tc-6404-restart.txt"
```  
**Then** the runner restarted over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6404-restart.txt"` prints `1`)  
**And** Story 6-2's run reads `building` (verify: `grep -c '"to":"building"' "$FACTORY/runs/6-2/state.jsonl"` prints `1`)  

**When** the Delivery Manager merges the Retro PR while that Story still builds  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6404-sha.txt")
: > "$RUN_DIR/evidence/tc-6404-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-6404-claim.json" && break
  sleep 1
done
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-6404-runner.log"
python3 - "$FACTORY_HOME" > "$RUN_DIR/evidence/tc-6404-facts.txt" <<'PY'
import json, pathlib, sys
home = pathlib.Path(sys.argv[1])
PREFIX = "runner:notice:epic-restart:"
print("stop_present", (home / "registry/stop.json").exists())
ask_path = home / "registry/epic-restart.json"
asks = json.loads(ask_path.read_text(encoding="utf-8")) if ask_path.exists() else []
print("asks", len(asks))
for ask in asks:
    print("ask", ask["work_unit"], ask["story_id"])
for agent in ("delivery-manager", "review-lead"):
    path = home / "gate/state/.factory/agents" / agent / "inbox.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    items = [row for row in rows if row["kind"] == "inbox.item"]
    print("notices", agent, len([row for row in items if row["request_id"].startswith(PREFIX)]))
    print("outcomes", agent, len([row for row in items if row.get("item") == "request-outcome"]))
PY
cat "$RUN_DIR/evidence/tc-6404-merge.json" "$RUN_DIR/evidence/tc-6404-facts.txt" \
  "$RUN_DIR/evidence/tc-6404-claim.json"
```  
**Then** the merge still answered `ok`, because a running Story never refuses the Retro merge (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6404-merge.json"` prints `ok`)  
**And** no restart record was written (verify: `grep -c '^stop_present False$' "$RUN_DIR/evidence/tc-6404-facts.txt"` prints `1`)  
**And** neither Role's inbox holds an Epic-restart notice, while the merge's own outcome item sits in the Delivery Manager's inbox alone (verify: `grep -c '^notices delivery-manager 0$' "$RUN_DIR/evidence/tc-6404-facts.txt"` prints `1`, `grep -c '^notices review-lead 0$' "$RUN_DIR/evidence/tc-6404-facts.txt"` prints `1`, `grep -c '^outcomes delivery-manager 1$' "$RUN_DIR/evidence/tc-6404-facts.txt"` prints `1` and `grep -c '^outcomes review-lead 0$' "$RUN_DIR/evidence/tc-6404-facts.txt"` prints `1`)  
**And** the refusal kept the ask, marked by the unit and its last Story (verify: `grep -c '^asks 1$' "$RUN_DIR/evidence/tc-6404-facts.txt"` prints `1` and `grep -c '^ask epic-6 6-2$' "$RUN_DIR/evidence/tc-6404-facts.txt"` prints `1`)  
**And** the Delivery Manager cannot claim the next unit's first Story while that ask holds it (verify: `python3 -c 'import json,sys; answer=json.load(open(sys.argv[1])); print(answer["code"], "epic-restart" in answer["message"], "epic-6" in answer["message"])' "$RUN_DIR/evidence/tc-6404-claim.json"` prints `CF413 True True`)  
**And** the runner logged why it waits (verify: `grep -c 'epic-6: Story 6-2 has not ended; the Epic restart waits' "$RUN_DIR/evidence/tc-6404-runner.log"` prints `1` or more)  

**When** the Delivery Manager parks Story 6-2, taking the unit to its last Story ended  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-6404-park-go"
for _ in $(seq 1 30); do
  test -s "$RUN_DIR/evidence/tc-6404-park.json" && break
  sleep 1
done
for _ in $(seq 1 30); do
  test -s "$FACTORY_HOME/registry/stop.json" && break
  sleep 5
done
python3 - "$FACTORY_HOME" > "$RUN_DIR/evidence/tc-6404-retry.txt" <<'PY'
import json, pathlib, sys
home = pathlib.Path(sys.argv[1])
PREFIX = "runner:notice:epic-restart:"
ask_path = home / "registry/epic-restart.json"
asks = json.loads(ask_path.read_text(encoding="utf-8")) if ask_path.exists() else []
print("ask_units", ",".join(sorted(ask["work_unit"] for ask in asks)) or "-")
stop_path = home / "registry/stop.json"
stop = json.loads(stop_path.read_text(encoding="utf-8")) if stop_path.exists() else {"sessions": []}
print("steps", len(stop["sessions"]))
for agent in ("delivery-manager", "review-lead"):
    path = home / "gate/state/.factory/agents" / agent / "inbox.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    notices = [row for row in rows if row["kind"] == "inbox.item" and row["request_id"].startswith(PREFIX)]
    print("notices", agent, len(notices))
    print("key", notices[0]["request_id"] if notices else "-")
PY
cat "$RUN_DIR/evidence/tc-6404-retry.txt" "$RUN_DIR/evidence/tc-6404-park.json"
```  
**Then** the park ran through the runner and answered `ok` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6404-park.json"` prints `ok`)  
**And** Story 6-2 reads `parked`, so the unit has no Story left that runs (verify: `grep -c '"to":"parked"' "$FACTORY/runs/6-2/state.jsonl"` prints `1`)  
**And** the held ask became a real restart: one record with both steps (verify: `grep -c '^steps 2$' "$RUN_DIR/evidence/tc-6404-retry.txt"` prints `1`)  
**And** each Role holds one notice keyed by the unit, Story 6-2 and the Role (verify: `grep -c '^notices delivery-manager 1$' "$RUN_DIR/evidence/tc-6404-retry.txt"` prints `1`, `grep -c '^key runner:notice:epic-restart:epic-6:6-2:delivery-manager$' "$RUN_DIR/evidence/tc-6404-retry.txt"` prints `1` and `grep -c '^key runner:notice:epic-restart:epic-6:6-2:review-lead$' "$RUN_DIR/evidence/tc-6404-retry.txt"` prints `1`)  
**And** the pending ask is dropped once the steps land (verify: `grep -c '^ask_units -$' "$RUN_DIR/evidence/tc-6404-retry.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-6404-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-6404-standins.txt")" 2>/dev/null || true
rm -rf /tmp/cfuat-37/scratch-6404
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
