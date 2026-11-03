# TC-4.5-05: A result already read leaves the run to the Delivery Manager

Proves Story 4.5 acceptance criterion 2 (`epics.md:1294`, `designs/README.md:165-167`): `ReconcileRunsUseCase`
skips a `building` Story whose log holds a `run.build-result`, because every move after a result is the
Delivery Manager's. TC-4.5-06 proves the other half on a `claimed` Story, which the same pass re-dispatches.

**Status**: PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`), 9/9 checks. The journaled seed
survives `commit_state`, one pass commits it, and the pass writes no second result, moves no state, opens no
window and starts no session. The window diff is degenerate while no tmux server runs, so the session count
carries that check.

**Host / environment**: the VM `factory-lab`, the shared harness, and a scratch home `/tmp/cfuat-37/home`
served by the real `runner_app.py`. The loop runs every 60 s. No real GitHub, keychain, product repo, tmux
pane or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.5-05: one loop pass dispatches nothing for a Story that has a result

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md:154-155`; `shared/domain/rules/build_result.py`
`has_result`; `designs/README.md:165-167` (the moves after a result); `epics.md` Story 4.5

**Given** a fresh harness home, a `building` Story `4-5` whose log holds one `run.build-result`  
`in-review`, and no Dev Agent session for it
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4505-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4505-harness.txt"
. "$HARNESS/env.sh"
# `publishing.loop` runs `commit_state` before `delivery` on every tick, and it moves aside every
# `.factory/` path the runner's write journal does not name. The journal is read once per runner
# process, so the seed lands between two lifetimes: stop the runner, seed, name the path, start it.
pgrep -f "runner_app.py --home /tmp/cfuat-37" | xargs kill 2>/dev/null || true
for _ in $(seq 1 30); do
  pgrep -f "runner_app.py --home /tmp/cfuat-37" > /dev/null || break
  sleep 1
done
pgrep -f "runner_app.py --home /tmp/cfuat-37" | xargs kill -9 2>/dev/null || true
mkdir -p "$FACTORY_HOME/gate/state/.factory/runs/4-5"
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" <<'PY'
import json, sys
path = sys.argv[1]
base = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"
head = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
rows = [
    {"id": "0199a6f0-0450-7000-8000-000000000450", "time": "2026-11-03T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-5:claimed:1", "story_id": "4-5", "from": None,
     "to": "claimed", "lab_id": "lab-1", "sha": base},
    {"id": "0199a6f0-0451-7000-8000-000000000451", "time": "2026-11-03T08:05:00.000Z",
     "agent": "lab-1-dev", "kind": "run.state-changed",
     "request_id": "lab-1-dev:run:4-5:building", "story_id": "4-5", "from": "claimed",
     "to": "building", "lab_id": "lab-1"},
    {"id": "0199a6f0-0452-7000-8000-000000000452", "time": "2026-11-03T08:40:00.000Z",
     "agent": "runner", "kind": "run.build-result", "request_id": "runner:build:4-5:3f9a1c2b7d4e",
     "story_id": "4-5", "status": "in-review",
     "spec_path": ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md",
     "head": head, "baseline_revision": base, "dirty": False},
]
open(path, "w", encoding="utf-8").write("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
print("seeded")
PY
printf 'runs/4-5/state.jsonl\n' >> "$FACTORY_HOME/registry/write-journal.txt"
git -C "$FACTORY_HOME/gate/state" rev-parse HEAD > "$RUN_DIR/evidence/tc-4505-state-head-before.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-4505-pass-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4505-pass-harness.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4505-windows-before.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4505-windows-before.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4505-harness.txt"` prints `3`)  
**And** the runner started over the seeded home (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4505-pass-harness.txt"` prints `3`)  
**And** no Dev Agent session is registered (verify: `python3 -c 'import json,sys,pathlib; p=pathlib.Path(sys.argv[1]); print(len([s for s in (json.loads(p.read_text())["sessions"] if p.exists() else []) if s["agent_id"]=="lab-1-dev"]))' "$FACTORY_HOME/registry/sessions.json"` prints `0`)  

**When** one loop pass runs  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
BEFORE=$(cat "$RUN_DIR/evidence/tc-4505-state-head-before.txt")
for _ in $(seq 1 40); do
  test "$(git -C "$FACTORY_HOME/gate/state" rev-parse HEAD)" != "$BEFORE" && break
  sleep 5
done
# The tick committed the seed and then ran `delivery`; its two entries are git reads, so a short wait
# leaves the pass finished before the log is copied.
sleep 10
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4505-windows-after.txt" 2>&1
cp "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" "$RUN_DIR/evidence/tc-4505-run.jsonl"
git -C "$FACTORY_HOME/gate/state" rev-parse HEAD > "$RUN_DIR/evidence/tc-4505-state-head-after.txt"
git -C "$FACTORY_HOME/gate/state" log -1 --oneline > "$RUN_DIR/evidence/tc-4505-state-commit.txt"
cat "$RUN_DIR/evidence/tc-4505-windows-after.txt" "$RUN_DIR/evidence/tc-4505-state-commit.txt"
```
**Then** one loop pass ran and committed the seeded log (verify: `test "$(cat "$RUN_DIR/evidence/tc-4505-state-head-before.txt")" != "$(cat "$RUN_DIR/evidence/tc-4505-state-head-after.txt")"; echo $?` prints `0` and `grep -c ' state: ' "$RUN_DIR/evidence/tc-4505-state-commit.txt"` prints `1`)  
**And** the pass dispatched nothing: no new window and no Dev Agent session (verify: `diff "$RUN_DIR/evidence/tc-4505-windows-before.txt" "$RUN_DIR/evidence/tc-4505-windows-after.txt" > /dev/null; echo $?` prints `0` and `python3 -c 'import json,sys,pathlib; p=pathlib.Path(sys.argv[1]); print(len([s for s in (json.loads(p.read_text())["sessions"] if p.exists() else []) if s["agent_id"]=="lab-1-dev"]))' "$FACTORY_HOME/registry/sessions.json"` prints `0`)  
**And** the result read wrote no second record (verify: `grep -c '"kind":"run.build-result"' "$RUN_DIR/evidence/tc-4505-run.jsonl"` prints `1`)  
**And** the Story keeps its `building` state, so the Delivery Manager still holds its next move (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["kind"], len([x for x in rows if x["kind"]=="run.state-changed"]))' "$RUN_DIR/evidence/tc-4505-run.jsonl"` prints `run.build-result 2`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
