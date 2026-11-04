# TC-4.9-01: A park keeps the worktree, ends the Dev session and spends no Lab loop

Proves Story 4.9 acceptance criterion 1, first half (`epics.md:1412-1413`, `designs/README.md:179`,
AD-1 `:125`): the DM's `building → parked` move writes one `run.state-changed` with `lab_loop`
unchanged, the Story's `worktrees.json` entry reads `parked: true` with the same `branch` and `head`,
and one `session.ended` says `story-end` for `lab-1-dev`.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`, the
sleeping `claude` stand-in of TC-4.3-04, a Story worktree on `story/4-9-park`, and one pane registered
as `lab-1-dev`. The case's own shell is registered as `delivery-manager`. No real GitHub, keychain,
product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.9-01: one `building → parked` record, one park mark, one `story-end`

**Priority**: Critical
**Design Ref**: `designs/README.md:166,179`; AD-1 `:125`; AD-11 (`parked` writer); AD-20 `:519`;
`modules/story/usecases/set_run_state_usecase.py` `_park`;
`modules/delivery/usecases/park_story_usecase.py`; `epics.md` Story 4.9

**Given** a fresh harness home, a Story `4-9` worktree on `story/4-9-park`, a `building` run at
`lab_loop` 0, and a pane registered as `lab-1-dev`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4901-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4901-harness.txt"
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
  - id: 4-9
    unit: epic-4
    title: Park a waiting Story and pull the next
    kind: feature
    depends_on: []
    touches: ["src/park/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-9
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Park a waiting Story\nstatus: in-progress\n---\n' > "$PLAN/spec-4-9-park.md"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-9"
git clone --quiet "$UAT_ORIGIN" "$WORKTREE"
git -C "$WORKTREE" switch --quiet -c story/4-9-park
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
printf -- '---\ntitle: Park a waiting Story\nstatus: in-progress\n---\n\n# Draft\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-9-park.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "claim"
HEAD_SHA=$(git -C "$WORKTREE" rev-parse HEAD)
python3 - "$FACTORY_HOME" "$HEAD_SHA" <<'PY'
import json, pathlib, sys
home, head = pathlib.Path(sys.argv[1]), sys.argv[2]
state = home / "gate/state/.factory/runs/4-9/state.jsonl"
state.parent.mkdir(parents=True, exist_ok=True)
rows = [
    {"id": "0199a6f0-0490-7000-8000-000000000490", "time": "2026-11-04T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-9:claimed:1", "story_id": "4-9", "from": None,
     "to": "claimed", "lab_id": "lab-1", "sha": head, "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0491-7000-8000-000000000491", "time": "2026-11-04T08:05:00.000Z",
     "agent": "lab-1-dev", "kind": "run.state-changed",
     "request_id": "lab-1-dev:run:4-9:building", "story_id": "4-9", "from": "claimed",
     "to": "building", "lab_loop": 0, "review_cycle": 0},
]
state.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
worktrees = home / "gate/state/.factory/worktrees.json"
worktrees.parent.mkdir(parents=True, exist_ok=True)
worktrees.write_text(json.dumps({
    "updated_at": "2026-11-04T08:05:00Z",
    "worktrees": [{
        "path": str(home / "work/lab-1/story-4-9"), "kind": "story", "owner": "lab-1-dev",
        "lab_id": "lab-1", "story_id": "4-9", "branch": "story/4-9-park",
        "head": head, "dirty": False,
    }],
}), encoding="utf-8")
print("head", head)
PY
grep -qx 'runs/4-9/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/4-9/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
grep -qx 'worktrees.json' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'worktrees.json' >> "$FACTORY_HOME/registry/write-journal.txt"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4901)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4901-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Kaveh" 4-9 \
  > "$RUN_DIR/evidence/tc-4901-session.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  >> "$RUN_DIR/evidence/tc-4901-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4901-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4901-harness.txt"` prints `3`)  
**And** the run log ends at `building` with no loop spent (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=rows[-1]; print(r["to"], r["lab_loop"])' "$FACTORY_HOME/gate/state/.factory/runs/4-9/state.jsonl"` prints `building 0`)  
**And** the worktree entry names the branch and head the seed wrote (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); e=d["worktrees"][0]; print(e["branch"], bool(e["head"]), "parked" in e)' "$FACTORY_HOME/gate/state/.factory/worktrees.json"` prints `story/4-9-park True False`)  

**When** the DM moves the Story to `parked`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4901-park.json" 2>&1
{"request_id": "delivery-manager:run:4-9:parked:1", "story_id": "4-9", "to": "parked", "reason": "Escalation 12 waits for the User"}
JSON
echo "park_exit=$?" > "$RUN_DIR/evidence/tc-4901-park.exit"
cat "$RUN_DIR/evidence/tc-4901-park.exit" "$RUN_DIR/evidence/tc-4901-park.json"
cp "$FACTORY_HOME/gate/state/.factory/runs/4-9/state.jsonl" "$RUN_DIR/evidence/tc-4901-state.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/worktrees.json" "$RUN_DIR/evidence/tc-4901-worktrees.json"
SESSIONS="$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl"
for _ in $(seq 1 48); do
  grep -q '"end_reason":"story-end"' "$SESSIONS" 2>/dev/null && break
  sleep 5
done
cp "$SESSIONS" "$RUN_DIR/evidence/tc-4901-session-records.jsonl"
```
**Then** the move answered `ok` (verify: `cat "$RUN_DIR/evidence/tc-4901-park.exit"` prints `park_exit=0`)  
**And** one `building → parked` record was appended with `lab_loop` 0 (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=rows[-1]; print(len(rows), r["from"], r["to"], r["lab_loop"])' "$RUN_DIR/evidence/tc-4901-state.jsonl"` prints `3 building parked 0`)  
**And** the worktree entry reads `parked: true` with the same branch and head (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); e=d["worktrees"][0]; print(e["parked"], e["branch"], bool(e["head"]))' "$RUN_DIR/evidence/tc-4901-worktrees.json"` prints `True story/4-9-park True`)  
**And** one `session.ended` says `story-end` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(len([x for x in rows if x["kind"]=="session.ended" and x["end_reason"]=="story-end"]))' "$RUN_DIR/evidence/tc-4901-session-records.jsonl"` prints `1`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4901 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
