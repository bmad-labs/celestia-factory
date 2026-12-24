# TC-2.13-02: A lost loop re-reads from the same cursor and writes no duplicate

Proves Story 2.13 acceptance criterion 1, the second half: the cursor in `github-watch.json` is written
after the items, so a watch that dies between its read and its write loses nothing. The next loop reads
the same comments again and writes no second item, and it rings nobody twice.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-17`)

**Host / environment**: the same scratch home as TC-2.13-01. The case puts the cursor back to the state
before the loop reported the comment — what a loop that died before its write leaves on disk — and lets
the real `loop` timer run again.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)

---

### TC-2.13-02: the cursor goes back, and the same comment is read again

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md` `WatchGitHubUseCase` ("If lost: the next loop reads from
the same cursor"); `02-factory-records/inbox.item.md` (a repeated request id returns the first record); D21

**Given** a second open Escalation on issue 61 and the User's comment on it  
**And** the cursor as it was before that loop ran  
**When** the loop reports the comment, and a second loop runs with the older cursor restored  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21302-open.json"
{"request_id": "delivery-manager:escalation:uat:lost-loop", "escalation_kind": "decision", "question": "Should the Factory retry the upload three times?", "context": "The Lab retries once today.", "options": ["Three retries", "One retry"], "recommendation": "Three retries", "default": "One retry", "default_safe": true, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: Three retries.", "The Factory goes on with: One retry."]}
JSON
cat "$RUN_DIR/evidence/tc-21302-open.json"
sleep 900 >/dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-21302-dm-pid.txt"
SESSION_PID=$(cat "$RUN_DIR/evidence/tc-21302-dm-pid.txt") \
  python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper"
# The cursor as a loop that died before its write leaves it: the state before this comment arrived.
cp "$FACTORY_HOME/gate/state/.factory/github-watch.json" "$RUN_DIR/evidence/tc-21302-cursor-before.json"
python3 - "$RUN_DIR/evidence/tc-21302-open.json" "$UAT_GH_STATE" <<'PY'
import json, sys
from datetime import UTC, datetime
issue = str(json.load(open(sys.argv[1], encoding="utf-8"))["data"]["issue"])
state = json.load(open(sys.argv[2], encoding="utf-8"))
now = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
state["comments"].setdefault(issue, []).append(
    {
        "id": 2101,
        "url": f"https://github.com/acme/uat213/issues/{issue}#issuecomment-2101",
        "body": "three retries please",
        "author": {"login": "octocat"},
        "createdAt": now,
    }
)
json.dump(state, open(sys.argv[2], "w", encoding="utf-8"), indent=2)
print("seeded issue", issue, "user comment 2101")
PY
```  
**Then** the restored cursor holds no entry for issue 61: the loop that reported the comment never wrote it  

### TC-2.13-02 (second part): the first report writes the item and the cursor

**Priority**: Critical

**Given** the older cursor is on disk  
**When** the `loop` timer runs  
```bash
. "$RUN_DIR/env.sh"
sleep 65
grep -h 'user-reply:2101' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-21302-item.jsonl"
cat "$RUN_DIR/evidence/tc-21302-item.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/github-watch.json" "$RUN_DIR/evidence/tc-21302-cursor-after.json"
cat "$RUN_DIR/evidence/tc-21302-cursor-after.json"
cat "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" > "$RUN_DIR/evidence/tc-21302-bell-after.txt"
python3 - "$RUN_DIR/evidence/tc-21302-bell-after.txt" <<'PY'
import sys
lines = [line for line in open(sys.argv[1], encoding="utf-8").read().splitlines() if line.strip()]
print("bell-lines:", len(lines))
PY
```  
**Then** one `user-reply` item names comment 2101, and the cursor gained its issue 61 entry  

### TC-2.13-02 (third part): the loop that dies before its write reports nothing twice

**Priority**: Critical

**Given** the same comment, and a cursor that never moved  
**When** the cursor is put back and the `loop` timer runs again  
```bash
. "$RUN_DIR/env.sh"
cp "$RUN_DIR/evidence/tc-21302-cursor-before.json" "$FACTORY_HOME/gate/state/.factory/github-watch.json"
cp "$RUN_DIR/evidence/tc-21302-bell-after.txt" "$RUN_DIR/evidence/tc-21302-bell-before.txt"
sleep 65
grep -h 'user-reply:2101' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-21302-item-again.jsonl"
cat "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" > "$RUN_DIR/evidence/tc-21302-bell-again.txt"
python3 - "$RUN_DIR/evidence/tc-21302-item.jsonl" "$RUN_DIR/evidence/tc-21302-item-again.jsonl" \
  "$RUN_DIR/evidence/tc-21302-bell-before.txt" "$RUN_DIR/evidence/tc-21302-bell-again.txt" \
  "$FACTORY_HOME/gate/state/.factory/github-watch.json" <<'PY'
import json, sys
before = open(sys.argv[1], encoding="utf-8").read().splitlines()
after = open(sys.argv[2], encoding="utf-8").read().splitlines()
bells_before = open(sys.argv[3], encoding="utf-8").read().splitlines()
bells_after = open(sys.argv[4], encoding="utf-8").read().splitlines()
cursor = json.load(open(sys.argv[5], encoding="utf-8"))
print("items:", len(before), "->", len(after))
print("bell-lines:", len(bells_before), "->", len(bells_after))
print("cursor-61:", [row for row in cursor["escalations"] if row["issue"] == 61])
PY
```  
**Then** the item count stayed at one: the second read wrote no duplicate item  
**And** the bell got no second line: the opener was not rung again  
**And** the cursor moved again, so the next loop reads from it  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-21302-dm-pid.txt")" 2>/dev/null || true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-17/summary.md`.
