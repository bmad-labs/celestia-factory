# TC-6.4-02: With no final save the Epic restart ends both sessions and logs the miss

Proves Story 6.4 acceptance criterion 1 (`epics.md:1745-1747`, FR-35, AD-1): the restart runs the one
shutdown order, so each session that never calls `celestia final-save` is signalled after the 180 s timeout,
ends with `end_reason: epic-restart`, and its missed save is written to the runner log.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The same seed as
`TC-6.4-01`, with two shell stand-ins that never call `celestia final-save`. No real GitHub, keychain,
product repo, Claude Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner and the real `celestia request` CLI on the
VM and waits for the real 180 s timeout. Observation YES — it reads `registry/stop.json`, the registry, the
`session.ended` records and the runner log, never the product's own report. Verdict: runnable on
`factory-lab`; the run spends about 4 minutes of wall clock.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.4-02: the timeout ends both sessions with `epic-restart`

**Priority**: Critical
**Design Ref**: `modules/sessions/usecases/advance_stop_usecase.py`; `modules/sessions/usecases/epic_restart_usecase.py`;
`02-factory-records/session.ended.md`; `shared/domain/rules/epic_restart.py`; AD-1; FR-35

**Given** a harness home, a `retro/epic-6` PR with its `approve` verdict, and two registered Role sessions  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6402-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6402-harness.txt"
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
stories: []
YAML
SCRATCH=/tmp/cfuat-37/scratch-6402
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
    "id": "0199a6f0-0640-7000-8000-000000000002", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6402",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6402",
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
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6402-restart.txt" 2>&1
printf '%s\n' "{\"request_id\": \"delivery-manager:request:merge:51:${PR_SHA:0:12}:retro\", \"action\": \"merge\", \"pr\": 51, \"sha\": \"$PR_SHA\", \"work_unit\": \"epic-6\"}" \
  > "$RUN_DIR/evidence/tc-6402-merge-request.json"
# The merge runs inside the Delivery Manager's own process, so the runner binds the caller to that
# session; a call from the case's shell would answer CF207. The stand-in waits for the go file.
(
  while [ ! -e "$RUN_DIR/evidence/tc-6402-go" ]; do sleep 1; done
  celestia request < "$RUN_DIR/evidence/tc-6402-merge-request.json" \
    > "$RUN_DIR/evidence/tc-6402-merge.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
sleep 3600 & STANDIN_LEAD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6402-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_LEAD python3 "$HARNESS/write-session.py" review-lead review-lead "Ashblade" \
  > "$RUN_DIR/evidence/tc-6402-lead-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DM" "$STANDIN_LEAD" > "$RUN_DIR/evidence/tc-6402-standins.txt"
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6402-sha.txt"
cat "$RUN_DIR/evidence/tc-6402-restart.txt"
```  
**Then** the runner restarted over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6402-restart.txt"` prints `1`)  
**And** the two stand-ins are live pids (verify: `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-6402-standins.txt")"; echo $?` prints `0`)  

**When** the Delivery Manager merges the Retro PR and neither Role calls `celestia final-save`  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6402-sha.txt")
: > "$RUN_DIR/evidence/tc-6402-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-6402-merge.json" && break
  sleep 1
done
for _ in $(seq 1 60); do
  python3 - "$FACTORY" <<'PY' && break
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
def ended(agent):
    path = factory / "agents" / agent / "sessions.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    return [row for row in rows if row["kind"] == "session.ended" and row["end_reason"] == "epic-restart"]
sys.exit(0 if ended("delivery-manager") and ended("review-lead") else 1)
PY
  sleep 5
done
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-6402-registry.json"
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-6402-runner.log"
python3 - "$FACTORY_HOME" "$FACTORY" "$RUN_DIR/evidence/tc-6402-standins.txt" \
  > "$RUN_DIR/evidence/tc-6402-facts.txt" <<'PY'
import json, pathlib, sys
home, factory = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
standins = pathlib.Path(sys.argv[3]).read_text(encoding="utf-8").split()
registry = json.loads((home / "registry/sessions.json").read_text(encoding="utf-8"))
pids = {str(entry["pid"]) for entry in registry["sessions"]}
for agent in ("delivery-manager", "review-lead"):
    path = factory / "agents" / agent / "sessions.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    ended = [row for row in rows if row["kind"] == "session.ended"]
    print("ended", agent, len(ended), ended[0]["end_reason"] if ended else "-",
          ended[0]["final_save"] if ended else "-")
print("standins_kept", sum(1 for pid in standins if pid in pids))
print("stop_present", (home / "registry/stop.json").exists())
PY
cat "$RUN_DIR/evidence/tc-6402-merge.json" "$RUN_DIR/evidence/tc-6402-facts.txt"
```  
**Then** the merge answered `ok` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6402-merge.json"` prints `ok`)  
**And** each Role has one `session.ended` for the Epic restart, with no save (verify: `grep -c '^ended delivery-manager 1 epic-restart False$' "$RUN_DIR/evidence/tc-6402-facts.txt"` prints `1` and `grep -c '^ended review-lead 1 epic-restart False$' "$RUN_DIR/evidence/tc-6402-facts.txt"` prints `1`)  
**And** neither ended session is left in the registry (verify: `grep -c '^standins_kept 0$' "$RUN_DIR/evidence/tc-6402-facts.txt"` prints `1`)  
**And** the restart record is gone, because a relaunch that failed keeps it and a finished one does not (verify: `grep -c '^stop_present False$' "$RUN_DIR/evidence/tc-6402-facts.txt"` prints `1`)  
**And** the runner logged both missed saves (verify: `grep -c 'logged as missed' "$RUN_DIR/evidence/tc-6402-runner.log"` prints `2`)  
**And** each missed-save line names the Epic restart reason (verify: `grep -c 'no final save within 180 s before epic-restart' "$RUN_DIR/evidence/tc-6402-runner.log"` prints `2`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-6402-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-6402-standins.txt")" 2>/dev/null || true
rm -rf /tmp/cfuat-37/scratch-6402
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
