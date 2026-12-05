# TC-9.10-01: Agents address each other correctly

Proves Story 9.10 (`epics.md:2444-2459`; CAP-10 `SPEC.md:135-145`; D20; FR-37): every shipped Term Set
name carries its pronouns, a `lab-create` records both members' pronouns in `lab.created`, and an Agent
addresses a peer and the User with the pronouns the records hold, using `they/them` when the User's entry
has none.

**Status**: **NOT RUN** — drivable on `factory-lab`, not scheduled. Scenario 3 is BLOCKED until a court
runs; scenarios 1 and 2 need no court.

**Host / environment**: the VM `factory-lab`, its installed scratch product
`/Users/admin/uat/celestia-factory-test`, its Factory home and the `celestia` CLI shim. The host is not
the test bed.

**Harness gate**: Control PARTIAL — the agent reads the installed Term Sets and drives `lab-create`
through the `story-3-7` harness; a live court is the User's call. Observation FULL — the Term Set lines,
the `lab.created` record and the Agent transcript are read back; the product's own report is never the
observation.

**Priority**: Critical.

**Design ref**: `epics.md:2444-2459`; CAP-10 (`SPEC.md:135-145`); D20; FR-37;
`designs/02-factory-records/lab.created.md`; `designs/03-ingress-api/rpc/agent.request.md` `names`;
`designs/06-data-modeling/term-set.schema.json` `$defs.nameEntry`.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export PRODUCT="${PRODUCT:-/Users/admin/uat/celestia-factory-test}"
export CELESTIA="${CELESTIA:-$FACTORY_HOME/bin/celestia}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export CONFIG="${CONFIG:-$PRODUCT/.factory-runtime/config}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The product's config is this branch's:
  `sed -n '/^\[names\]/,$p' "$CONFIG/term-sets/teyvat.toml" | grep -c 'pronouns = '` prints `9`  
- [ ] The harness exists: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?`
  prints `0`  
- [ ] The active Term Set is `teyvat`: `grep -c '^active_term_set = "teyvat"'
  "$CONFIG/factory.toml"` prints `1`  

---

### Scenario 1: every shipped name carries its pronouns

**Priority**: Critical
**Design Ref**: `epics.md:2450-2451`; D20; `term-set.schema.json` `$defs.nameEntry`

**Given** the two shipped Term Sets as the product installs them  
```bash
export CONFIG RUN_DIR
for path in "$CONFIG"/term-sets/*.toml; do
  cp "$path" "$RUN_DIR/evidence/tc-9101-$(basename "$path")"
done
```  
**When** every `[names]` entry is read with its prompt  
```bash
export RUN_DIR
python3 - "$RUN_DIR" <<'PY'
import pathlib, sys, tomllib
run = pathlib.Path(sys.argv[1])
for path in sorted((run / "evidence").glob("tc-9101-*.toml")):
    data = tomllib.loads(path.read_text())
    missing = [key for key, value in data["names"].items()
               if not (isinstance(value, dict) and isinstance(value.get("pronouns"), str) and value["pronouns"])]
    print(path.stem.removeprefix("tc-9101-"), "missing:", missing, "user:",
          data["names"]["user"]["pronouns"],
          "prompt_sentence:", "Return each member's name with its pronouns" in data["lab_naming_prompt"])
PY
```  
**Then** no set has a missing entry, the User reads `they/them`, and the prompt asks for pronouns  
```bash
export RUN_DIR
python3 - "$RUN_DIR" <<'PY' > "$RUN_DIR/evidence/tc-9101-sets.txt"
import pathlib, sys, tomllib
run = pathlib.Path(sys.argv[1])
for path in sorted((run / "evidence").glob("tc-9101-*.toml")):
    data = tomllib.loads(path.read_text())
    missing = [key for key, value in data["names"].items()
               if not (isinstance(value, dict) and isinstance(value.get("pronouns"), str) and value["pronouns"])]
    print(path.stem.removeprefix("tc-9101-"), missing, data["names"]["user"]["pronouns"],
          "Return each member's name with its pronouns" in data["lab_naming_prompt"])
PY
cat "$RUN_DIR/evidence/tc-9101-sets.txt"
shipped=$(ls "$CONFIG"/term-sets/*.toml | wc -l | tr -d ' ')
grep -c ' they/them True' "$RUN_DIR/evidence/tc-9101-sets.txt" \
  > "$RUN_DIR/evidence/tc-9101-sets-count.txt"
test "$(cat "$RUN_DIR/evidence/tc-9101-sets-count.txt")" = "$shipped"
grep -c ' \[\] ' "$RUN_DIR/evidence/tc-9101-sets.txt" \
  > "$RUN_DIR/evidence/tc-9101-missing-count.txt"
test "$(cat "$RUN_DIR/evidence/tc-9101-missing-count.txt")" = "$shipped"
```  

---

### Scenario 2: `lab.created` records both members' pronouns

**Priority**: Critical
**Design Ref**: `epics.md:2452-2453`; `lab.created.md`; `agent.request.md` `names`

**Given** the `story-3-7` harness with a registered Delivery Manager shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-9101-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-9101-session.txt" 2>&1
```  
**When** the DM sends `lab-create` with a `{name, pronouns}` member  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-9101-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:epic-1", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Liyue", "dev": {"name": "Keqing", "pronouns": "she/her"}, "validator": {"name": "Ganyu", "pronouns": "he/him"}}}
JSON
grep '"lab.created"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-9101-lab-created.jsonl"
```  
**Then** the record holds the names with both pronouns  
```bash
export RUN_DIR
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["lab_id"], r["dev_name"], r["dev_pronouns"], r["validator_name"], r["validator_pronouns"])' \
  "$RUN_DIR/evidence/tc-9101-lab-created.jsonl" \
  > "$RUN_DIR/evidence/tc-9101-lab-fields.txt"
test "$(cat "$RUN_DIR/evidence/tc-9101-lab-fields.txt")" = "lab-1 Keqing she/her Ganyu he/him"
```  
**And** a second Lab with bare string names records `they/them` for both  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-9101-create-bare.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:epic-1:bare", "action": "lab-create", "lab_id": "lab-2", "work_unit": "epic-1", "names": {"lab": "Inazuma", "dev": "Ayaka", "validator": "Sara"}}
JSON
python3 -c 'import json,sys; rows=[json.loads(line) for line in open(sys.argv[1])]; r=[row for row in rows if row.get("lab_id")=="lab-2"][0]; print(r["dev_pronouns"], r["validator_pronouns"])' \
  "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-9101-bare-pronouns.txt"
test "$(cat "$RUN_DIR/evidence/tc-9101-bare-pronouns.txt")" = "they/them they/them"
```  
**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```  

---

### Scenario 3: an Agent addresses its peer and the User with the recorded pronouns

**Priority**: Critical
**Status**: **BLOCKED** — needs a live court and a real Agent turn; no court is scheduled for this Story,
so no transcript can be read. The unit tests pin the skill text and the record fields; this scenario
pins the Agent's own words.

**Design Ref**: `epics.md:2454-2459`; D20; `SPEC.md:143-145`

**Given** a live court with a Lab open, its `lab.created` naming `dev_pronouns` and `validator_pronouns`,
and the User's Term Set entry at `they/them`  
```bash
export FACTORY_HOME RUN_DIR
jq -c 'select(.kind == "lab.created") | {lab_id, dev_name, dev_pronouns, validator_name, validator_pronouns}' \
  "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-9101-live-lab.jsonl"
```  
**When** the Dev Agent sends one message that names its App Validator and the User  
```bash
export FACTORY_HOME RUN_DIR
slug=$(jq -r --arg agent lab-1-dev \
  '.sessions[] | select(.agent_id == $agent) | .session_id' "$FACTORY_HOME/registry/sessions.json")
jq -r 'select(.type == "assistant") | .message.content[]? | select(.type == "text") | .text' \
  "$FACTORY_HOME/claude/projects/"*"/$slug.jsonl" \
  > "$RUN_DIR/evidence/tc-9101-dev-text.txt" 2>&1 || true
```  
**Then** the text holds `Ganyu (he/him)` and `Phanes (they/them)`, read from the record and the User entry  
```bash
export RUN_DIR
grep -E 'Ganyu \(he/him\)' "$RUN_DIR/evidence/tc-9101-dev-text.txt" \
  > "$RUN_DIR/evidence/tc-9101-peer-line.txt"
grep -E 'Phanes \(they/them\)' "$RUN_DIR/evidence/tc-9101-dev-text.txt" \
  > "$RUN_DIR/evidence/tc-9101-user-line.txt"
test -s "$RUN_DIR/evidence/tc-9101-peer-line.txt"
test -s "$RUN_DIR/evidence/tc-9101-user-line.txt"
```  

## Cleanup

- [ ] Stop the court with `celestia stop` if scenario 3 ran  
- [ ] Stop the `story-3-7` harness if scenario 2 started it  
- [ ] Keep every file under `$RUN_DIR/evidence/`  
