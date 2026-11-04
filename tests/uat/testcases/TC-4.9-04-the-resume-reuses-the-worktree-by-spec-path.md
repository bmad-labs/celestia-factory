# TC-4.9-04: A parked Story resumes in a new session on the same worktree, by its spec path

Proves Story 4.9 acceptance criterion 3 (`epics.md:1418-1419`, `designs/README.md:175`, AD-6 `:221`):
the DM's `parked → claimed` move is allowed, spends no Lab loop, a new `lab-1-dev` session starts on
the same worktree, its first prompt names the Story's spec path, and the worktree entry no longer
reads `parked`.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`, the
sleeping `claude` stand-in of TC-4.3-02, which records each launch's argv in
`$FACTORY_HOME/registry/claude-argv.jsonl` before it sleeps, a Story worktree on `story/4-9-park`
holding its spec, and the case's own shell registered as `delivery-manager`. No real GitHub, keychain,
product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.9-04: the resume reuses the worktree and drops the park mark

**Priority**: Critical
**Design Ref**: `designs/README.md:175`; AD-6 `:221`; AD-1 `:125`; `shared/domain/entities/run.py:37,45`;
`modules/delivery/usecases/dispatch_story_usecase.py` `_spec_path`, `_record_worktree`;
`epics.md` Story 4.9

**Given** a fresh harness home, Story `4-9` parked at `lab_loop` 0, its worktree on `story/4-9-park`
holding `spec-4-9-park.md`, and its `worktrees.json` entry marked `parked: true`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4904-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4904-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
esac
exec python3 "{harness}/claude-stand-in.py" "$@"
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
        "head": head, "dirty": False, "parked": True,
    }],
}), encoding="utf-8")
PY
for path in runs/4-9/state.jsonl worktrees.json; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4904-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4904-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4904-harness.txt"` prints `3`)  
**And** the run ends at `parked` with the entry marked (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; e=json.load(open(sys.argv[2]))["worktrees"][0]; print(rows[-1]["to"], e["parked"], rows[-1]["lab_loop"])' "$FACTORY_HOME/gate/state/.factory/runs/4-9/state.jsonl" "$FACTORY_HOME/gate/state/.factory/worktrees.json"` prints `parked True 0`)  

**When** the DM moves the Story back to `claimed` in `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
rm -f "$FACTORY_HOME/registry/claude-argv.jsonl"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4904-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-9:resume:1", "story_id": "4-9", "to": "claimed", "lab_id": "lab-1"}
JSON
echo "claim_exit=$?" > "$RUN_DIR/evidence/tc-4904-claim.exit"
cat "$RUN_DIR/evidence/tc-4904-claim.exit" "$RUN_DIR/evidence/tc-4904-claim.json"
for _ in $(seq 1 20); do
  python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(any(s["agent_id"]=="lab-1-dev" for s in (json.loads(p.read_text())["sessions"] if p.exists() else [])))' \
    "$FACTORY_HOME/registry/sessions.json" | grep -q True && break
  sleep 3
done
for _ in $(seq 1 10); do test -s "$FACTORY_HOME/registry/claude-argv.jsonl" && break; sleep 1; done
sleep 3
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4904-windows.txt" 2>&1
cp "$FACTORY_HOME/registry/claude-argv.jsonl" "$RUN_DIR/evidence/tc-4904-argv.jsonl"
python3 - "$RUN_DIR/evidence/tc-4904-argv.jsonl" \
  > "$RUN_DIR/evidence/tc-4904-prompt.txt" 2>&1 <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
print(rows[-1]["argv"][-1])
PY
cat "$RUN_DIR/evidence/tc-4904-windows.txt" "$RUN_DIR/evidence/tc-4904-prompt.txt"
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=rows[-1]; print(r["from"], r["to"], r["lab_loop"])' \
  "$FACTORY_HOME/gate/state/.factory/runs/4-9/state.jsonl" > "$RUN_DIR/evidence/tc-4904-state.txt"
python3 -c 'import json,sys; e=json.load(open(sys.argv[1]))["worktrees"][0]; print("parked" in e, e["branch"])' \
  "$FACTORY_HOME/gate/state/.factory/worktrees.json" > "$RUN_DIR/evidence/tc-4904-worktree.txt"
cat "$RUN_DIR/evidence/tc-4904-state.txt" "$RUN_DIR/evidence/tc-4904-worktree.txt"
```
**Then** the claim answered `ok` (verify: `cat "$RUN_DIR/evidence/tc-4904-claim.exit"` prints `claim_exit=0`)  
**And** one `parked → claimed` record keeps `lab_loop` 0 (verify: `cat "$RUN_DIR/evidence/tc-4904-state.txt"` prints `parked claimed 0`)  
**And** the worktree entry no longer reads `parked` and keeps its branch (verify: `cat "$RUN_DIR/evidence/tc-4904-worktree.txt"` prints `False story/4-9-park`)  
**And** a window runs in the same worktree (verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-9$' "$RUN_DIR/evidence/tc-4904-windows.txt"` prints `1`)  
**And** the first prompt names the Story's spec path (verify: `grep -c 'spec-4-9-park.md' "$RUN_DIR/evidence/tc-4904-prompt.txt"` prints `1`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t lab-1-dev 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
