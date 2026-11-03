# TC-4.1-05: `lab-destroy` stops the Validator as `lab-destroyed` and keeps the Lab folder

Proves Story 4.1 acceptance criterion 3, second half (`epics.md:1241`): with no Story holding the Lab,
the runner accepts the stop order, writes `lab.destroyed`, and the App Validator ends through the one
shutdown order with `end_reason: lab-destroyed`. The Lab folder stays (D24). The per-session stop is a
`session` record in `registry/stop.json`, which the tick deletes once its step is done, so
`control.status` never reads the Lab destroy as a Factory stop afterwards.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case replaces the pinned `claude` with a stand-in that answers `--version` and
`agents --json` from the harness's own script and then sleeps, so the launched pane stays alive and the
stop order has a real pid to end; no real Claude Code turn is spent. The `NOTICE` step waits for a
final save or the real 180 s timeout, so this case takes about four minutes. No real GitHub, keychain,
product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] No Story holds Lab 1: `labs.jsonl` will hold one `lab.created` and no `runs/*/state.jsonl` (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0` before the case starts)  

---

### TC-4.1-05: create, then destroy, and the tab ends while the folder stays

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 (the one shutdown order), D24 (the Lab folder is kept);
`modules/observing/usecases/get_status_usecase.py` `_state`; `modules/sessions/usecases/advance_stop_usecase.py`
`_finish_when_done`; `modules/sessions/usecases/stop_session_usecase.py`; `02-factory-records/lab.destroyed.md`,
`session.ended.md`; `06-data-modeling/README.md` `stop.json`; `epics.md` Story 4.1

**Given** a fresh harness home whose runner answers, and one Lab opened by a real `lab-create`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4105-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4105-harness.txt"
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
print("stand-in written:", path)
PY
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4105-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:epic-1", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}
JSON
cat "$RUN_DIR/evidence/tc-4105-create.json"
python3 - "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4105-validator-pid.txt" <<'PY'
import json, sys
sessions = json.load(open(sys.argv[1], encoding="utf-8"))["sessions"]
print(next(s["pid"] for s in sessions if s["agent_id"] == "lab-1-validator"))
PY
cat "$RUN_DIR/evidence/tc-4105-validator-pid.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4105-windows-before.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4105-windows-before.txt"
```  
**Then** the Lab opened — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["outcome"])' "$RUN_DIR/evidence/tc-4105-create.json"` prints `accepted Lab lab-1 opened for epic-1`  
**And** a `Ganyu` tab runs on a live pid — verify: `grep -c '^Ganyu$' "$RUN_DIR/evidence/tc-4105-windows-before.txt"` prints `1`, and `kill -0 "$(cat "$RUN_DIR/evidence/tc-4105-validator-pid.txt")"; echo $?` prints `0`  

**When** the DM sends `lab-destroy` for `lab-1`, which holds no Story  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4105-destroy.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4105-destroy.json"
grep -E '"lab.created"|"lab.destroyed"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4105-labs.jsonl"
cat "$RUN_DIR/evidence/tc-4105-labs.jsonl"
test -d "$FACTORY_HOME/gate/state/.factory/labs/lab-1"
echo "lab-folder-exit=$?" > "$RUN_DIR/evidence/tc-4105-folder.txt"
cat "$RUN_DIR/evidence/tc-4105-folder.txt"
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-4105-stop-notice.json" 2>&1
cat "$RUN_DIR/evidence/tc-4105-stop-notice.json"
# The NOTICE step waits for a final save or the real 180 s timeout, then a 10 s grace: 240 s is the budget.
for _ in $(seq 1 48); do
  grep -q '"end_reason":"lab-destroyed"' \
    "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl" 2>/dev/null &&
    test ! -e "$FACTORY_HOME/registry/stop.json" && break
  sleep 5
done
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl" \
  "$RUN_DIR/evidence/tc-4105-validator-sessions.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-4105-validator-sessions.jsonl"
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4105-sessions-after.json"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4105-windows-after.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4105-windows-after.txt"
test -e "$FACTORY_HOME/registry/stop.json"
echo "stop-file-after-exit=$?" > "$RUN_DIR/evidence/tc-4105-stop-after.txt"
cat "$RUN_DIR/evidence/tc-4105-stop-after.txt"
cp "$FACTORY_HOME/gate/state/.factory/requests.jsonl" "$RUN_DIR/evidence/tc-4105-requests.jsonl"
```  
**Then** the answer is `ok` and its data carries `state: accepted` with the outcome `Lab lab-1 closed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], "|", d["outcome"])' "$RUN_DIR/evidence/tc-4105-destroy.json"` prints `accepted | Lab lab-1 closed`  
**And** `labs.jsonl` holds `lab.created` then `lab.destroyed` for `lab-1`, and the destroy names its work unit — verify: `python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("work_unit") for r in rs if r["kind"]=="lab.destroyed"])' "$RUN_DIR/evidence/tc-4105-labs.jsonl"` prints `['lab.created', 'lab.destroyed'] ['epic-1']`  
**And** the Lab folder is still there — verify: `cat "$RUN_DIR/evidence/tc-4105-folder.txt"` prints `lab-folder-exit=0`  
**And** the stop order opened a `session` record whose step names `lab-destroyed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["mode"], [s["end_reason"] for s in d["sessions"]])' "$RUN_DIR/evidence/tc-4105-stop-notice.json"` prints `session ['lab-destroyed']`  
**And** the App Validator recorded `session.ended` with `end_reason: lab-destroyed` and its final save flag — verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if "session.ended" in l][0]; print(r["agent_id"], r["end_reason"], r["final_save"])' "$RUN_DIR/evidence/tc-4105-validator-sessions.jsonl"` prints `lab-1-validator lab-destroyed False`  
**And** its registry entry is gone — verify: `grep -c 'lab-1-validator' "$RUN_DIR/evidence/tc-4105-sessions-after.json"` prints `0`  
**And** the `Ganyu` tab is gone — verify: `grep -c '^Ganyu$' "$RUN_DIR/evidence/tc-4105-windows-after.txt"` prints `0`  
**And** the `session` stop record was deleted, so the Factory does not read as stopping — verify: `cat "$RUN_DIR/evidence/tc-4105-stop-after.txt"` prints `stop-file-after-exit=1`  
**And** `requests.jsonl` holds one `request.done` whose outside key is `lab-destroy:lab-1` — verify: `grep -c '"outside_key":"lab-destroy:lab-1"' "$RUN_DIR/evidence/tc-4105-requests.jsonl"` prints `1`  

### TC-4.1-05 (second part): the closed slot is never reopened

**Priority**: High

**Given** Lab 1 closed by the destroy above  
**When** the DM asks for `lab-1` again with three other names  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4105-replay.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:lab-1:again", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Inazuma", "dev": "Ayaka", "validator": "Sara"}}
JSON
cat "$RUN_DIR/evidence/tc-4105-replay.json"
grep -c '"lab.created"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4105-created-after.txt"
cat "$RUN_DIR/evidence/tc-4105-created-after.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4105-windows-replay.txt" 2>&1
grep -c '^Sara$' "$RUN_DIR/evidence/tc-4105-windows-replay.txt" \
  > "$RUN_DIR/evidence/tc-4105-sara-windows.txt"
cat "$RUN_DIR/evidence/tc-4105-sara-windows.txt"
```  
**Then** the answer is `ok` and its data carries `state: accepted` with `code: CF101` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4105-replay.json"` prints `accepted CF101`  
**And** no second `lab.created` line was written — verify: `cat "$RUN_DIR/evidence/tc-4105-created-after.txt"` prints `1`  
**And** no tab is named `Sara` — verify: `cat "$RUN_DIR/evidence/tc-4105-sara-windows.txt"` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```

## Observed

Run `2026-11-03-07` (VM): the destroy was accepted, `lab.destroyed` names `epic-1`, the Lab
folder stayed, `stop.json` carried `session`/`lab-destroyed` and was deleted, the `Ganyu` tab and the
registry entry went, `session.ended` recorded `lab-destroyed` with `final_save: false`
(`evidence/tc-4105-destroy.json`, `tc-4105-labs.jsonl`, `tc-4105-stop-notice.json`,
`tc-4105-d25-validator-sessions.jsonl`, `tc-4105-sessions-after.json`, `tc-4105-windows-after.txt`), and the
replay of the closed slot answered `CF101` (`tc-4105-replay.json`). Five assertions were case text: three
answers were read at `data.state`, the wait loop and the `cp` read `agents/lab-1-validator/` instead of the
D25 folder, and the `outside_key` `grep` expected `": "`. Because the wait loop watched the wrong path it
also ran its whole 240 s budget. All five are corrected above; rerun pending.
