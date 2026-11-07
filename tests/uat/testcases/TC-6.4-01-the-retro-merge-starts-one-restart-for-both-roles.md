# TC-6.4-01: A merged Retro PR starts one Epic restart for the DM and the Review Lead

Proves Story 6.4 acceptance criterion 1 (`epics.md:1745-1747`, FR-35, AD-1): a merged Retro PR makes the
runner assemble one `restart` record that ends the Delivery Manager's and the Review Lead's sessions with
`end_reason: epic-restart`, each with a fresh relaunch, and sends each Role one notice keyed by the unit,
its last Story and the Role, that gives the Handover command first, with the unit and the request id its
schema requires, then the final save.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds the
plan, `retro/epic-6` adds one retrospective document, the stand-in `gh` names the PR, and two live shells
stand in for the two Role sessions. No real GitHub, keychain, product repo, Claude Code turn or User tmux
server is touched.

**Harness gate**: Control YES — the case drives the real runner, the real `celestia request` CLI, a scratch
`git` origin and the stand-in `gh` on the VM; no desktop click is needed. Observation YES — it reads
`registry/stop.json`, both inbox logs and both doorbell files, never the product's own report. Verdict:
runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.4-01: one restart record, two notices, each handover first

**Priority**: Critical
**Design Ref**: `modules/sessions/usecases/epic_restart_usecase.py`; `shared/domain/rules/epic_restart.py`
`epic_restart_notice`, `EPIC_RESTART_ROLES`; `shared/domain/entities/shutdown.py` `Relaunch.fresh`;
`modules/delivery/usecases/execute_request_usecase.py` `_epic_restart`; `02-factory-records/inbox.item.md`;
AD-1; FR-35

**Given** a harness home with the plan on `staging` (unit `epic-6`, last Story `6-3`, merged), a `retro/epic-6` PR with its `approve` verdict, and two registered Role sessions  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6401-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6401-harness.txt"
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
stories:
  - id: 6-3
    unit: epic-6
    title: The Epic closes
    kind: feature
    depends_on: []
    touches: ["src/observe/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-3
        sha256: 1f2e3d4c5b6a79880a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f6071
YAML
mkdir -p "$FACTORY/runs/6-3"
cat > "$FACTORY/runs/6-3/state.jsonl" <<'JSON'
{"id": "0199a6f0-0640-7000-8000-000000000642", "time": "2026-11-07T09:10:00Z", "agent": "dev", "kind": "run.state-changed", "request_id": "lab-1-dev:run:6-3:6401", "story_id": "6-3", "from": "merging", "to": "merged", "lab_id": "lab-1"}
JSON
SCRATCH=/tmp/cfuat-37/scratch-6401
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
    "id": "0199a6f0-0640-7000-8000-000000000001", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6401",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6401",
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
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6401-restart.txt" 2>&1
printf '%s\n' "{\"request_id\": \"delivery-manager:request:merge:51:${PR_SHA:0:12}:retro\", \"action\": \"merge\", \"pr\": 51, \"sha\": \"$PR_SHA\", \"work_unit\": \"epic-6\"}" \
  > "$RUN_DIR/evidence/tc-6401-merge-request.json"
# The merge runs inside the Delivery Manager's own process, so the runner binds the caller to that
# session; a call from the case's shell would answer CF207. The stand-in waits for the go file.
(
  while [ ! -e "$RUN_DIR/evidence/tc-6401-go" ]; do sleep 1; done
  celestia request < "$RUN_DIR/evidence/tc-6401-merge-request.json" \
    > "$RUN_DIR/evidence/tc-6401-merge.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
sleep 3600 & STANDIN_LEAD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6401-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_LEAD python3 "$HARNESS/write-session.py" review-lead review-lead "Ashblade" \
  > "$RUN_DIR/evidence/tc-6401-lead-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DM" "$STANDIN_LEAD" > "$RUN_DIR/evidence/tc-6401-standins.txt"
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6401-sha.txt"
cat "$RUN_DIR/evidence/tc-6401-dm-session.txt" "$RUN_DIR/evidence/tc-6401-lead-session.txt"
```  
**Then** the runner restarted over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6401-restart.txt"` prints `1`)  
**And** both Role shells are registered sessions (verify: `grep -c 'registered delivery-manager delivery-manager' "$RUN_DIR/evidence/tc-6401-dm-session.txt"` prints `1` and `grep -c 'registered review-lead review-lead' "$RUN_DIR/evidence/tc-6401-lead-session.txt"` prints `1`)  
**And** no restart record exists yet (verify: `test ! -e "$FACTORY_HOME/registry/stop.json"; echo $?` prints `0`)  

**When** the Delivery Manager asks for the Retro PR merge  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6401-sha.txt")
find "$FACTORY_HOME/registry/doorbell" -type f -name '*.bell' -delete 2>/dev/null || true
: > "$RUN_DIR/evidence/tc-6401-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-6401-merge.json" &&
    test -s "$FACTORY_HOME/registry/stop.json" && break
  sleep 1
done
python3 - "$FACTORY_HOME" "$FACTORY_HOME/gate/state/.factory" > "$RUN_DIR/evidence/tc-6401-facts.txt" <<'PY'
import json, pathlib, sys
home, factory = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
PREFIX = "runner:notice:epic-restart:"
stop = json.loads((home / "registry/stop.json").read_text(encoding="utf-8"))
print("mode", stop["mode"])
print("steps", len(stop["sessions"]))
for step in stop["sessions"]:
    print("step", step["agent_id"], step["phase"], step["end_reason"],
          step["relaunch"]["fresh"], step["relaunch"]["role"])
for agent in ("delivery-manager", "review-lead"):
    path = factory / "agents" / agent / "inbox.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    items = [row for row in rows if row["kind"] == "inbox.item"]
    notices = [row for row in items if row["request_id"].startswith(PREFIX)]
    print("notices", agent, len(notices))
    print("outcomes", agent, len([row for row in items if row.get("item") == "request-outcome"]))
    if notices:
        summary, key = notices[0]["summary"], notices[0]["request_id"]
        print("key", key)
        print("order", summary.index("celestia handover write --scope epic")
              < summary.index("celestia final-save"))
        print("unit", "--work-unit epic-6" in summary)
        print("request", "--request-id <id>" in summary)
    bell = home / "registry/doorbell" / f"{agent}.bell"
    try:
        lines = bell.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    print("wakes", agent, len([line for line in lines if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6401-merge.json" "$RUN_DIR/evidence/tc-6401-facts.txt"
```  
**Then** the merge answered `ok` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6401-merge.json"` prints `ok`)  
**And** the record is one `restart` with both steps (verify: `grep -c '^mode restart$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1` and `grep -c '^steps 2$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1`)  
**And** each step ends with `epic-restart` and a fresh relaunch of its Role (verify: `grep -c '^step delivery-manager notice epic-restart True delivery-manager$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1` and `grep -c '^step review-lead notice epic-restart True review-lead$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1`)  
**And** each Role's inbox holds exactly one Epic-restart notice and nothing else of that kind (verify: `grep -c '^notices delivery-manager 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1` and `grep -c '^notices review-lead 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1`)  
**And** the merge's own outcome item sits beside the notice for the Delivery Manager only, so the two are told apart (verify: `grep -c '^outcomes delivery-manager 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1` and `grep -c '^outcomes review-lead 0$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1`)  
**And** each notice is keyed by the unit, its last Story and the Role (verify: `grep -c '^key runner:notice:epic-restart:epic-6:6-3:delivery-manager$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1` and `grep -c '^key runner:notice:epic-restart:epic-6:6-3:review-lead$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1`)  
**And** each notice carries the Handover command before the save, naming the unit and the request id the schema requires (verify: `grep -c '^order True$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `2`, `grep -c '^unit True$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `2` and `grep -c '^request True$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `2`)  
**And** each Role's bell rang once for the notice and the Delivery Manager's rang once more for the merge outcome (verify: `grep -c '^wakes delivery-manager 2$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1` and `grep -c '^wakes review-lead 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-6401-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-6401-standins.txt")" 2>/dev/null || true
rm -rf /tmp/cfuat-37/scratch-6401
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
