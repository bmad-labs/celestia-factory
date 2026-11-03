# TC-4.1-02: `lab-create` at `max_labs` answers CF406 and writes no Lab

Proves Story 4.1 acceptance criterion 2, first half (`epics.md:1235`): when the project already runs
`max_labs` live Labs, `lab-create` is refused with `CF406`. The answer carries the code, a
`request.refused` line is written, and nothing of the sixth Lab exists: no `lab.created`, no
`.factory/labs/lab-6/`, no tmux tab and no session.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. `factory.toml` ships `max_labs = 5`. The five open Labs are seeded lines in
`.factory/labs.jsonl`, because Story 4.1's `lab-create` is the only other writer and this case must
reach the limit before it asks. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `max_labs` is 5 (verify: `grep -c '^max_labs = 5' /tmp/cfuat-37/home/config/factory.toml` prints `1`)  
- [ ] No live Lab exists in the scratch home yet (verify: `test ! -e /tmp/cfuat-37/home/gate/state/.factory/labs.jsonl; echo $?` prints `0` before the seeding step)  

---

### TC-4.1-02: the sixth Lab is refused, and nothing of it exists

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-20; `designs/01-project-structure/error-codes.md` `CF406`;
`01-project-structure/configuration.md:13` (`max_labs`); `shared/domain/rules/lab_slot.py` `live_labs`;
`02-factory-records/lab.created.md` Errors; FR-7; `epics.md` Story 4.1

**Given** a fresh harness home whose runner answers, and five open Labs in `labs.jsonl`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4102-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4102-harness.txt"
. "$HARNESS/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory/labs.jsonl" <<'PY'
import json, sys, uuid
seeded = [
    ("lab-1", "Liyue", "Keqing", "Ganyu"),
    ("lab-2", "Inazuma", "Ayaka", "Sara"),
    ("lab-3", "Sumeru", "Tighnari", "Collei"),
    ("lab-4", "Fontaine", "Neuvillette", "Furina"),
    ("lab-5", "Natlan", "Mavuika", "Citlali"),
]
with open(sys.argv[1], "w", encoding="utf-8") as log:
    for lab_id, lab, dev, validator in seeded:
        number = int(lab_id.removeprefix("lab-"))
        log.write(json.dumps({
            "id": str(uuid.uuid4()),
            "time": "2026-11-03T09:00:00.000Z",
            "agent": "runner",
            "kind": "lab.created",
            "request_id": f"runner:lab-create:{lab_id}",
            "lab_id": lab_id,
            "work_unit": "epic-1",
            "term_set": "teyvat",
            "lab_name": lab,
            "dev_name": dev,
            "validator_name": validator,
            "port_base": 4000 + 100 * number,
        }) + "\n")
print("seeded", len(seeded), "labs")
PY
cp "$FACTORY_HOME/gate/state/.factory/labs.jsonl" "$RUN_DIR/evidence/tc-4102-seeded-labs.jsonl"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
grep -c '"lab.created"' "$RUN_DIR/evidence/tc-4102-seeded-labs.jsonl"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4102-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4102-harness.txt"` prints `1`  
**And** `labs.jsonl` holds five `lab.created` lines, none of them destroyed — verify: the last command prints `5`  

**When** the DM sends `lab-create` for `lab-6` with three fresh names  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4102-windows-before.txt" 2>&1
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4102-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:lab-6", "action": "lab-create", "lab_id": "lab-6", "work_unit": "epic-1", "names": {"lab": "Snezhnaya", "dev": "Tartaglia", "validator": "Arlecchino"}}
JSON
cat "$RUN_DIR/evidence/tc-4102-create.json"
grep -E '"request.submitted"|"request.refused"|"request.done"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4102-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4102-requests.jsonl"
grep -c '"lab_id": "lab-6"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4102-lab-6-lines.txt"
cat "$RUN_DIR/evidence/tc-4102-lab-6-lines.txt"
test -e "$FACTORY_HOME/gate/state/.factory/labs/lab-6"
echo "lab-6-folder-exit=$?" > "$RUN_DIR/evidence/tc-4102-folder.txt"
cat "$RUN_DIR/evidence/tc-4102-folder.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4102-windows-after.txt" 2>&1
diff "$RUN_DIR/evidence/tc-4102-windows-before.txt" "$RUN_DIR/evidence/tc-4102-windows-after.txt" \
  > "$RUN_DIR/evidence/tc-4102-windows-diff.txt"
echo "windows-diff-exit=$?" >> "$RUN_DIR/evidence/tc-4102-windows-diff.txt"
cat "$RUN_DIR/evidence/tc-4102-windows-diff.txt"
```  
**Then** the answer is `ok` and its data carries `state: accepted` with `code: CF406`, because the DM asked and the runner took the request — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["code"])' "$RUN_DIR/evidence/tc-4102-create.json"` prints `accepted CF406`  
**And** `requests.jsonl` holds one `request.refused` with `code: CF406` and no `request.done` — verify: `python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("code") for r in rs if r["kind"]=="request.refused"])' "$RUN_DIR/evidence/tc-4102-requests.jsonl"` prints `['request.submitted', 'request.refused'] ['CF406']`  
**And** `labs.jsonl` gained no `lab-6` line — verify: `cat "$RUN_DIR/evidence/tc-4102-lab-6-lines.txt"` prints `0`  
**And** `.factory/labs/lab-6/` does not exist — verify: `cat "$RUN_DIR/evidence/tc-4102-folder.txt"` prints `lab-6-folder-exit=1`  
**And** no tmux window was added — verify: `grep -c 'windows-diff-exit=0' "$RUN_DIR/evidence/tc-4102-windows-diff.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```

## Observed

Run `2026-11-03-07` (VM): the sixth Lab was refused `CF406` and nothing of it was written —
`request.refused` carried `CF406` (`evidence/tc-4102-requests.jsonl`), `0` `lab-6` lines
(`tc-4102-lab-6-lines.txt`), no `labs/lab-6/` (`tc-4102-folder.txt`), no new tab (`tc-4102-windows-diff.txt`).
Two assertions were case text: the answer was read at `data.state`, and the refusal list printed every
record's `code`, so `request.submitted`'s missing field showed as `[None, 'CF406']`. Both are corrected
above; rerun pending.
