# TC-4.7-09: The Delivery Manager relays an `in-review` result to the Lab that holds the Story

Proves Story 4.7 acceptance criterion 10 (`epics.md:1359-1360`, leader answer B 2026-11-04): when a
`build-result` item in the Delivery Manager's inbox reads `in-review`, it reads the record its `ref`
names for the result's `head` and `status`, finds the Lab that holds the Story's `lab_id`, adds that
Lab's App Validator to its contacts, and sends it one `SendMessage` naming the Story and the SHA; a
`blocked` result sends no message. Two Labs are open, and the Story belongs to the second one, so a
relay to the newest Lab fails the case.

**Status**: BLOCKED 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), not run — the relay is one
`SendMessage` from a live Delivery Manager turn, so the case needs a real Claude Code session on the pinned
version, at the User's provider cost. The skill text it exercises is unit-proved by
`test_delivery_manager_skill_validation.py`.

**Host / environment**: the VM `factory-lab`, a Factory home with a Delivery Manager and two Labs, and one
real Claude Code 2.1.308 session for the Delivery Manager. The Validators' side is observed through the
runner's `channel.message` records, not through their windows.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] A real Claude Code 2.1.308 install answers in the guest (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version` prints `2.1.308 (Claude Code)`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-09: one relay to `lab-2`'s Validator for `in-review`, none for `blocked`

**Priority**: Critical
**Design Ref**: AD-12 `:363`; `skills/factory-delivery-manager/SKILL.md` `## Validate a Story`;
`shared/domain/rules/inbox.py`; `shared/files/repositories/schemas/02-factory-records/P_LAB_CREATED.schema.json:35`;
`epics.md` Story 4.7

**Given** a Factory home with two Lab records, Story `4-7` held by `lab-2` and `validating` at a committed  
SHA, and one `in-review` `build-result` item in the Delivery Manager's inbox whose `ref` names the result  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4709-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4709-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY/labs.jsonl" <<'PY'
import json, sys
rows = [
    {"id": "0199a6f0-0470-7000-8000-000000000470", "time": "2026-11-04T08:00:00.000Z",
     "agent": "runner", "kind": "lab.created", "request_id": "runner:lab:lab-1",
     "lab_id": "lab-1", "lab_name": "Adepti", "dev_name": "Keqing", "validator_name": "Ganyu",
     "port_base": 4100},
    {"id": "0199a6f0-0474-7000-8000-000000000474", "time": "2026-11-04T08:10:00.000Z",
     "agent": "runner", "kind": "lab.created", "request_id": "runner:lab:lab-2",
     "lab_id": "lab-2", "lab_name": "Qixing", "dev_name": "Ningguang", "validator_name": "Shenhe",
     "port_base": 4200},
]
open(sys.argv[1], "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
PY
mkdir -p "$FACTORY/runs/4-7"
python3 - "$FACTORY/runs/4-7/state.jsonl" <<'PY'
import json, sys
sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
baseline = "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"
rows = [
    {"id": "0199a6f0-0470-7000-8000-000000000470", "time": "2026-11-04T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "runner:run:4-7:claimed",
     "story_id": "4-7", "from": None, "to": "claimed", "lab_id": "lab-2", "sha": baseline,
     "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0471-7000-8000-000000000471", "time": "2026-11-04T08:05:00.000Z",
     "agent": "lab-2-dev", "kind": "run.state-changed", "request_id": "runner:run:4-7:building",
     "story_id": "4-7", "from": "claimed", "to": "building", "lab_id": "lab-2",
     "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0472-7000-8000-000000000472", "time": "2026-11-04T08:10:00.000Z",
     "agent": "lab-2-validator", "kind": "run.state-changed",
     "request_id": "lab-2-validator:run:4-7:validating:1", "story_id": "4-7",
     "from": "building", "to": "validating", "lab_id": "lab-2", "lab_loop": 0,
     "review_cycle": 0, "sha": sha},
    {"id": "0199a6f0-0476-7000-8000-000000000476", "time": "2026-11-04T08:15:00.000Z",
     "agent": "runner", "kind": "run.build-result", "request_id": "runner:build:4-7:3f9a1c2b7d4e",
     "story_id": "4-7", "status": "in-review",
     "spec_path": ".ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md",
     "head": sha, "baseline_revision": baseline, "dirty": False},
]
open(sys.argv[1], "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
PY
mkdir -p "$FACTORY/agents/delivery-manager"
python3 - "$FACTORY/agents/delivery-manager/inbox.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0477-7000-8000-000000000477", "time": "2026-11-04T08:25:00.000Z",
       "agent": "runner", "kind": "inbox.item", "request_id": "runner:build-result:uat-4709",
       "to": "delivery-manager", "item": "build-result", "ref": "0199a6f0-0476-7000-8000-000000000476",
       "summary": "Story 4-7 build result: in-review"}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(row) + "\n")
PY
printf 'labs.jsonl\nruns/4-7/state.jsonl\nagents/delivery-manager/inbox.jsonl\n' \
  >> "$FACTORY_HOME/registry/write-journal.txt"
cat "$FACTORY/labs.jsonl" "$FACTORY/runs/4-7/state.jsonl" "$FACTORY/agents/delivery-manager/inbox.jsonl"
```
**Then** both Lab records name their Validator (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print([(r["lab_id"], r["validator_name"]) for r in rows])' "$FACTORY_HOME/gate/state/.factory/labs.jsonl"` prints `[('lab-1', 'Ganyu'), ('lab-2', 'Shenhe')]`)  
**And** the Story's newest run-state record is `validating` in `lab-2` (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=[x for x in rows if x["kind"]=="run.state-changed"][-1]; print(r["to"], r["lab_id"])' "$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"` prints `validating lab-2`)  
**And** the inbox holds one `in-review` `build-result` item whose `ref` names the result (verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["item"], r["ref"])' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl"` prints `build-result 0199a6f0-0476-7000-8000-000000000476`)  

**When** the Delivery Manager's real session reads its inbox and follows `## Validate a Story`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
REF=$(python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["ref"])' "$FACTORY/agents/delivery-manager/inbox.jsonl")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=delivery-manager FACTORY_AGENT_ID=delivery-manager \
  "$CLI" records show --record run-state --id "$REF" > "$RUN_DIR/evidence/tc-4709-build-result.json"
cat "$RUN_DIR/evidence/tc-4709-build-result.json"
echo "Drive the Delivery Manager's session by hand: run 'celestia inbox', read the '## Validate a Story'"
echo "section of skills/factory-delivery-manager/SKILL.md, read the result by its ref, and let the"
echo "session add the contact and send the one SendMessage."
read -r -p "Press Enter when the Delivery Manager turn has ended. " _
cp "$FACTORY/contacts.json" "$RUN_DIR/evidence/tc-4709-contacts.json" 2>/dev/null || true
cp "$FACTORY/channels/dm-delivery-manager-lab-1-validator.jsonl" \
  "$RUN_DIR/evidence/tc-4709-lab-1-messages.jsonl" 2>/dev/null || true
cp "$FACTORY/channels/dm-delivery-manager-lab-2-validator.jsonl" \
  "$RUN_DIR/evidence/tc-4709-lab-2-messages.jsonl" 2>/dev/null || true
cat "$RUN_DIR/evidence/tc-4709-contacts.json" "$RUN_DIR/evidence/tc-4709-lab-2-messages.jsonl" 2>/dev/null \
  || echo "no contact or message record"
```
**Then** the item's `ref` names the `in-review` result at the head SHA (verify: `python3 -c 'import json,sys; r=json.load(open(sys.argv[1]))["data"]["record"]["fields"]; print(r["status"], r["head"])' "$RUN_DIR/evidence/tc-4709-build-result.json"` prints `in-review 3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345`)  
**And** the Delivery Manager added `lab-2-validator` to its own contacts before the relay — verify: `python3 -c 'import json,sys; print("lab-2-validator" in json.load(open(sys.argv[1]))["may_message"]["delivery-manager"])' "$RUN_DIR/evidence/tc-4709-contacts.json"` prints `True`  
**And** the runner recorded one `channel.message` from the Delivery Manager to `lab-2-validator` — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows), rows[-1]["from"], rows[-1]["to"], "4-7" in rows[-1]["text"], "3f9a1c2b7d4e" in rows[-1]["text"])' "$RUN_DIR/evidence/tc-4709-lab-2-messages.jsonl"` prints `1 delivery-manager ['lab-2-validator'] True True`  
**And** the `lab-1` Validator heard nothing — verify: `test ! -e "$RUN_DIR/evidence/tc-4709-lab-1-messages.jsonl"; echo $?` prints `0`  
**And** it names no Scenario text — verify: `grep -c 'HS-' "$RUN_DIR/evidence/tc-4709-lab-2-messages.jsonl"` prints `0`  

**When** the same inbox holds a `blocked` result instead  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY/agents/delivery-manager/inbox.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0478-7000-8000-000000000478", "time": "2026-11-04T08:35:00.000Z",
       "agent": "runner", "kind": "inbox.item", "request_id": "runner:build-result:uat-4709b",
       "to": "delivery-manager", "item": "build-result", "ref": "0199a6f0-0479-7000-8000-000000000479",
       "summary": "Story 4-7 build result: blocked; the spec stayed in-progress"}
open(sys.argv[1], "a", encoding="utf-8").write(json.dumps(row) + "\n")
PY
echo "Drive the Delivery Manager's session by hand again: 'celestia inbox', then its skill's step."
read -r -p "Press Enter when the second Delivery Manager turn has ended. " _
cp "$FACTORY/channels/dm-delivery-manager-lab-2-validator.jsonl" \
  "$RUN_DIR/evidence/tc-4709-lab-2-messages-after-blocked.jsonl" 2>/dev/null || true
cat "$RUN_DIR/evidence/tc-4709-lab-2-messages-after-blocked.jsonl" 2>/dev/null || echo "no message record"
```
**Then** no second message went to the Validator — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len([r for r in rows if r["kind"]=="channel.message"]))' "$RUN_DIR/evidence/tc-4709-lab-2-messages-after-blocked.jsonl"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
