# TC-4.7-01: A Validator records one Holdout result, and the same request id adds nothing

Proves Story 4.7 acceptance criterion 3 (`epics.md:1365-1366`, AD-10): `celestia holdout result` writes one
`holdout.result` in `runs/<story-id>/holdouts.jsonl` with `{story_id, target, scenario_id, sha, result}`,
answers its `record_id`, and a repeat of the same `request_id` appends nothing.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), 8/8 checks.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home served by the real `runner_app.py`, and a pane registered as `lab-1-validator`. No real
GitHub, keychain, product repo or User tmux server is touched, and no window is observed, so the case needs
no `cua-vm` (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-01: one Story record, one repeat that adds nothing

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.holdout.result.md`; `02-factory-records/holdout.result.md`;
`shared/domain/rules/record_files.py` `record_source`; `modules/story/usecases/record_holdout_result_usecase.py`;
AD-10 `:325`; `epics.md` Story 4.7

**Given** a fresh harness home and a pane registered as `lab-1-validator`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4701-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4701-harness.txt"
. "$HARNESS/env.sh"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4701)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4701-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" \
  > "$RUN_DIR/evidence/tc-4701-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4701-session.txt"
FACTORY="$FACTORY_HOME/gate/state/.factory"
mkdir -p "$FACTORY/runs/4-7"
python3 - "$FACTORY/runs/4-7/state.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0480-7000-8000-000000000480", "time": "2026-11-04T08:00:00.000Z",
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
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4701-harness.txt"` prints `3`)  
**And** the registry binds `lab-1-validator` to a live pane pid (verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print([s["agent_id"] for s in rows])' "$FACTORY_HOME/registry/sessions.json"` prints `['lab-1-validator']`)  
**And** Story `4-7`'s run is `validating` in `lab-1` (verify: the same command prints `validating lab-1`)  
**And** no holdout log exists yet (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/runs/4-7/holdouts.jsonl"; echo $?` prints `0`)  

**When** the Validator pane records one Scenario result twice with the same `request_id`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4701-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
cat > "$RUN_DIR/tc-4701.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "pass"}
JSON
cat > "$RUN_DIR/tc-4701.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4701.json" > "$RUN_DIR/evidence/tc-4701-first.json" 2> "$RUN_DIR/evidence/tc-4701-first.err"
echo "first_exit=\$?" > "$RUN_DIR/evidence/tc-4701-first.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4701.json" > "$RUN_DIR/evidence/tc-4701-again.json" 2> "$RUN_DIR/evidence/tc-4701-again.err"
echo "again_exit=\$?" > "$RUN_DIR/evidence/tc-4701-again.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4701.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4701-again.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4701-first.exit" "$RUN_DIR/evidence/tc-4701-first.json" \
    "$RUN_DIR/evidence/tc-4701-again.exit" "$RUN_DIR/evidence/tc-4701-again.json"
cp "$FACTORY_HOME/gate/state/.factory/runs/4-7/holdouts.jsonl" "$RUN_DIR/evidence/tc-4701-records.jsonl"
```
**Then** both calls answered `ok` with the same `record_id` — verify: `python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); print(a["status"], b["status"], a["data"]["record_id"]==b["data"]["record_id"])' "$RUN_DIR/evidence/tc-4701-first.json" "$RUN_DIR/evidence/tc-4701-again.json"` prints `ok ok True`  
**And** the CLI exited 0 twice — verify: `cat "$RUN_DIR/evidence/tc-4701-first.exit" "$RUN_DIR/evidence/tc-4701-again.exit"` prints `first_exit=0` then `again_exit=0`  
**And** one record exists, with the four ids and the result and nothing else — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=rows[0]; print(len(rows), r["kind"], r["agent"], sorted(k for k in r if k not in ("id","time","agent","kind","request_id")))' "$RUN_DIR/evidence/tc-4701-records.jsonl"` prints `1 holdout.result lab-1-validator ['result', 'scenario_id', 'sha', 'story_id', 'target']`  
**And** the record carries no Scenario text — verify: `grep -c 'the login locks' "$RUN_DIR/evidence/tc-4701-records.jsonl"` prints `0`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4701 2>/dev/null || true
rm -f "$RUN_DIR/tc-4701.sh" "$RUN_DIR/tc-4701.json"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
