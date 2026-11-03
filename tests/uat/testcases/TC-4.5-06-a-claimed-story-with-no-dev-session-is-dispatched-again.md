# TC-4.5-06: A `claimed` Story with no result and no Dev Agent session is dispatched again

Proves the loop order Story 4.5's read entry needs, with the re-dispatch criterion `epics.md:1285-1286`
states: on one pass the build-result entry leaves a `claimed` run alone, because it answers only a
`building` run, and the reconcile entry that follows dispatches the Story again.

`ReadBuildResultUseCase` writes a `blocked` record for any `building` run it can read, and a result stops
the reconcile from dispatching that run again: a lost `building` run is the Delivery Manager's send-back
(Story 4.8), never a second dispatch. So the only run a pass re-dispatches is one still at `claimed`, which
is also the run the read entry must not answer for.

**Status**: PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`), 9/9 checks. The claimed Story is
dispatched again into `work/lab-1/story-4-5`, the read entry writes nothing, and the run stays `claimed`.

**Host / environment**: the VM `factory-lab`, the shared harness with its own `claude` stand-in (it sleeps,
so the re-dispatched pane stays alive and no Claude Code turn is spent), and a scratch home served by the
real `runner_app.py`. The loop runs every 60 s. No real GitHub, keychain or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.5-06: the reconcile recovers a claim the `Stop` hook never saw

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md:154-155`; `shared/domain/rules/build_result.py`
`has_result`; `shared/domain/rules/live_session.py` `live_dev_session`; `epics.md` Story 4.3 `:1285-1286`

**Given** a fresh harness home with the plan of TC-4.3-01, a `claimed` Story `4-5` whose log holds  
no `run.build-result`, and no Dev Agent session
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4506-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4506-harness.txt"
. "$HARNESS/env.sh"
SCRATCH=/tmp/cfuat-37/scratch-4506
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 4 context\n' > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "context"
git -C "$SCRATCH" push --quiet origin HEAD:staging
git -C "$FACTORY_HOME/gate" fetch --quiet origin
git -C "$FACTORY_HOME/gate/merge" reset --quiet --hard origin/staging
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
cat > "$PLAN/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-5
    unit: epic-4
    title: Read the build result
    kind: feature
    depends_on: []
    touches: ["src/delivery/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-5
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Read the build result\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-5-build.md"
# The claim is seeded, not made: a claim dispatches at once, and this case tests the loop.
BASE=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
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
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" "$BASE" <<'PY'
import json, sys
path, base = sys.argv[1], sys.argv[2]
rows = [
    {"id": "0199a6f0-0460-7000-8000-000000000460", "time": "2026-11-03T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed",
     "request_id": "delivery-manager:run:4-5:claimed:1", "story_id": "4-5", "from": None,
     "to": "claimed", "lab_id": "lab-1", "sha": base},
]
open(path, "w", encoding="utf-8").write("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
print("baseline", base)
PY
printf 'runs/4-5/state.jsonl\n' >> "$FACTORY_HOME/registry/write-journal.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-4506-pass-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4506-pass-harness.txt"
test ! -e "$FACTORY_HOME/work/lab-1/story-4-5"
echo "no-worktree-exit=$?" > "$RUN_DIR/evidence/tc-4506-no-worktree.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4506-windows-before.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4506-windows-before.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4506-harness.txt"` prints `3`)  
**And** the runner started over the seeded home (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4506-pass-harness.txt"` prints `3`)  
**And** the run log ends at `claimed` and holds no result (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; s=[x for x in rows if x["kind"]=="run.state-changed"]; print(s[-1]["to"], len([x for x in rows if x["kind"]=="run.build-result"]))' "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl"` prints `claimed 0`)  
**And** no Dev Agent session is registered (verify: `python3 -c 'import json,sys,pathlib; p=pathlib.Path(sys.argv[1]); print(len([s for s in (json.loads(p.read_text())["sessions"] if p.exists() else []) if s["agent_id"]=="lab-1-dev"]))' "$FACTORY_HOME/registry/sessions.json"` prints `0`)  
**And** the Story has no worktree yet (verify: `cat "$RUN_DIR/evidence/tc-4506-no-worktree.txt"` prints `no-worktree-exit=0`)  

**When** the loop runs once  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
for _ in $(seq 1 40); do
  python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(any(s["agent_id"]=="lab-1-dev" for s in (json.loads(p.read_text())["sessions"] if p.exists() else [])))' \
    "$FACTORY_HOME/registry/sessions.json" | grep -q True && break
  sleep 5
done
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4506-windows-after.txt" 2>&1
cat "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" > "$RUN_DIR/evidence/tc-4506-run.jsonl"
cat "$RUN_DIR/evidence/tc-4506-windows-after.txt"
```
**Then** a Dev Agent session runs again in the Story's worktree (verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-5$' "$RUN_DIR/evidence/tc-4506-windows-after.txt"` prints `1`)  
**And** the runner registered the session as `lab-1-dev` (verify: `python3 -c 'import json,sys,pathlib; p=pathlib.Path(sys.argv[1]); print(len([s for s in (json.loads(p.read_text())["sessions"] if p.exists() else []) if s["agent_id"]=="lab-1-dev"]))' "$FACTORY_HOME/registry/sessions.json"` prints `1`)  
**And** the result read wrote nothing, because the read entry answers only a `building` run (verify: `grep -c '"kind":"run.build-result"' "$RUN_DIR/evidence/tc-4506-run.jsonl"` prints `0`)  
**And** the run is still `claimed`, so the dispatch moved no state (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; s=[x for x in rows if x["kind"]=="run.state-changed"]; print(s[-1]["to"], len(s))' "$RUN_DIR/evidence/tc-4506-run.jsonl"` prints `claimed 1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4506
```
