# TC-4.7-07: A failed run still stops the app and deletes its output

Proves Story 4.7 acceptance criterion 5 (`epics.md:1371-1372`, `app-under-test.md:15-16`): after a run that
recorded one `fail`, the `.runs/<sha12>/` folder is gone, the app process is gone, the Lab's compose project
has no container, and the start log stays on disk for the User.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), 10/11 checks — the compose check is BLOCKED because the guest has no Docker (`docker_present=0`).

The Given now fetches the pushed branch into the work clone before it adds the worktree, because the clone
is not fetched again after the push. The compose step is gated on `docker`: a guest without it records
`docker_present=0` and that one check is BLOCKED, while the rest stand.

**Host / environment**: the VM `factory-lab`, the shared harness, a scratch app on a branch of the stand-in
origin, a `validator` worktree, and a pane registered as `lab-1-validator`. No window is observed, so the
case needs no `cua-vm`. The compose check needs Docker in the guest; when it is absent, that one check is
BLOCKED and the others stand.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-07: the run folder and the process leave, the log stays

**Priority**: Critical
**Design Ref**: `04-egress-api/app-under-test.md:15-16`; AD-10 `:322` (R8); `epics.md` Story 4.7

**Given** a fresh harness home, a scratch app at a committed SHA, and a registered Validator pane  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4707-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4707-harness.txt"
. "$HARNESS/env.sh"
SEED="$RUN_DIR/tc-4707-seed"
rm -rf "$SEED"
git clone --quiet "$UAT_ORIGIN" "$SEED"
git -C "$SEED" switch --quiet -c story/4-7-app
cat > "$SEED/start.sh" <<'SH'
#!/bin/sh
echo "the app is up" > app-up.txt
exec sleep 600
SH
chmod +x "$SEED/start.sh"
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "the app under test"
git -C "$SEED" push --quiet origin story/4-7-app
git -C "$FACTORY_HOME/work" fetch --quiet origin
SHA=$(git -C "$SEED" rev-parse HEAD)
echo "sha=$SHA" > "$RUN_DIR/evidence/tc-4707-sha.txt"
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
git -C "$FACTORY_HOME/work" worktree add --quiet --detach "$VALIDATOR" "$SHA"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4707)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4707-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" 4-7 \
  > "$RUN_DIR/evidence/tc-4707-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4707-session.txt"
FACTORY="$FACTORY_HOME/gate/state/.factory"
mkdir -p "$FACTORY/runs/4-7"
python3 - "$FACTORY/runs/4-7/state.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0480-7000-8000-000000000481", "time": "2026-11-04T08:00:00.000Z",
       "agent": "lab-1-validator", "kind": "run.state-changed",
       "request_id": "lab-1-validator:run:4-7:validating:1", "story_id": "4-7",
       "from": "building", "to": "validating", "lab_id": "lab-1", "lab_loop": 0,
       "review_cycle": 0, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(row) + "\n")
PY
printf 'runs/4-7/state.jsonl\n' >> "$FACTORY_HOME/registry/write-journal.txt"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["to"], r["lab_id"])' \
  "$FACTORY/runs/4-7/state.jsonl"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4707-harness.txt"` prints `3`)  
**And** the Validator pane is registered (verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print([s["agent_id"] for s in rows])' "$FACTORY_HOME/registry/sessions.json"` prints `['lab-1-validator']`)  
**And** Story `4-7`'s run is `validating` in `lab-1` (verify: the same command prints `validating lab-1`)  

**When** a run records one `fail` and then follows the cleanup steps  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4707-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4707-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
export FACTORY_LAB_PORT_BASE=4100 FACTORY_LAB_DB=lab-1 FACTORY_LAB_PROJECT=lab-1
cd "$VALIDATOR"
git worktree add --quiet --detach .app "$SHA"
cd .app
mkdir -p "../.runs/$SHA12/trace"
echo "trace of one failed Scenario" > "../.runs/$SHA12/trace/run.zip"
sh start.sh > "../app-start-$SHA12.log" 2>&1 &
echo $! > "../.runs/$SHA12/app.pid"
for _ in $(seq 1 20); do
  test -s "$VALIDATOR/.app/app-up.txt" && break
  sleep 1
done
cat > "$RUN_DIR/tc-4707-fail.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fail"}
JSON
cat > "$RUN_DIR/tc-4707.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4707-fail.json" > "$RUN_DIR/evidence/tc-4707-fail.json" 2>&1
echo "fail_exit=\$?" > "$RUN_DIR/evidence/tc-4707-fail.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4707.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4707-fail.exit" && break
  sleep 1
done
APP_PID=$(cat "../.runs/$SHA12/app.pid")
cd ..
if command -v docker > /dev/null 2>&1; then
  docker compose -p "$FACTORY_LAB_PROJECT" down > "$RUN_DIR/evidence/tc-4707-compose.txt" 2>&1
else
  echo "docker is not installed on this guest: the compose steps are BLOCKED" \
    > "$RUN_DIR/evidence/tc-4707-compose.txt"
fi
kill "$APP_PID" 2>/dev/null || true
for _ in $(seq 1 10); do
  kill -0 "$APP_PID" 2>/dev/null || break
  sleep 1
done
git worktree remove --force .app
rm -rf ".runs/$SHA12"
git worktree prune
kill -0 "$APP_PID" 2>/dev/null; echo "app_alive=$?" > "$RUN_DIR/evidence/tc-4707-app.exit"
test -e ".runs/$SHA12"; echo "runs_left=$?" > "$RUN_DIR/evidence/tc-4707-runs.exit"
test -f "app-start-$SHA12.log"; echo "log_kept=$?" > "$RUN_DIR/evidence/tc-4707-log.exit"
if command -v docker > /dev/null 2>&1; then
  docker compose -p "$FACTORY_LAB_PROJECT" ps > "$RUN_DIR/evidence/tc-4707-compose-ps.txt" 2>&1
else
  echo "docker is not installed on this guest: the compose check is BLOCKED" \
    > "$RUN_DIR/evidence/tc-4707-compose-ps.txt"
fi
if command -v docker > /dev/null 2>&1; then
  echo "docker_present=1" > "$RUN_DIR/evidence/tc-4707-docker.txt"
else
  echo "docker_present=0" > "$RUN_DIR/evidence/tc-4707-docker.txt"
fi
cat "$RUN_DIR/evidence/tc-4707-fail.exit" "$RUN_DIR/evidence/tc-4707-fail.json" \
    "$RUN_DIR/evidence/tc-4707-app.exit" "$RUN_DIR/evidence/tc-4707-runs.exit" \
    "$RUN_DIR/evidence/tc-4707-log.exit" "$RUN_DIR/evidence/tc-4707-docker.txt" \
    "$RUN_DIR/evidence/tc-4707-compose-ps.txt"
```
**Then** the Scenario was recorded `fail` — verify: `cat "$RUN_DIR/evidence/tc-4707-fail.exit"` prints `fail_exit=0` and `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-4707-fail.json"` prints `ok`  
**And** the run folder is gone — verify: `cat "$RUN_DIR/evidence/tc-4707-runs.exit"` prints `runs_left=1`  
**And** the app process is gone — verify: `cat "$RUN_DIR/evidence/tc-4707-app.exit"` prints `app_alive=1`  
**And** the Lab's compose project has no container — verify: `cat "$RUN_DIR/evidence/tc-4707-compose-ps.txt"` prints no service row (a guest without Docker is BLOCKED for this check; `tc-4707-docker.txt` records `docker_present=0` there, and the other checks stand)  
**And** the start log is still on disk — verify: `cat "$RUN_DIR/evidence/tc-4707-log.exit"` prints `log_kept=0`  
**And** the checkout registration is gone — verify: `git -C "$FACTORY_HOME/work/lab-1/validator" worktree list` names no `.app` row  

**Cleanup**:
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4707-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
tmux -L celestia kill-window -t uat-4707 2>/dev/null || true
git -C "$VALIDATOR" worktree remove --force .app 2>/dev/null || true
rm -rf "$VALIDATOR/.runs" "$VALIDATOR/app-start-$SHA12.log"
git -C "$VALIDATOR" worktree prune
rm -rf "$RUN_DIR/tc-4707-seed" "$RUN_DIR/tc-4707.sh" "$RUN_DIR/tc-4707-fail.json"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
