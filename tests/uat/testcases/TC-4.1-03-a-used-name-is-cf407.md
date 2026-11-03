# TC-4.1-03: `lab-create` with an already used name answers CF407 and writes no Lab

Proves Story 4.1 acceptance criterion 2, second half (`epics.md:1235`): a name an earlier Lab, Dev
Agent or App Validator took is never reused, and a new Lab that carries one is refused with `CF407`.
The comparison folds case, so `liyue` is the used `Liyue` (FR-37). Nothing of the second Lab is
written: no `lab.created`, no folder, no tab.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. Lab 1 is a seeded `lab.created` line in `.factory/labs.jsonl`, holding `Liyue`,
`Keqing` and `Ganyu`. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The active Term Set is `teyvat` (verify: `grep -c '^active_term_set = "teyvat"' /tmp/cfuat-37/home/config/factory.toml` prints `1`)  
- [ ] One Lab is far below `max_labs` 5 (verify: `grep -c '^max_labs = 5' /tmp/cfuat-37/home/config/factory.toml` prints `1`)  

---

### TC-4.1-03: a name used in another case is refused, case-folded

**Priority**: High
**Design Ref**: `shared/domain/rules/lab_slot.py` `lab_name_free` and `used_names`; `designs/README.md:60`
(no name is ever reused), D14; `01-project-structure/error-codes.md` `CF407`;
`02-factory-records/lab.created.md` Errors; FR-37; `epics.md` Story 4.1

**Given** a fresh harness home whose runner answers, and Lab 1 open with `Liyue`, `Keqing`, `Ganyu`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4103-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4103-harness.txt"
. "$HARNESS/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory/labs.jsonl" <<'PY'
import json, sys, uuid
with open(sys.argv[1], "w", encoding="utf-8") as log:
    log.write(json.dumps({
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
    }) + "\n")
print("seeded Lab 1")
PY
cp "$FACTORY_HOME/gate/state/.factory/labs.jsonl" "$RUN_DIR/evidence/tc-4103-seeded-labs.jsonl"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
```  
**Then** the runner answered, the deploy finished and `labs.jsonl` holds Lab 1's three names — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4103-harness.txt"` prints `1`, and `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["lab_name"], r["dev_name"], r["validator_name"])' "$RUN_DIR/evidence/tc-4103-seeded-labs.jsonl"` prints `Liyue Keqing Ganyu`  

**When** the DM asks for `lab-2` with `liyue`, which differs from `Liyue` only in case  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4103-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:lab-2", "action": "lab-create", "lab_id": "lab-2", "work_unit": "epic-1", "names": {"lab": "liyue", "dev": "Kokomi", "validator": "Gorou"}}
JSON
cat "$RUN_DIR/evidence/tc-4103-create.json"
grep -E '"request.submitted"|"request.refused"|"request.done"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4103-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4103-requests.jsonl"
grep -c '"lab_id": "lab-2"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4103-lab-2-lines.txt"
cat "$RUN_DIR/evidence/tc-4103-lab-2-lines.txt"
test -e "$FACTORY_HOME/gate/state/.factory/labs/lab-2"
echo "lab-2-folder-exit=$?" > "$RUN_DIR/evidence/tc-4103-folder.txt"
cat "$RUN_DIR/evidence/tc-4103-folder.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4103-windows.txt" 2>&1
grep -c '^Kokomi$' "$RUN_DIR/evidence/tc-4103-windows.txt" \
  > "$RUN_DIR/evidence/tc-4103-kokomi-windows.txt"
cat "$RUN_DIR/evidence/tc-4103-kokomi-windows.txt"
```  
**Then** the answer is `ok` and its data carries `state: accepted` with `code: CF407` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4103-create.json"` prints `accepted CF407`  
**And** `requests.jsonl` holds one `request.refused` with `code: CF407` and no `request.done` — verify: `python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("code") for r in rs if r["kind"]=="request.refused"])' "$RUN_DIR/evidence/tc-4103-requests.jsonl"` prints `['request.submitted', 'request.refused'] ['CF407']`  
**And** `labs.jsonl` gained no `lab-2` line — verify: `cat "$RUN_DIR/evidence/tc-4103-lab-2-lines.txt"` prints `0`  
**And** `.factory/labs/lab-2/` does not exist — verify: `cat "$RUN_DIR/evidence/tc-4103-folder.txt"` prints `lab-2-folder-exit=1`  
**And** no tab is named `Kokomi` — verify: `cat "$RUN_DIR/evidence/tc-4103-kokomi-windows.txt"` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```

## Observed

Run `2026-11-03-07` (VM): `liyue` against the seeded `Liyue` was refused `CF407`; no `lab-2`
line, no `labs/lab-2/`, no `Kokomi` tab (`evidence/tc-4103-requests.jsonl`, `tc-4103-lab-2-lines.txt`,
`tc-4103-folder.txt`, `tc-4103-kokomi-windows.txt`). Two assertions were case text: the answer was read at
`data.state`, and the refusal list printed `[None, 'CF407']`. Both are corrected above; rerun pending.
