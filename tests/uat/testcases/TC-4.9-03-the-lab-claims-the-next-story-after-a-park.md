# TC-4.9-03: The Lab claims the next Story after a park, and the parked worktree stays

Proves Story 4.9 acceptance criterion 1, last clause (`epics.md:1413`, AD-20 `:519`): after the park
ends the Dev Agent session, the DM's claim of the next ready Story starts a `lab-1-dev` session in
that Story's own worktree, and the parked Story's worktree stays on disk with its branch.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`, the
sleeping `claude` stand-in of TC-4.3-04, the stand-in origin, and the case's own shell registered as
`delivery-manager`. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.9-03: a parked worktree survives the next claim

**Priority**: Critical
**Design Ref**: `designs/README.md:179`; AD-20 `:519`; AD-8 (worktree stays); AD-1 `:125`;
`modules/delivery/usecases/dispatch_story_usecase.py`; `epics.md` Story 4.9

**Given** a fresh harness home, Story `4-9` parked in `lab-1` with its worktree on `story/4-9-park`,
and Story `4-10` ready in the plan  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4903-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4903-harness.txt"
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
  - id: 4-10
    unit: epic-4
    title: Shared Agents see Lab work
    kind: feature
    depends_on: []
    touches: ["src/see/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-10
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Park a waiting Story\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-9-park.md"
printf -- '---\ntitle: Shared Agents see Lab work\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-10-see.md"
PARKED="$FACTORY_HOME/work/lab-1/story-4-9"
git clone --quiet "$UAT_ORIGIN" "$PARKED"
git -C "$PARKED" switch --quiet -c story/4-9-park
python3 - "$FACTORY_HOME" <<'PY'
import json, pathlib, sys
home = pathlib.Path(sys.argv[1])
state = home / "gate/state/.factory/runs/4-9/state.jsonl"
state.parent.mkdir(parents=True, exist_ok=True)
rows = [
    {"id": "0199a6f0-0490-7000-8000-000000000490", "time": "2026-11-04T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-9:claimed:1", "story_id": "4-9", "from": None,
     "to": "claimed", "lab_id": "lab-1", "sha": "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b",
     "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0491-7000-8000-000000000491", "time": "2026-11-04T08:05:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-9:parked:1", "story_id": "4-9", "from": "building",
     "to": "parked", "lab_loop": 0, "review_cycle": 0},
]
state.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
worktrees = home / "gate/state/.factory/worktrees.json"
worktrees.parent.mkdir(parents=True, exist_ok=True)
worktrees.write_text(json.dumps({
    "updated_at": "2026-11-04T08:05:00Z",
    "worktrees": [{
        "path": str(home / "work/lab-1/story-4-9"), "kind": "story", "owner": "lab-1-dev",
        "lab_id": "lab-1", "story_id": "4-9", "branch": "story/4-9-park",
        "head": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "dirty": False, "parked": True,
    }],
}), encoding="utf-8")
PY
for path in runs/4-9/state.jsonl runs/4-10/state.jsonl worktrees.json; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4903-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4903-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4903-harness.txt"` prints `3`)  
**And** the parked worktree is on disk on its branch (verify: `git -C "$FACTORY_HOME/work/lab-1/story-4-9" branch --show-current` prints `story/4-9-park`)  
**And** no Dev Agent session is registered (verify: `python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(len([s for s in (json.loads(p.read_text())["sessions"] if p.exists() else []) if s["agent_id"]=="lab-1-dev"]))' "$FACTORY_HOME/registry/sessions.json"` prints `0`)  

**When** the DM claims Story `4-10`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4903-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-10:claimed:1", "story_id": "4-10", "to": "claimed", "lab_id": "lab-1"}
JSON
echo "claim_exit=$?" > "$RUN_DIR/evidence/tc-4903-claim.exit"
cat "$RUN_DIR/evidence/tc-4903-claim.exit" "$RUN_DIR/evidence/tc-4903-claim.json"
for _ in $(seq 1 20); do
  python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(any(s["agent_id"]=="lab-1-dev" for s in (json.loads(p.read_text())["sessions"] if p.exists() else [])))' \
    "$FACTORY_HOME/registry/sessions.json" | grep -q True && break
  sleep 3
done
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4903-windows.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4903-windows.txt"
python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); d=json.loads(p.read_text()) if p.exists() else {"sessions": []}; print([s["story_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4903-dev-story.txt"
cat "$RUN_DIR/evidence/tc-4903-dev-story.txt"
git -C "$FACTORY_HOME/work/lab-1/story-4-9" branch --show-current \
  > "$RUN_DIR/evidence/tc-4903-parked-branch.txt"
cat "$RUN_DIR/evidence/tc-4903-parked-branch.txt"
```
**Then** the claim answered `ok` (verify: `cat "$RUN_DIR/evidence/tc-4903-claim.exit"` prints `claim_exit=0`)  
**And** a `lab-1-dev` session names Story `4-10` (verify: `grep -c "\['4-10'\]" "$RUN_DIR/evidence/tc-4903-dev-story.txt"` prints `1`)  
**And** a window runs in `work/lab-1/story-4-10` (verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-10$' "$RUN_DIR/evidence/tc-4903-windows.txt"` prints `1`)  
**And** the parked worktree still sits on `story/4-9-park` (verify: `cat "$RUN_DIR/evidence/tc-4903-parked-branch.txt"` prints `story/4-9-park`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t lab-1-dev 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
