# TC-4.5-07: Run evidence leaves the worktree for `runs/4-5/` and never enters the PR

Proves Story 4.5 acceptance criterion 5 (`epics.md:1320`): the runner moves the run's own result file and the
saved `intent gap` patch out of the Story worktree into `.factory/runs/<story-id>/`, the record's `evidence`
names them, and `git status` no longer shows them (AD-6 `:237`).

**Status**: PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`), 9/9 checks. Both files leave the
worktree for `runs/4-5/`, `git status` reads clean, the record's `evidence` names both, and `dirty` is
`false`.

**Host / environment**: as TC-4.5-01: the VM `factory-lab`, the shared harness, a scratch home served by the
real `runner_app.py`, and a pane registered as `lab-1-dev`. No real GitHub, keychain or User tmux server is
touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.5-07: two evidence files move, and the worktree reads clean

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 `:237`; `02-factory-records/run.build-result.md`
`evidence`; `modules/delivery/usecases/read_build_result_usecase.py` `_keep_evidence`, `EVIDENCE`;
`epics.md` Story 4.5

**Given** a fresh harness home, a Story `4-5` worktree on `story/4-5-build` whose spec flipped to  
`in-review`, with an untracked `bmad-build-auto-result-1.md` and `intent-gap.patch`, and a pane registered as
`lab-1-dev`
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4507-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4507-harness.txt"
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
ARTIFACTS="$WORKTREE/.ai-aftifacts/implementation-artifacts"
mkdir -p "$ARTIFACTS"
printf -- '---\ntitle: Read the build result\nstatus: in-progress\n---\n\n# Draft\n' > "$ARTIFACTS/spec-4-5-build.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "claim"
BASE=$(git -C "$WORKTREE" rev-parse HEAD)
printf -- '---\ntitle: Read the build result\nstatus: in-review\n---\n\n# Built\n' > "$ARTIFACTS/spec-4-5-build.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -am "build"
printf '# Build result 1\n' > "$ARTIFACTS/bmad-build-auto-result-1.md"
printf 'diff --git a/x b/x\n' > "$ARTIFACTS/intent-gap.patch"
git -C "$WORKTREE" status --porcelain > "$RUN_DIR/evidence/tc-4507-status-before.txt"
mkdir -p "$FACTORY_HOME/gate/state/.factory/runs/4-5"
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" "$BASE" <<'PY'
import json, sys
path, base = sys.argv[1], sys.argv[2]
rows = [
    {"id": "0199a6f0-0470-7000-8000-000000000470", "time": "2026-11-03T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-5:claimed:1", "story_id": "4-5", "from": None,
     "to": "claimed", "lab_id": "lab-1", "sha": base},
    {"id": "0199a6f0-0471-7000-8000-000000000471", "time": "2026-11-03T08:05:00.000Z",
     "agent": "lab-1-dev", "kind": "run.state-changed",
     "request_id": "lab-1-dev:run:4-5:building", "story_id": "4-5", "from": "claimed",
     "to": "building", "lab_id": "lab-1"},
]
open(path, "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
print("baseline", base)
PY
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4507)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4507-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 4-5 \
  > "$RUN_DIR/evidence/tc-4507-session.txt" 2>&1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["session_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4507-session-id.txt"
cat "$RUN_DIR/evidence/tc-4507-status-before.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4507-harness.txt"` prints `3`)  
**And** the hook shim runs, with the scratch runtime behind it (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"; echo $?` prints `0`)  
**And** `git status` shows both evidence files before the read (verify: `grep -c 'bmad-build-auto-result-1.md\|intent-gap.patch' "$RUN_DIR/evidence/tc-4507-status-before.txt"` prints `2`)  

**When** the pane runs the real `Stop` hook  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4507-pane.txt")
SID=$(cat "$RUN_DIR/evidence/tc-4507-session-id.txt")
python3 -c 'import json,sys; json.dump({"session_id": sys.argv[1], "hook_event_name": "Stop"}, open(sys.argv[2], "w"))' \
  "$SID" "$RUN_DIR/evidence/tc-4507-stop-input.json"
cat > "$RUN_DIR/tc-4507.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$HOOK" stop < "$RUN_DIR/evidence/tc-4507-stop-input.json" > "$RUN_DIR/evidence/tc-4507-stop.json" 2> "$RUN_DIR/evidence/tc-4507-stop.err"
echo "stop_exit=\$?" > "$RUN_DIR/evidence/tc-4507-stop.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4507.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4507-stop.exit" && break
  sleep 1
done
for _ in $(seq 1 10); do
  grep -q '"kind":"run.build-result"' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" 2>/dev/null && break
  sleep 1
done
git -C "$FACTORY_HOME/work/lab-1/story-4-5" status --porcelain \
  > "$RUN_DIR/evidence/tc-4507-status-after.txt"
ls -1 "$FACTORY_HOME/gate/state/.factory/runs/4-5/" > "$RUN_DIR/evidence/tc-4507-runs-folder.txt"
cat "$RUN_DIR/evidence/tc-4507-status-after.txt" "$RUN_DIR/evidence/tc-4507-runs-folder.txt"
```
**Then** the hook exits 0 and answers nothing (verify: `cat "$RUN_DIR/evidence/tc-4507-stop.exit"` prints `stop_exit=0` and `test -s "$RUN_DIR/evidence/tc-4507-stop.json"; echo $?` prints `1`)  
**And** both files left the worktree (verify: `grep -c 'bmad-build-auto-result-1.md\|intent-gap.patch' "$RUN_DIR/evidence/tc-4507-status-after.txt"; echo $?` prints `1`)  
**And** both files sit in `runs/4-5/` (verify: `grep -c 'bmad-build-auto-result-1.md\|intent-gap.patch' "$RUN_DIR/evidence/tc-4507-runs-folder.txt"` prints `2`)  
**And** the record's `evidence` names both under `runs/4-5/` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=[x for x in rows if x["kind"]=="run.build-result"][-1]; print(r["evidence"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `['runs/4-5/bmad-build-auto-result-1.md', 'runs/4-5/intent-gap.patch']`)  
**And** the record reads `dirty: false`, because the tree holds no work the PR would miss (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print([x for x in rows if x["kind"]=="run.build-result"][-1]["dirty"])' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `False`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4507 2>/dev/null || true
rm -f "$RUN_DIR/tc-4507.sh"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
