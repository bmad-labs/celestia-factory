# TC-4.5-01: A `Stop` writes one `in-review` result, wakes the DM and ends the session

Proves Story 4.5 acceptance criteria 1, 2 and 8 (`epics.md:1316-1320,1328-1329`): the Dev Agent's real
`Stop` hook reads the build from the worktree's files, writes one `run.build-result` `in-review`, puts one
`build-result` item in the Delivery Manager's inbox, and the session ends with `story-end`.

**Status**: PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`), 12/12 checks. One `in-review`
result carrying the claim's `sha` as `baseline_revision`, one `build-result` item for the Delivery Manager,
the run still `building`, and `session.ended story-end` = 1 after the real 180 s final-save window.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, and a tmux pane registered as `lab-1-dev` so the runner binds the hook's caller by process
tree (AD-2). No real GitHub, keychain, product repo or User tmux server is touched. The stop sequence waits
for a final save or the real 180 s timeout, so the last check takes about four minutes.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.5-01: one result, one item, one story-end

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 (the run result, the evidence move), AD-1 (a session
ends when its Story reaches `in-review`); `02-factory-records/run.build-result.md`; `05-claude-code-integration/hooks.md:35`
(the `Stop` event); `epics.md` Story 4.5

**Given** a fresh harness home, a Story `4-5` worktree at `work/lab-1/story-4-5` on `story/4-5-build`,  
its spec at `in-review`, and a pane registered as `lab-1-dev`
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4501-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4501-harness.txt"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
if [ ! -x "$HOOK" ]; then
  printf '#!/bin/sh\nexec uv run --no-project "%s/runtime/celestia/apps/hook_app.py" "$@"\n' \
    "$(dirname "$FACTORY_HOME")" > "$HOOK"
  chmod +x "$HOOK"
fi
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
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4501)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4501-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 4-5 \
  > "$RUN_DIR/evidence/tc-4501-session.txt" 2>&1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["session_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4501-session-id.txt"
cat "$RUN_DIR/evidence/tc-4501-session-id.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4501-harness.txt"` prints `3`)  
**And** the hook shim runs, with the scratch runtime behind it (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"; echo $?` prints `0`)  
**And** the registry binds `lab-1-dev` to the pane's pid (verify: `grep -cE '^[0-9a-f-]{36}$' "$RUN_DIR/evidence/tc-4501-session-id.txt"` prints `1`)  
**And** the run log ends at `building` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; s=[x for x in rows if x["kind"]=="run.state-changed"]; print(s[-1]["to"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `building`)  

**When** the pane runs the real `Stop` hook for its session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4501-pane.txt")
SID=$(cat "$RUN_DIR/evidence/tc-4501-session-id.txt")
python3 -c 'import json,sys; json.dump({"session_id": sys.argv[1], "hook_event_name": "Stop"}, open(sys.argv[2], "w"))' \
  "$SID" "$RUN_DIR/evidence/tc-4501-stop-input.json"
cat > "$RUN_DIR/tc-4501.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$HOOK" stop < "$RUN_DIR/evidence/tc-4501-stop-input.json" > "$RUN_DIR/evidence/tc-4501-stop.json" 2> "$RUN_DIR/evidence/tc-4501-stop.err"
echo "stop_exit=\$?" > "$RUN_DIR/evidence/tc-4501-stop.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4501.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4501-stop.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4501-stop.exit" "$RUN_DIR/evidence/tc-4501-stop.json" "$RUN_DIR/evidence/tc-4501-stop.err"
for _ in $(seq 1 10); do
  grep -q '"kind":"run.build-result"' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" 2>/dev/null && break
  sleep 1
done
```
**Then** the hook exits 0 and answers nothing (verify: `cat "$RUN_DIR/evidence/tc-4501-stop.exit"` prints `stop_exit=0` and `test -s "$RUN_DIR/evidence/tc-4501-stop.json"; echo $?` prints `1`)  
**And** one `run.build-result` names `in-review` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=[x for x in rows if x["kind"]=="run.build-result"]; print(len(r), r[-1]["status"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `1 in-review`)  
**And** the record names the spec, the claim's `sha` as `baseline_revision`, and the built commit as `head`, both 40-hex and different (verify: `python3 -c 'import json,re,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=[x for x in rows if x["kind"]=="run.build-result"][-1]; c=[x for x in rows if x["kind"]=="run.state-changed" and x["to"]=="claimed"][-1]["sha"]; print(r["spec_path"], r["baseline_revision"] == c, bool(re.fullmatch("[0-9a-f]{40}", r["head"]) and re.fullmatch("[0-9a-f]{40}", r["baseline_revision"])), r["head"] != r["baseline_revision"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `.ai-aftifacts/implementation-artifacts/spec-4-5-build.md True True True`)  
**And** the runner wrote one `build-result` item to the Delivery Manager (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; i=[x for x in rows if x["kind"]=="inbox.item"]; print(len(i), i[-1]["to"], i[-1]["item"])' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl"` prints `1 delivery-manager build-result`)  
**And** the run stays where it was, so no `done` and no state move happened (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; s=[x for x in rows if x["kind"]=="run.state-changed"]; print(s[-1]["to"], len(s))' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `building 2`)  
**And** the session ends with `story-end` (verify: `for _ in $(seq 1 48); do grep -q '"end_reason":"story-end"' "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl" 2>/dev/null && break; sleep 5; done; python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(len([x for x in rows if x["kind"]=="session.ended" and x["end_reason"]=="story-end"]))' "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl"` prints `1`)  
**And** the notice the session read carries the design line (verify: `grep -c 'The Story run is ending.' "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/inbox.jsonl"` prints `1`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4501 2>/dev/null || true
rm -f "$RUN_DIR/tc-4501.sh"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
