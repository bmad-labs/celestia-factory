# TC-4.8-01: A `blocked` result ends the Dev session, and the DM's re-dispatch starts a fresh one

Proves Story 4.8 acceptance criterion 1 (`epics.md:1388-1390`, AD-1 `:125`): a `blocked` build result ends
the Dev Agent session with one `session.ended` `story-end`, the Delivery Manager's `building → claimed`
claim records `lab_loop` 1, and a new `lab-1-dev` session starts in the same worktree.

The `story-end` end is what makes the re-dispatch possible: `DispatchStoryUseCase` answers `CF602` while a
live Dev Agent holds the Story. The claim is written first, so a dispatch refused during the shutdown
window is retried by `ReconcileRunsUseCase` and no Lab loop is lost (spec D5).

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-09/`), 10/10 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`, the
sleeping `claude` stand-in of TC-4.3-04, a Story worktree on `story/4-8-lab-loops`, and one pane
registered as `lab-1-dev`. The case's own shell is registered as `delivery-manager`, so `celestia run set`
binds the DM caller. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.8-01: one `story-end`, one `lab_loop`, one new session

**Priority**: Critical
**Design Ref**: `designs/README.md:167`; AD-1 `:125`; AD-11 (`claimed` and `building` writers);
`modules/delivery/usecases/read_build_result_usecase.py` `execute`;
`modules/delivery/usecases/dispatch_story_usecase.py` `_refuse_while_live`; `epics.md` Story 4.8

**Given** a fresh harness home, a Story `4-8` worktree on `story/4-8-lab-loops` whose committed spec stayed
`in-progress`, a `building` run, and a pane registered as `lab-1-dev`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4801-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4801-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
  agents) exec python3 "{harness}/claude-stand-in.py" "$@" ;;
esac
exec sleep 3600
''')
path.chmod(0o755)
PY
. "$HARNESS/env.sh"
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$PLAN"
cat > "$PLAN/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The Lab, the Validator and the app under test share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-8
    unit: epic-4
    title: Lab loops, replan and rescue
    kind: feature
    depends_on: []
    touches: ["src/loop/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-8
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Lab loops, replan and rescue\nstatus: in-progress\n---\n' > "$PLAN/spec-4-8-lab-loops.md"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-8"
git clone --quiet "$UAT_ORIGIN" "$WORKTREE"
git -C "$WORKTREE" switch --quiet -c story/4-8-lab-loops
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
printf -- '---\ntitle: Lab loops, replan and rescue\nstatus: in-progress\n---\n\n# Draft\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-8-lab-loops.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "claim"
BASE=$(git -C "$WORKTREE" rev-parse HEAD)
printf -- '---\ntitle: Lab loops, replan and rescue\nstatus: in-progress\n---\n\n# Built\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-8-lab-loops.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -am "build"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-8/state.jsonl"
mkdir -p "$(dirname "$STATE")"
python3 - "$STATE" "$BASE" <<'PY'
import json, sys
path, base = sys.argv[1], sys.argv[2]
rows = [
    {"id": "0199a6f0-0480-7000-8000-000000000480", "time": "2026-11-04T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-8:claimed:1", "story_id": "4-8", "from": None,
     "to": "claimed", "lab_id": "lab-1", "sha": base, "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0481-7000-8000-000000000481", "time": "2026-11-04T08:05:00.000Z",
     "agent": "lab-1-dev", "kind": "run.state-changed",
     "request_id": "lab-1-dev:run:4-8:building", "story_id": "4-8", "from": "claimed",
     "to": "building", "lab_loop": 0, "review_cycle": 0},
]
open(path, "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
print("baseline", base)
PY
grep -qx 'runs/4-8/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/4-8/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4801)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4801-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 4-8 \
  > "$RUN_DIR/evidence/tc-4801-session.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  >> "$RUN_DIR/evidence/tc-4801-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4801-session.txt"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["session_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4801-first-session-id.txt"
cat "$RUN_DIR/evidence/tc-4801-first-session-id.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4801-harness.txt"` prints `3`)  
**And** the run log ends at `building` with no loop spent (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=rows[-1]; print(r["to"], r["lab_loop"])' "$STATE"` prints `building 0`)  
**And** the registry binds `lab-1-dev` to the pane's pid (verify: `grep -cE '^[0-9a-f-]{36}$' "$RUN_DIR/evidence/tc-4801-first-session-id.txt"` prints `1`)  

**When** the pane runs the real `Stop` hook, the runner ends the Dev session, and the DM claims the Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-8/state.jsonl"
SESSIONS="$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl"
HOOK="$FACTORY_HOME/bin/celestia-hook"
if [ ! -x "$HOOK" ]; then
  printf '#!/bin/sh\nexec uv run --no-project "%s/runtime/celestia/apps/hook_app.py" "$@"\n' \
    "$(dirname "$FACTORY_HOME")" > "$HOOK"
  chmod +x "$HOOK"
fi
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4801-pane.txt")
SID=$(cat "$RUN_DIR/evidence/tc-4801-first-session-id.txt")
python3 -c 'import json,sys; json.dump({"session_id": sys.argv[1], "hook_event_name": "Stop"}, open(sys.argv[2], "w"))' \
  "$SID" "$RUN_DIR/evidence/tc-4801-stop-input.json"
cat > "$RUN_DIR/tc-4801.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$HOOK" stop < "$RUN_DIR/evidence/tc-4801-stop-input.json" > "$RUN_DIR/evidence/tc-4801-stop.json" 2> "$RUN_DIR/evidence/tc-4801-stop.err"
echo "stop_exit=\$?" > "$RUN_DIR/evidence/tc-4801-stop.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4801.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4801-stop.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4801-stop.exit" "$RUN_DIR/evidence/tc-4801-stop.err"
# The stop waits out the 180 s final-save window, then ends the session.
for _ in $(seq 1 48); do
  grep -q '"end_reason":"story-end"' "$SESSIONS" 2>/dev/null && break
  sleep 5
done
cp "$SESSIONS" "$RUN_DIR/evidence/tc-4801-session-records.jsonl"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4801-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-8:reclaim:1", "story_id": "4-8", "to": "claimed", "lab_id": "lab-1"}
JSON
echo "claim_exit=$?" > "$RUN_DIR/evidence/tc-4801-claim.exit"
cat "$RUN_DIR/evidence/tc-4801-claim.exit" "$RUN_DIR/evidence/tc-4801-claim.json"
cp "$STATE" "$RUN_DIR/evidence/tc-4801-state.jsonl"
# The dispatch launches the new session; give the runner and tmux a moment.
for _ in $(seq 1 20); do
  NOW=$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); s=[x for x in d["sessions"] if x["agent_id"]=="lab-1-dev"]; print(s[0]["session_id"] if s else "none")' \
    "$FACTORY_HOME/registry/sessions.json")
  test "$NOW" != "$(cat "$RUN_DIR/evidence/tc-4801-first-session-id.txt")" && break
  sleep 3
done
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); s=[x for x in d["sessions"] if x["agent_id"]=="lab-1-dev"]; print(s[0]["session_id"] if s else "none")' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4801-second-session-id.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4801-second-session-id.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4801-windows.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4801-windows.txt"
```
**Then** the hook exits 0 (verify: `cat "$RUN_DIR/evidence/tc-4801-stop.exit"` prints `stop_exit=0`)  
**And** one `run.build-result` names `blocked` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=[x for x in rows if x["kind"]=="run.build-result"]; print(len(r), r[-1]["status"])' "$STATE"` prints `1 blocked`)  
**And** the Dev session ended once with `story-end` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(len([x for x in rows if x["kind"]=="session.ended" and x["end_reason"]=="story-end"]))' "$RUN_DIR/evidence/tc-4801-session-records.jsonl"` prints `1`)  
**And** the DM's claim answered `ok` (verify: `cat "$RUN_DIR/evidence/tc-4801-claim.exit"` prints `claim_exit=0`)  
**And** it wrote one `building → claimed` record with `lab_loop: 1` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=rows[-1]; print(r["agent"], r["from"], r["to"], r["lab_loop"])' "$RUN_DIR/evidence/tc-4801-state.jsonl"` prints `delivery-manager building claimed 1`)  
**And** a new `lab-1-dev` session id differs from the ended one (verify: `test "$(cat "$RUN_DIR/evidence/tc-4801-first-session-id.txt")" != "$(cat "$RUN_DIR/evidence/tc-4801-second-session-id.txt")"; echo $?` prints `0`)  
**And** a window runs in the same worktree (verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-8$' "$RUN_DIR/evidence/tc-4801-windows.txt"` prints `1`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4801 2>/dev/null || true
rm -f "$RUN_DIR/tc-4801.sh" "$RUN_DIR"/evidence/tc-4801-*.json
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
