# TC-4.7-02: A staging result goes to the grades file, and the contract refuses the other shapes

Proves Story 4.7 acceptance criterion 3 (`epics.md:1365-1366`, AD-10) and the contract's refusals: a
`staging` result writes `grades/staging-holdouts.jsonl` with no `story_id`; `target: story` without a
`story_id` is `CF101`; a `scenario_id` that is not `[A-Za-z0-9][A-Za-z0-9._-]*` is `CF101` naming the
field; a Dev Agent's call is `CF201`. `agent.holdout.result` declares no `CF103`, so the holdout-path
refusal is proved on a `celestia` command by TC-2.1-03 instead.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), 9/9 checks.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home served by the real `runner_app.py`, one pane registered as `lab-1-validator` and one as
`lab-1-dev`. No window is observed, so the case needs no `cua-vm` (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-02: the staging file, and three refused shapes

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.holdout.result.md`; `02-factory-records/holdout.result.md`;
`shared/domain/rules/holdout_path.py`; `shared/transports/rpc/rpc_server.py` `_refusal`;
`shared/domain/rules/agent_command_catalog.py`; `epics.md` Story 4.7

**Given** a fresh harness home and two panes, one registered as `lab-1-validator` and one as `lab-1-dev`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4702-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4702-harness.txt"
. "$HARNESS/env.sh"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4702)
DEV_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4702-dev)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
DEV_PANE_PID=$(tmux -L celestia list-panes -t "$DEV_PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID dev_pane=$DEV_PANE_ID dev_pid=$DEV_PANE_PID" \
  > "$RUN_DIR/evidence/tc-4702-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" \
  > "$RUN_DIR/evidence/tc-4702-session.txt" 2>&1
SESSION_PID="$DEV_PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Keqing" \
  >> "$RUN_DIR/evidence/tc-4702-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4702-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4702-harness.txt"` prints `3`)  
**And** both Agents are bound to a live pane pid (verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print(sorted(s["agent_id"] for s in rows))' "$FACTORY_HOME/registry/sessions.json"` prints `['lab-1-dev', 'lab-1-validator']`)  

**When** the Validator pane records a `staging` result, and then three calls the contract must refuse  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4702-pane.txt")
DEV_PANE_ID=$(sed -n 's/^dev_pane=\([^ ]*\) dev_pid=.*/\1/p' "$RUN_DIR/evidence/tc-4702-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
cat > "$RUN_DIR/tc-4702-staging.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:staging:HS-07:3f9a1c2b7d4e", "target": "staging",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fail"}
JSON
cat > "$RUN_DIR/tc-4702-no-story.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-08:3f9a1c2b7d4e", "target": "story",
 "scenario_id": "HS-08", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4702-bad-scenario.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-09:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "holdouts/HS-09.md", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4702-dev.json" <<'JSON'
{"request_id": "lab-1-dev:holdout:4-7:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4702.sh" <<SH
CLI="$CLI"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4702-staging.json" > "$RUN_DIR/evidence/tc-4702-staging.json" 2>&1
echo "staging_exit=\$?" > "$RUN_DIR/evidence/tc-4702-staging.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4702-no-story.json" > "$RUN_DIR/evidence/tc-4702-no-story.json" 2>&1
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4702-bad-scenario.json" > "$RUN_DIR/evidence/tc-4702-bad-scenario.json" 2>&1
echo "done" > "$RUN_DIR/evidence/tc-4702-validator.done"
SH
cat > "$RUN_DIR/tc-4702-dev.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" holdout result < "$RUN_DIR/tc-4702-dev.json" > "$RUN_DIR/evidence/tc-4702-dev.json" 2>&1
echo "dev_exit=\$?" > "$RUN_DIR/evidence/tc-4702-dev.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4702.sh" Enter
tmux -L celestia send-keys -t "$DEV_PANE_ID" "sh $RUN_DIR/tc-4702-dev.sh" Enter
for _ in $(seq 1 40); do
  test -f "$RUN_DIR/evidence/tc-4702-validator.done" && test -f "$RUN_DIR/evidence/tc-4702-dev.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4702-staging.exit" "$RUN_DIR/evidence/tc-4702-staging.json" \
    "$RUN_DIR/evidence/tc-4702-no-story.json" "$RUN_DIR/evidence/tc-4702-bad-scenario.json" \
    "$RUN_DIR/evidence/tc-4702-dev.exit" "$RUN_DIR/evidence/tc-4702-dev.json"
cp "$FACTORY_HOME/gate/state/.factory/grades/staging-holdouts.jsonl" "$RUN_DIR/evidence/tc-4702-grades.jsonl"
```
**Then** the staging call answered `ok` — verify: `cat "$RUN_DIR/evidence/tc-4702-staging.exit"` prints `staging_exit=0`  
**And** its record holds no `story_id` — verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if l.strip()][0]; print(r["target"], "story_id" in r, r["result"])' "$RUN_DIR/evidence/tc-4702-grades.jsonl"` prints `staging False fail`  
**And** `target: story` with no `story_id` is `CF101` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"])' "$RUN_DIR/evidence/tc-4702-no-story.json"` prints `CF101`  
**And** a `scenario_id` outside the schema's pattern is `CF101` naming the field — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"], d["message"].startswith("scenario_id"))' "$RUN_DIR/evidence/tc-4702-bad-scenario.json"` prints `CF101 True`  
**And** the Dev Agent's call is `CF201` and exits `3`, the design's code for `refused` (`error-codes.md:60-64`) — verify: `cat "$RUN_DIR/evidence/tc-4702-dev.exit"` prints `dev_exit=3` and `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"])' "$RUN_DIR/evidence/tc-4702-dev.json"` prints `CF201`  
**And** the refused calls wrote nothing — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows), sorted({r["scenario_id"] for r in rows}))' "$RUN_DIR/evidence/tc-4702-grades.jsonl"` prints `1 ['HS-07']`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4702 2>/dev/null || true
tmux -L celestia kill-window -t uat-4702-dev 2>/dev/null || true
rm -f "$RUN_DIR"/tc-4702*.sh "$RUN_DIR"/tc-4702*.json
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
