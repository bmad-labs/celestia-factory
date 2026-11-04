# TC-5.4-02: The fix list reaches the Lab

Proves Story 5.4 acceptance criterion 1 (`epics.md:1544-1546`, AD-21, FR-10): the DM's agreed `send-back`
writes one Story-scope Handover Note naming every finding that stands, and the next Dev Agent session reads
that note at boot with `celestia records tail --record handover --agent-id delivery-manager --n 5`.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-06/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case uses two registered shells: a `delivery-manager` write and a `lab-1-dev` read. No
real GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.4-02: one note with every standing finding, read by the Lab

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.handover.write.md`; `03-ingress-api/rpc/agent.records.tail.md`;
`skills/factory-delivery-manager/SKILL.md` "Settle review comments"; `skills/factory-dev/SKILL.md` "Boot";
AD-21; FR-10

**Given** a harness home and a `delivery-manager` shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5402-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5402-harness.txt"
. "$HARNESS/env.sh"
```  
**Then** the runner answered — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5402-harness.txt"` prints `1`  

**When** the DM writes the Story's fix list, then the Dev reads the DM's newest note  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
sh -c '
  . "$HARNESS/env.sh"
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
    > "$RUN_DIR/evidence/tc-5402-dm-session.txt" 2>&1
  celestia handover write <<"JSON"
{"request_id": "delivery-manager:handover:4-2:review", "scope": "story", "story_id": "4-2", "text": "## Fix list\nFindings that stand:\n- 1. src/auth/lock.py:18 blocking: the lock never ends; add the unlock rule from PRD FR-12 AC2.\n- 2. src/auth/lock.py:7 should-fix: keep the counter in the session store, not a new table.\n"}
JSON
' > "$RUN_DIR/evidence/tc-5402-handover.json" 2>&1
cat "$RUN_DIR/evidence/tc-5402-handover.json"
sh -c '
  . "$HARNESS/env.sh"
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 4-2 \
    > "$RUN_DIR/evidence/tc-5402-dev-session.txt" 2>&1
  celestia records tail --record handover --agent-id delivery-manager --n 5
' > "$RUN_DIR/evidence/tc-5402-read.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5402-read.txt"
python3 - "$RUN_DIR/evidence/tc-5402-read.txt" > "$RUN_DIR/evidence/tc-5402-facts.txt" <<'PY'
import json, sys
answer = json.loads(open(sys.argv[1], encoding="utf-8").read())
records = answer["data"]["records"]
print("answer", answer["status"], answer["code"])
print("records", len(records))
print("story", records[0]["story_id"], records[0]["kind"])
print("scope", records[0]["scope"])
text = records[0]["text"]
for wording in ["1. src/auth/lock.py:18", "2. src/auth/lock.py:7", "the lock never ends", "session store"]:
    print("names", wording, wording in text)
PY
cat "$RUN_DIR/evidence/tc-5402-facts.txt"
```  
**Then** the DM's write answered `ok` with a record id — verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5402-handover.json"` prints `1`  
**And** the Dev's read names one Story-scope `handover.written` note for Story 4-2 — verify: `grep -c '^records 1$' "$RUN_DIR/evidence/tc-5402-facts.txt"` prints `1`, `grep -c '^story 4-2 handover.written$' "$RUN_DIR/evidence/tc-5402-facts.txt"` prints `1` and `grep -c '^scope story$' "$RUN_DIR/evidence/tc-5402-facts.txt"` prints `1`  
**And** that note names every standing finding with its number, file and line — verify: `grep -c '^names 1. src/auth/lock.py:18 True$' "$RUN_DIR/evidence/tc-5402-facts.txt"` prints `1` and `grep -c '^names 2. src/auth/lock.py:7 True$' "$RUN_DIR/evidence/tc-5402-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
