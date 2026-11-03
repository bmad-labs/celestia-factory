# TC-4.5-03: A branch that changes `sprint-status.yaml` is `blocked`, and the reason names the path

Proves Story 4.5 acceptance criterion 4 (`epics.md:1325-1326`): a Story PR never touches
`sprint-status.yaml`, `epics.md`, epic context or `factory-plan.yaml`, so a build that commits one is
`blocked` with a reason naming that path, and the Delivery Manager's re-dispatch is the send-back (AD-6
`:228`).

**Status**: NOT RUN — written by Story 4.5's build; the verifier runs it on the VM.

**Host / environment**: as TC-4.5-01. No real GitHub, keychain or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.5-03: a Ticket Tree file in the branch blocks the build

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 `:228`; `shared/domain/rules/build_result.py`
`TICKET_TREE`, `_ticket_tree`; `epics.md` Story 4.5

**Given** a fresh harness home, a Story `4-5` worktree at `work/lab-1/story-4-5` on `story/4-5-build`,  
its spec at `in-review`, and a pane registered as `lab-1-dev`
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4503-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4503-harness.txt"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-5"
git clone --quiet "$UAT_ORIGIN" "$WORKTREE"
git -C "$WORKTREE" switch --quiet -c story/4-5-build
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
printf -- '---\ntitle: Read the build result\nstatus: in-progress\n---\n\n# Draft\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-5-build.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "claim"
BASE=$(git -C "$WORKTREE" rev-parse HEAD)
printf -- '---\ntitle: Read the build result\nstatus: in-review\n---\n\n# Built\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-5-build.md"
printf -- '---\ntitle: Read the build result\nstatus: plan\n---\n\n# Built\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -am "build"
mkdir -p "$FACTORY_HOME/gate/state/.factory/runs/4-5"
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" "$BASE" <<'PY'
import json, sys
path, base = sys.argv[1], sys.argv[2]
rows = [
    {"id": "0199a6f0-0450-7000-8000-000000000450", "time": "2026-11-03T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-5:claimed:1", "story_id": "4-5", "from": None,
     "to": "claimed", "lab_id": "lab-1", "sha": base},
    {"id": "0199a6f0-0451-7000-8000-000000000451", "time": "2026-11-03T08:05:00.000Z",
     "agent": "lab-1-dev", "kind": "run.state-changed",
     "request_id": "lab-1-dev:run:4-5:building", "story_id": "4-5", "from": "claimed",
     "to": "building", "lab_id": "lab-1"},
]
open(path, "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
print("baseline", base)
PY
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4503)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4503-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" \
  > "$RUN_DIR/evidence/tc-4503-session.txt" 2>&1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["session_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4503-session-id.txt"
cat "$RUN_DIR/evidence/tc-4503-session-id.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4503-harness.txt"` prints `3`)  
**And** the registry binds `lab-1-dev` to the pane's pid (verify: `grep -cE '^[0-9a-f-]{36}$' "$RUN_DIR/evidence/tc-4503-session-id.txt"` prints `1`)  
**And** the run log ends at `building` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `building`)  

**When** the pane runs the real `Stop` hook for its session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4503-pane.txt")
SID=$(cat "$RUN_DIR/evidence/tc-4503-session-id.txt")
python3 -c 'import json,sys; json.dump({"session_id": sys.argv[1], "hook_event_name": "Stop"}, open(sys.argv[2], "w"))' \
  "$SID" "$RUN_DIR/evidence/tc-4503-stop-input.json"
cat > "$RUN_DIR/tc-4503.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$FACTORY_HOME/bin/celestia-hook" stop < "$RUN_DIR/evidence/tc-4503-stop-input.json" > "$RUN_DIR/evidence/tc-4503-stop.json" 2> "$RUN_DIR/evidence/tc-4503-stop.err"
echo "stop_exit=\$?" > "$RUN_DIR/evidence/tc-4503-stop.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4503.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4503-stop.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4503-stop.exit" "$RUN_DIR/evidence/tc-4503-stop.json" "$RUN_DIR/evidence/tc-4503-stop.err"
```
**Then** the hook exits 0 and answers nothing (verify: `cat "$RUN_DIR/evidence/tc-4503-stop.exit"` prints `stop_exit=0` and `test -s "$RUN_DIR/evidence/tc-4503-stop.json"; echo $?` prints `1`)  
**And** one `run.build-result` names `blocked` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=[x for x in rows if x["kind"]=="run.build-result"]; print(len(r), r[-1]["status"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `1 blocked`)  
**And** the record names the spec, the HEAD and the claim's `sha` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=[x for x in rows if x["kind"]=="run.build-result"][-1]; print(r["spec_path"], len(r["head"]), r["baseline_revision"] == sys.argv[2])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" "$(git -C "$FACTORY_HOME/work/lab-1/story-4-5" rev-parse HEAD)"` prints `.ai-aftifacts/implementation-artifacts/spec-4-5-build.md 40 True`)  
**And** the reason names the fact (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=[x for x in rows if x["kind"]=="run.build-result"][-1]; print(r["reason"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `the branch changes the Ticket Tree file .ai-aftifacts/implementation-artifacts/sprint-status.yaml; a Story PR carries only its own spec`)  
**And** the runner wrote one `build-result` item to the Delivery Manager (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; i=[x for x in rows if x["kind"]=="inbox.item"]; print(len(i), i[-1]["to"], i[-1]["item"])' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl"` prints `1 delivery-manager build-result`)  
**And** the run stays where it was, so no `done` and no state move happened (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"], len([x for x in rows if x["kind"]=="run.state-changed"]))' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `building 2`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4503 2>/dev/null || true
rm -f "$RUN_DIR/tc-4503.sh"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
