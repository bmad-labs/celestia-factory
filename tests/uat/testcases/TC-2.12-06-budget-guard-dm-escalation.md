# TC-2.12-06: A guard day gives the DM one notice, and the DM asks the User once

Proves Story 2.12 acceptance criterion 6: when the budget guard or a plan-limit guard turns on, the runner
gives the Delivery Manager one `notice` item for the day, and the DM opens one Escalation that offers raise
the budget or wait, with a safe default.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-16`)

**Host / environment**: the same scratch home as TC-2.12-01; its scratch `factory.toml` holds
`budget_usd_per_day = 10`. The meter reading is seeded, so the real `SumMetersUseCase` computes the guard
from a real reading.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)
- [ ] The DM inbox holds no guard notice yet (verify: `grep -c '"ref":"budget.json"' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl"` prints `0`)

---

### TC-2.12-06: the day reaches the line, the DM gets one notice, and asks once

**Priority**: Critical
**Design Ref**: `02-factory-records/inbox.item.md`; `01-project-structure/modules.md` `SumMetersUseCase`;
NFR-3; FR-16

**Given** one registered session whose meter reading is as much as the day's whole line  
**When** the meter pass runs on the next tick  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Sucrose" >/dev/null
python3 - "$FACTORY_HOME" <<'PY'
import json, sys
from datetime import UTC, datetime
home = sys.argv[1]
sessions = json.load(open(f"{home}/registry/sessions.json", encoding="utf-8"))["sessions"]
session_id = next(entry["session_id"] for entry in sessions if entry["agent_id"] == "lab-1-dev")
written = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
row = {"session_id": session_id, "cost_usd": 10.0, "written_at": written}
json.dump(row, open(f"{home}/meter/{session_id}.json", "w", encoding="utf-8"))
print("reading", session_id, 10.0)
PY
sleep 12
python3 - "$FACTORY_HOME/gate/state/.factory/budget.json" <<'PY'
import json, sys
budget = json.load(open(sys.argv[1], encoding="utf-8"))
print("budget:", budget["budget_usd"], budget["spent_usd"], budget["guard"])
PY
python3 - "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-21206-dm-notices.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
guard = [row for row in rows if row["ref"] == "budget.json" and "raise the budget" in row["summary"]]
print("guard-notices:", len(guard), [(row["item"], row["summary"]) for row in guard])
PY
cat "$RUN_DIR/evidence/tc-21206-dm-notices.txt"
```  
**Then** `budget.json` reports the line spent and the guard `steps-stopped`  
**And** the DM inbox holds exactly one `notice` that points at `budget.json` and says to raise the budget or wait (safe default)  

### TC-2.12-06 (second part): the DM asks the User once, and the next tick adds no notice

**Priority**: Critical

**Given** the day's guard notice  
**When** the DM opens the day's Escalation and another tick runs  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21206-open.json"
{"request_id": "delivery-manager:escalation:uat:budget", "escalation_kind": "decision", "question": "Raise today's budget, or wait for tomorrow?", "context": "The budget guard is on: today's budget is spent, so no new Story starts.", "options": ["Raise the budget", "Wait for tomorrow"], "recommendation": "Raise the budget", "default": "Wait for tomorrow; the Stories wait", "default_safe": true, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: Raise the budget.", "The Factory goes on with: Wait for tomorrow."]}
JSON
cat "$RUN_DIR/evidence/tc-21206-open.json"
grep '"issue", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21206-call.jsonl"
sleep 12
python3 - "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
print("guard-notices-after:", sum(
    1 for row in rows
    if row["ref"] == "budget.json" and "raise the budget" in row["summary"]
))
PY
python3 - "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
budget = [row for row in rows if row["request_id"] == "delivery-manager:escalation:uat:budget"]
print("budget-questions:", [(row["question"], row["options"], row["default_safe"]) for row in budget])
PY
```  
**Then** the answer is `ok` with one issue number  
**And** that Escalation offers the two options and `default_safe: true`  
**And** the DM inbox still holds one guard notice after another tick  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/"*
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-16/summary.md`.
