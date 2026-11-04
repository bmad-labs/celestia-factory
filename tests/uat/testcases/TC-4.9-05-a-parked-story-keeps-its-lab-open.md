# TC-4.9-05: A Lab holding a parked Story is refused `CF405` and stays open

Proves Story 4.9 acceptance criterion 4 (`epics.md:1421-1422`, AD-16 `:447`, `lab_slot.py:70-89`):
the DM's `lab-destroy` for a Lab whose work unit is finished but which holds a parked Story is refused
`CF405`, no `lab.destroyed` line is written, and the Lab folder stays.

**Status**: PASS — case precondition corrected after run 2026-11-04-11; product checks passed there

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`. Lab 1
comes from a seeded `lab.created` line, and Story `4-9` comes from a seeded `run.state-changed` line
that moves it to `parked` in Lab 1. No real GitHub, keychain, product repo or User tmux server is
touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.9-05: a parked Story keeps its Lab open

**Priority**: Critical
**Design Ref**: `shared/domain/rules/lab_slot.py` `lab_story_held`; `shared/domain/enums/run_state.py:17`;
`01-project-structure/error-codes.md` `CF405`; `designs/README.md` D24; AD-16 `:447`;
`epics.md` Story 4.9

**Given** a fresh harness home whose runner answers, Lab 1 open, and Story `4-9` parked in Lab 1  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4905-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4905-harness.txt"
. "$HARNESS/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory" <<'PY'
import json, sys, uuid
from pathlib import Path
factory = Path(sys.argv[1])
(factory / "runs/4-9").mkdir(parents=True, exist_ok=True)
(factory / "labs.jsonl").write_text(json.dumps({
    "id": str(uuid.uuid4()),
    "time": "2026-11-04T08:00:00.000Z",
    "agent": "runner",
    "kind": "lab.created",
    "request_id": "runner:lab-create:lab-1",
    "lab_id": "lab-1",
    "work_unit": "epic-4",
    "term_set": "teyvat",
    "lab_name": "Liyue",
    "dev_name": "Keqing",
    "validator_name": "Ganyu",
    "port_base": 4100,
}) + "\n", encoding="utf-8")
rows = [
    {"id": str(uuid.uuid4()), "time": "2026-11-04T08:00:00.000Z", "agent": "delivery-manager",
     "kind": "run.state-changed", "request_id": "delivery-manager:run:4-9:claimed:1",
     "story_id": "4-9", "from": None, "to": "claimed", "lab_id": "lab-1",
     "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f90a1b2c", "lab_loop": 0, "review_cycle": 0},
    {"id": str(uuid.uuid4()), "time": "2026-11-04T08:05:00.000Z", "agent": "delivery-manager",
     "kind": "run.state-changed", "request_id": "delivery-manager:run:4-9:parked:1",
     "story_id": "4-9", "from": "building", "to": "parked", "lab_loop": 0, "review_cycle": 0},
]
(factory / "runs/4-9/state.jsonl").write_text(
    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
)
print("seeded Lab 1 and Story 4-9 parked in it")
PY
cp "$FACTORY_HOME/gate/state/.factory/runs/4-9/state.jsonl" "$RUN_DIR/evidence/tc-4905-run-state.jsonl"
mkdir -p "$FACTORY_HOME/labs/lab-1/wiki"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4905-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4905-session.txt"
```
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4905-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4905-harness.txt"` prints `1`)  
**And** Story `4-9`'s newest state is `parked` in Lab 1 (verify: the `parked` row carries no `lab_id`, so read it from the `claimed` row — `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"], [r["lab_id"] for r in rows if "lab_id" in r][-1])' "$RUN_DIR/evidence/tc-4905-run-state.jsonl"` prints `parked lab-1`)  

**When** the DM sends `lab-destroy` for `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4905-destroy.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4905-destroy.json"
grep -E '"request.submitted"|"request.refused"|"request.done"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4905-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4905-requests.jsonl"
grep -c '"lab.destroyed"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4905-destroyed-lines.txt"
test -d "$FACTORY_HOME/labs/lab-1/wiki"
echo "lab-folder-exit=$?" > "$RUN_DIR/evidence/tc-4905-lab-folder.txt"
cat "$RUN_DIR/evidence/tc-4905-destroyed-lines.txt" "$RUN_DIR/evidence/tc-4905-lab-folder.txt"
```
**Then** the answer is `ok` and its data carries `state: accepted` with `code: CF405` (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4905-destroy.json"` prints `accepted CF405`)  
**And** `requests.jsonl` holds one `request.refused` with `code: CF405` and no `request.done` (verify: `python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("code") for r in rs if r["kind"]=="request.refused"])' "$RUN_DIR/evidence/tc-4905-requests.jsonl"` prints `['request.submitted', 'request.refused'] ['CF405']`)  
**And** no `lab.destroyed` line was written (verify: `cat "$RUN_DIR/evidence/tc-4905-destroyed-lines.txt"` prints `0`)  
**And** the Lab folder still exists (verify: `cat "$RUN_DIR/evidence/tc-4905-lab-folder.txt"` prints `lab-folder-exit=0`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
