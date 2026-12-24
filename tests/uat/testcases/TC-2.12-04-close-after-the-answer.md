# TC-2.12-04: The opener closes an answered Escalation, and no one else may

Proves Story 2.12 acceptance criteria 4 and the owner rule: `celestia escalation open` with `close` writes
`escalation.closed` and closes the issue; another Agent is `CF303`, and an Escalation nobody answered is
`CF302` instead of closing.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-16`)

**Host / environment**: the same scratch home as TC-2.12-01. The `answered` record is seeded, because
`celestia decision record` is Story 2.13's; the seed is the only fabricated line of this case.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)

---

### TC-2.12-04: the DM closes the question it opened, after the answer

**Priority**: Critical
**Design Ref**: `02-factory-records/escalation.closed.md`; `04-egress-api/github.md` "Close issue"; FR-17

**Given** a DM Escalation the User answered  
**When** the opener closes it with `close` and `outcome`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21204-open.json"
{"request_id": "delivery-manager:escalation:uat:close", "escalation_kind": "decision", "question": "Unlock after 15 minutes, or only by an admin?", "context": "PR 42 failed review 5 times.", "options": ["Unlock after 15 minutes", "Admin unlocks only"], "recommendation": "Unlock after 15 minutes", "default": "Story 1-2 waits", "default_safe": false, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: Unlock after 15 minutes.", "The Factory goes on with: Admin unlocks only."]}
JSON
cat "$RUN_DIR/evidence/tc-21204-open.json"
ESCALATION_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["escalation_id"])' \
  "$RUN_DIR/evidence/tc-21204-open.json")"
echo "$ESCALATION_ID" > "$RUN_DIR/evidence/tc-21204-id.txt"
python3 - "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" "$ESCALATION_ID" <<'PY'
import json, sys, uuid
from datetime import UTC, datetime
path, escalation_id = sys.argv[1], sys.argv[2]
now = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
row = {
    "id": str(uuid.uuid7()),
    "time": now,
    "agent": "delivery-manager",
    "kind": "escalation.answered",
    "request_id": f"delivery-manager:answer:{escalation_id}",
    "escalation_id": escalation_id,
    "decision_id": str(uuid.uuid7()),
}
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(row) + "\n")
print("answered", escalation_id)
PY
grep -c '"issue", "close"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21204-closes-before.txt" || true
celestia escalation open <<JSON > "$RUN_DIR/evidence/tc-21204-close.json"
{"request_id": "delivery-manager:escalation-close:uat", "close": "$ESCALATION_ID", "outcome": "Story 1-2 re-dispatched with a 15-minute unlock."}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21204-close-exit.txt"
cat "$RUN_DIR/evidence/tc-21204-close.json" "$RUN_DIR/evidence/tc-21204-close-exit.txt"
grep '"issue", "close"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21204-close-call.jsonl"
python3 - "$UAT_GH_LOG" "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" "$ESCALATION_ID" <<'PY'
import json, sys
calls = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
closes = [call["argv"] for call in calls if call["argv"][:2] == ["issue", "close"]]
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
closed = [row for row in rows if row["kind"] == "escalation.closed"]
print("close-argv:", closes[-1])
print("closed-records:", [(row["agent"], row["escalation_id"] == sys.argv[3], row["outcome"]) for row in closed])
PY
```  
**Then** the answer is `ok` with the escalation id, the issue number and its URL, and the exit code is `0`  
**And** the call is `gh issue close <number> --reason completed --repo acme/uat212`  
**And** one `escalation.closed` line names that escalation id, the outcome, and the Delivery Manager as its writer  

### TC-2.12-04 (second part): a retried close answers the first one and closes nothing new

**Priority**: High

**Given** the close of the first part  
**When** the same call runs again  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
ESCALATION_ID="$(cat "$RUN_DIR/evidence/tc-21204-id.txt")"
grep -c '"issue", "close"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21204-closes-a.txt"
celestia escalation open <<JSON > "$RUN_DIR/evidence/tc-21204-close-again.json"
{"request_id": "delivery-manager:escalation-close:uat", "close": "$ESCALATION_ID", "outcome": "Story 1-2 re-dispatched with a 15-minute unlock."}
JSON
cat "$RUN_DIR/evidence/tc-21204-close-again.json"
grep -c '"issue", "close"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21204-closes-b.txt"
diff "$RUN_DIR/evidence/tc-21204-closes-a.txt" "$RUN_DIR/evidence/tc-21204-closes-b.txt" \
  > "$RUN_DIR/evidence/tc-21204-closes.diff"
cat "$RUN_DIR/evidence/tc-21204-closes.diff"
python3 -c 'import json,sys
rows=[json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
print("closed-records:", sum(1 for row in rows if row["kind"] == "escalation.closed"))' \
  "$FACTORY_HOME/gate/state/.factory/escalations.jsonl"
```  
**Then** the answer repeats the first one  
**And** the `issue close` count did not change — the `diff` printed nothing  
**And** `escalations.jsonl` holds one closing line per Escalation closed in this run  

### TC-2.12-04 (third part): another Agent may not close it

**Priority**: Critical

**Given** the same, already closed Escalation  
**When** the Operations Director closes it  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" operations-director operations-director "Alhaitham" >/dev/null
ESCALATION_ID="$(cat "$RUN_DIR/evidence/tc-21204-id.txt")"
celestia escalation open <<JSON > "$RUN_DIR/evidence/tc-21204-not-owner.json"
{"request_id": "operations-director:escalation-close:uat", "close": "$ESCALATION_ID", "outcome": "Closed by the wrong Agent."}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21204-not-owner-exit.txt"
cat "$RUN_DIR/evidence/tc-21204-not-owner.json" "$RUN_DIR/evidence/tc-21204-not-owner-exit.txt"
```  
**Then** the answer is `refused` with `CF303` and the exit code is `3`  

### TC-2.12-04 (fourth part): an Escalation nobody answered is not closed

**Priority**: Critical

**Given** an open Escalation with no answer  
**When** its opener closes it  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21204-open-unanswered.json"
{"request_id": "delivery-manager:escalation:uat:unanswered", "escalation_kind": "decision", "question": "Wait, or try again?", "context": "The job failed.", "options": ["Wait", "Try again"], "recommendation": "Try again", "default": "Wait", "default_safe": true, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 2, "option_effects": ["The Factory goes on with: Wait.", "The Factory goes on with: Try again."]}
JSON
UNANSWERED_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["escalation_id"])' \
  "$RUN_DIR/evidence/tc-21204-open-unanswered.json")"
celestia escalation open <<JSON > "$RUN_DIR/evidence/tc-21204-open-state.json"
{"request_id": "delivery-manager:escalation-close:unanswered", "close": "$UNANSWERED_ID", "outcome": "Nothing answered."}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21204-open-state-exit.txt"
cat "$RUN_DIR/evidence/tc-21204-open-state.json" "$RUN_DIR/evidence/tc-21204-open-state-exit.txt"
```  
**Then** the answer is `refused` with `CF302` and the exit code is `3`  
**And** no `escalation.closed` line names that escalation id  

**Cleanup**:
```bash
true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-16/summary.md`.
