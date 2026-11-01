# TC-2.12-07: `celestia status` counts the question that waits for the User

Proves the status surface Story 2.12 makes true: `control.status` reports the open Escalations and the
summary says how many questions wait, so the User sees at a glance that the Factory asked one.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-16`)

**Host / environment**: the same scratch home as TC-2.12-01, after at least one Escalation was opened and
left open.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)
- [ ] At least one Escalation is open (verify the count printed in the block below is over `0`)

---

### TC-2.12-07: the count and the summary agree with the log

**Priority**: High
**Design Ref**: `designs/README.md` "Escalation"; `03-ingress-api/rpc/control.status.md`; `01-project-structure/modules.md` `GetStatusUseCase`

**Given** the Escalations opened by the earlier cases, some open and some closed  
**When** the User runs `celestia status` and `celestia status --json`  
```bash
. "$RUN_DIR/env.sh"
python3 - "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
closed = {row["escalation_id"] for row in rows if row["kind"] in ("escalation.answered", "escalation.closed", "escalation.default-used")}
opened = [row for row in rows if row["kind"] == "escalation.opened"]
open_now = [row["id"] for row in opened if row["id"] not in closed]
print("open-in-log:", len(open_now))
open("/tmp/cfuat-212/open-count.txt", "w", encoding="utf-8").write(str(len(open_now)))
PY
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-21207-status.txt" 2>&1
cat "$RUN_DIR/evidence/tc-21207-status.txt"
"$FACTORY_HOME/bin/celestia" status --json > "$RUN_DIR/evidence/tc-21207-status.json" 2>&1
python3 - "$RUN_DIR/evidence/tc-21207-status.json" /tmp/cfuat-212/open-count.txt <<'PY'
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))["data"]
expected = int(open(sys.argv[2], encoding="utf-8").read())
print("open-escalations:", data["open_escalations"], "log-says:", expected)
print("summary-last-line:", data["summary"].splitlines()[-1])
print("lines:", len(data["summary"].splitlines()))
PY
```  
**Then** `open_escalations` equals the number of open Escalations in the log  
**And** the summary's last line names that many questions, or says `No question for you.` when the count is `0`  
**And** the summary still holds three lines at most  

**Cleanup**:
```bash
true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-16/summary.md`.
