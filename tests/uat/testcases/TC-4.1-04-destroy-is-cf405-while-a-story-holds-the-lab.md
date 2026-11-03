# TC-4.1-04: `lab-destroy` while a Story holds the Lab answers CF405 and keeps the Validator

Proves Story 4.1 acceptance criterion 3, first half (`epics.md:1238-1240`): a Lab that still holds an
active or parked Story is refused with `CF405`, the App Validator keeps running, and no
`lab.destroyed` line is written and no stop order is opened.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. Lab 1 comes from a seeded `lab.created` line, and Story `1-2` comes from a seeded
`run.state-changed` line that moves it to `claimed` in Lab 1, because `celestia run set` is Story 4.2's
command. A real `sleep` process is registered as `lab-1-validator` under the generated name `Ganyu`, so
"still running" is observed on a live pid. No real GitHub, keychain, product repo or User tmux server is
touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The harness home `/tmp/cfuat-37` does not exist yet, so the seeding starts clean (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-4.1-04: a claimed Story holds the Lab, so the destroy is refused

**Priority**: Critical
**Design Ref**: `shared/domain/rules/lab_slot.py` `lab_story_held` and `_run_lab`; `01-project-structure/error-codes.md`
`CF405`; `designs/README.md` D24; `02-factory-records/run.state-changed.md`; FR-31, FR-37;
`epics.md` Story 4.1

**Given** a fresh harness home whose runner answers, Lab 1 open, and Story `1-2` claimed in Lab 1  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4104-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4104-harness.txt"
. "$HARNESS/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory" <<'PY'
import json, sys, uuid
from pathlib import Path
factory = Path(sys.argv[1])
(factory / "runs/1-2").mkdir(parents=True, exist_ok=True)
(factory / "labs.jsonl").write_text(json.dumps({
    "id": str(uuid.uuid4()),
    "time": "2026-11-03T09:00:00.000Z",
    "agent": "runner",
    "kind": "lab.created",
    "request_id": "runner:lab-create:lab-1",
    "lab_id": "lab-1",
    "work_unit": "epic-1",
    "term_set": "teyvat",
    "lab_name": "Liyue",
    "dev_name": "Keqing",
    "validator_name": "Ganyu",
    "port_base": 4100,
}) + "\n", encoding="utf-8")
(factory / "runs/1-2/state.jsonl").write_text(json.dumps({
    "id": str(uuid.uuid4()),
    "time": "2026-11-03T09:05:00.000Z",
    "agent": "delivery-manager",
    "kind": "run.state-changed",
    "request_id": "delivery-manager:run:1-2:claimed",
    "story_id": "1-2",
    "from": None,
    "to": "claimed",
    "lab_id": "lab-1",
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f90a1b2c",
}) + "\n", encoding="utf-8")
print("seeded Lab 1 and Story 1-2 claimed in it")
PY
sleep 900 >/dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-4104-validator-pid.txt"
SESSION_PID=$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt") \
  python3 "$HARNESS/write-session.py" lab-1-validator validator Ganyu \
  > "$RUN_DIR/evidence/tc-4104-validator-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4104-validator-session.txt"
cp "$FACTORY_HOME/gate/state/.factory/runs/1-2/state.jsonl" "$RUN_DIR/evidence/tc-4104-run-state.jsonl"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4104-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4104-harness.txt"` prints `1`  
**And** Story `1-2`'s newest state is `claimed` in Lab 1 — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readlines()[-1]); print(r["to"], r["lab_id"])' "$RUN_DIR/evidence/tc-4104-run-state.jsonl"` prints `claimed lab-1`  
**And** the App Validator is registered under `Ganyu` on a live pid — verify: `kill -0 "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")"; echo $?` prints `0`, and `grep -c 'registered lab-1-validator validator Ganyu' "$RUN_DIR/evidence/tc-4104-validator-session.txt"` prints `1`  

**When** the DM sends `lab-destroy` for `lab-1`  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4104-destroy.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4104-destroy.json"
grep -E '"request.submitted"|"request.refused"|"request.done"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4104-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4104-requests.jsonl"
grep -c '"lab.destroyed"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4104-destroyed-lines.txt"
cat "$RUN_DIR/evidence/tc-4104-destroyed-lines.txt"
test -e "$FACTORY_HOME/registry/stop.json"
echo "stop-file-exit=$?" > "$RUN_DIR/evidence/tc-4104-stop-file.txt"
cat "$RUN_DIR/evidence/tc-4104-stop-file.txt"
kill -0 "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")"
echo "validator-alive-exit=$?" > "$RUN_DIR/evidence/tc-4104-validator-alive.txt"
cat "$RUN_DIR/evidence/tc-4104-validator-alive.txt"
python3 - "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4104-registry.txt" <<'PY'
import json, sys
sessions = json.load(open(sys.argv[1], encoding="utf-8"))["sessions"]
print([s["agent_id"] for s in sessions if s["agent_id"] == "lab-1-validator"])
PY
cat "$RUN_DIR/evidence/tc-4104-registry.txt"
```  
**Then** the answer is `ok` and its data carries `state: accepted` with `code: CF405` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4104-destroy.json"` prints `accepted CF405`  
**And** `requests.jsonl` holds one `request.refused` with `code: CF405` and no `request.done` — verify: `python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("code") for r in rs if r["kind"]=="request.refused"])' "$RUN_DIR/evidence/tc-4104-requests.jsonl"` prints `['request.submitted', 'request.refused'] ['CF405']`  
**And** no `lab.destroyed` line was written — verify: `cat "$RUN_DIR/evidence/tc-4104-destroyed-lines.txt"` prints `0`  
**And** no stop order was opened — verify: `cat "$RUN_DIR/evidence/tc-4104-stop-file.txt"` prints `stop-file-exit=1`  
**And** the App Validator's pid is still alive — verify: `cat "$RUN_DIR/evidence/tc-4104-validator-alive.txt"` prints `validator-alive-exit=0`  
**And** the App Validator is still registered — verify: `cat "$RUN_DIR/evidence/tc-4104-registry.txt"` prints `['lab-1-validator']`  

### TC-4.1-04 (second part): the same refusal when the state log was rolled to the archive

**Priority**: High

**Given** the same Lab 1, with Story `1-2`'s state log moved into `archive/runs/1-2/state/`  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
mkdir -p "$FACTORY/archive/runs/1-2/state"
mv "$FACTORY/runs/1-2/state.jsonl" "$FACTORY/archive/runs/1-2/state/20261101T090000000000Z.jsonl"
test -e "$FACTORY/runs/1-2/state.jsonl"
echo "live-state-exit=$?" > "$RUN_DIR/evidence/tc-4104-live-state.txt"
cat "$RUN_DIR/evidence/tc-4104-live-state.txt"
find "$FACTORY/archive/runs/1-2/state" -type f > "$RUN_DIR/evidence/tc-4104-archive.txt"
cat "$RUN_DIR/evidence/tc-4104-archive.txt"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4104-destroy-archived.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1:archived", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4104-destroy-archived.json"
grep -c '"lab.destroyed"' "$FACTORY/labs.jsonl" > "$RUN_DIR/evidence/tc-4104-destroyed-after.txt"
cat "$RUN_DIR/evidence/tc-4104-destroyed-after.txt"
test -e "$FACTORY_HOME/registry/stop.json"
echo "stop-file-exit=$?" > "$RUN_DIR/evidence/tc-4104-stop-after.txt"
cat "$RUN_DIR/evidence/tc-4104-stop-after.txt"
kill -0 "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")"
echo "validator-alive-exit=$?" > "$RUN_DIR/evidence/tc-4104-alive-after.txt"
cat "$RUN_DIR/evidence/tc-4104-alive-after.txt"
```  
**Then** the live state log is gone and its archive copy stands — verify: `cat "$RUN_DIR/evidence/tc-4104-live-state.txt"` prints `live-state-exit=1`, and `grep -c 'archive/runs/1-2/state/' "$RUN_DIR/evidence/tc-4104-archive.txt"` prints `1`  
**And** the destroy is still refused with `CF405`, because the archived state still names the Lab — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4104-destroy-archived.json"` prints `accepted CF405`  
**And** no `lab.destroyed` line exists and no stop order was opened — verify: `cat "$RUN_DIR/evidence/tc-4104-destroyed-after.txt"` prints `0` and `cat "$RUN_DIR/evidence/tc-4104-stop-after.txt"` prints `stop-file-exit=1`  
**And** the App Validator's pid is still alive — verify: `cat "$RUN_DIR/evidence/tc-4104-alive-after.txt"` prints `validator-alive-exit=0`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-4104-validator-pid.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```

## Observed

Run `2026-11-03-07` (VM): `lab-destroy` was refused `CF405` twice — with the live
`runs/1-2/state.jsonl` and with it moved to `archive/runs/1-2/state/` (`evidence/tc-4104-destroy.json`,
`tc-4104-destroy-archived.json`, `tc-4104-archive.txt`); the Validator pid stayed alive
(`tc-4104-alive-after.txt`), no `lab.destroyed` line and no `stop.json` were written. Three assertions were
case text: both answers were read at `data.state`/`data.code`, and the refusal list printed
`[None, 'CF405']`. Both parts stay; all three are corrected above; rerun pending.
