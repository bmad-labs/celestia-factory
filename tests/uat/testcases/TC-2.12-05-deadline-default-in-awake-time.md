# TC-2.12-05: A safe default is used when the deadline passes in awake time

Proves Story 2.12 acceptance criterion 3: the `loop` clock writes `escalation.default-used` and wakes the
opener only when `default_safe` is true; asleep hours do not run a deadline out, and an unsafe default
leaves the Escalation open.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-16`)

**Host / environment**: the same scratch home as TC-2.12-01. Three Escalations and one logged
`runner.sleep` are seeded into `.factory/`, because a real 24 h wait is not runnable; the loop is the real
one, and so is the clock over the seeded frames.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)
- [ ] The runner has been up less than a minute, so the next loop is inside this case (verify: `tail -1 "$RUN_DIR/evidence/runner.log"` names the runner)

---

### TC-2.12-05: the safe default is used, the unsafe one and the slept-over one are not

**Priority**: Critical
**Design Ref**: `02-factory-records/escalation.default-used.md`; `01-project-structure/modules.md`
`ApplyEscalationDeadlinesUseCase`; AD-12; FR-17

**Given** three Escalations: one whose 24 h deadline passed but a 20 h sleep keeps its awake time short, one whose 1 h deadline passed and whose default is safe, and one whose 1 h deadline passed and whose default is unsafe  
**When** the seeded records are in place and the loop runs  
```bash
. "$RUN_DIR/env.sh"
sleep 300 >/dev/null 2>&1 &
DM_PID=$!
echo "$DM_PID" > "$RUN_DIR/evidence/tc-21205-dm-pid.txt"
SESSION_PID=$DM_PID python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
mkdir -p "$FACTORY_HOME/gate/state/.factory/runner"
python3 - "$FACTORY_HOME/gate/state/.factory" <<'PY'
import json, sys, uuid
from datetime import UTC, datetime, timedelta
root = sys.argv[1]
now = datetime.now(UTC)

def stamp(moment):
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")

def opened(name, opened_at, hours, safe):
    fields = {
        "issue": 900,
        "escalation_kind": "decision",
        "question": f"UAT {name}: raise the budget, or wait?",
        "context": "A seeded question for the deadline clock.",
        "options": ["Raise the budget", "Wait"],
        "recommendation": "Raise the budget",
        "default": f"Wait ({name})",
        "default_safe": safe,
        "deadline": stamp(opened_at + timedelta(hours=hours)),
    }
    return {
        "id": str(uuid.uuid7()),
        "time": stamp(opened_at),
        "agent": "delivery-manager",
        "kind": "escalation.opened",
        "request_id": f"delivery-manager:escalation:uat:{name}",
        **fields,
    }

slept = opened("slept", now - timedelta(hours=30), 24, True)
safe = opened("safe", now - timedelta(hours=2), 1, True)
unsafe = opened("unsafe", now - timedelta(hours=2), 1, False)
with open(f"{root}/escalations.jsonl", "a", encoding="utf-8") as handle:
    for row in (slept, safe, unsafe):
        handle.write(json.dumps(row) + "\n")
sleep = {
    "id": str(uuid.uuid7()),
    "time": stamp(now - timedelta(hours=10)),
    "agent": "runner",
    "kind": "runner.sleep",
    "request_id": "runner:sleep:uat",
    "from": stamp(now - timedelta(hours=30)),
    "to": stamp(now - timedelta(hours=10)),
    "seconds": 20 * 3600,
}
with open(f"{root}/runner/sleeps.jsonl", "a", encoding="utf-8") as handle:
    handle.write(json.dumps(sleep) + "\n")
print("seeded", slept["id"], safe["id"], unsafe["id"])
open("/tmp/cfuat-212/seeded-ids.json", "w", encoding="utf-8").write(
    json.dumps({"slept": slept["id"], "safe": safe["id"], "unsafe": unsafe["id"]})
)
PY
sleep 65
python3 - "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" /tmp/cfuat-212/seeded-ids.json \
  "$RUN_DIR/evidence/runner.log" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
ids = json.load(open(sys.argv[2], encoding="utf-8"))
used = [row for row in rows if row["kind"] == "escalation.default-used"]
print("defaults-used:", [(row["escalation_id"], row["default"], row["awake_hours"]) for row in used])
print("slept-used:", ids["slept"] in {row["escalation_id"] for row in used})
print("safe-used:", ids["safe"] in {row["escalation_id"] for row in used})
print("unsafe-used:", ids["unsafe"] in {row["escalation_id"] for row in used})
PY
grep -h '"ref":"' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  | python3 -c 'import json,sys
rows=[json.loads(line) for line in sys.stdin]
print("dm-items:", [(row["item"], row["summary"]) for row in rows if row["kind"] == "inbox.item"])'
sleep 1
cat "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" > "$RUN_DIR/evidence/tc-21205-bell.txt"
cat "$RUN_DIR/evidence/tc-21205-bell.txt"
```  
**Then** exactly one `escalation.default-used` line names the safe Escalation, with its default and its awake hours  
**And** the slept-over Escalation wrote none: its 20 asleep hours did not count  
**And** the unsafe Escalation wrote none and stays open  
**And** the Delivery Manager has one `notice` that points at the safe Escalation and repeats its default  
**And** the bell of the Delivery Manager holds the wake line, so the opener was rung  

### TC-2.12-05 (second part): the next loop writes nothing again

**Priority**: High

**Given** the default already used  
**When** the loop runs once more  
```bash
. "$RUN_DIR/env.sh"
sleep 65
python3 - "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
print("defaults-used:", sum(1 for row in rows if row["kind"] == "escalation.default-used"))
PY
```  
**Then** the count of `escalation.default-used` lines did not grow  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-21205-dm-pid.txt")" 2>/dev/null || true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-16/summary.md`.
