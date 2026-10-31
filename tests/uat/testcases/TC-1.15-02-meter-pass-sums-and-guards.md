# TC-1.15-02: The meter pass sums the readings and sets the guard

Proves Story 1.15 acceptance criteria 2 and 3 on the real runner: every `tick` sums the meter files
into `budget.json` per Role and per day in list-price USD; a reading that drops starts a new baseline
and is logged; a stale reading does not move the plan guard; 90 % stops claims and 100 % tells every
Agent to finish its step.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-04`).

**Host / environment**: a scratch Factory home on a short path, served by the real `runner_app.py`
from a scratch copy of `runtime/` whose `factory.toml` holds `budget_usd_per_day = 10`. Two sessions
are registered. No GitHub, no keychain, no product repo, no Claude Code turn.

## Preconditions

- [ ] `$PROJECT_ROOT` and `$RUN_DIR/evidence/` exist (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves `$FACTORY_HOME` and its tick has run once (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` and `cat "$RUN_DIR/evidence/runner.log" | grep -c "serving"` prints `1`)
- [ ] `registry/sessions.json` names `lab-1-dev` (Role `dev`) and `review-lead` (verify: `python3 -c 'import json,os; print([s["role"] for s in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"]])'` prints `['dev', 'review-lead']`)
- [ ] `$FACTORY_HOME/meter/` holds no reading yet (verify: `ls "$FACTORY_HOME/meter" 2>/dev/null | wc -l` prints `0`)

---

### TC-1.15-02: Two sessions reach the line, then 90 %, then 100 %

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-13 "Meter" and "Budget guard"; `06-data-modeling/budget.jsonc`; `06-data-modeling/budget.schema.json`; `01-project-structure/modules.md` `SumMetersUseCase`

**Given** the two session readings report $9.00 for the Dev Agent and $1.00 for the Review Lead, both written now  
```bash
write_reading() {
  python3 - "$FACTORY_HOME/meter/$1.json" "$2" "$3" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
path, cost, age = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
written = (datetime.now(UTC) - timedelta(seconds=age)).isoformat(timespec="seconds").replace("+00:00", "Z")
json.dump({"session_id": path.rsplit("/", 1)[-1][:-5], "cost_usd": cost, "written_at": written},
          open(path, "w"))
PY
}
write_reading "$SESSION_DEV" 9.0 0
write_reading "$SESSION_REVIEW" 0.0 0
```  
**When** the next tick sums them  
**Then** `budget.json` holds the day, the line and the two Roles — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/budget.json")); print(d["day"], d["budget_usd"], d["spent_usd"], d["by_role"], d["guard"])'` prints the local date, `10 9.0 {'dev': 9.0, 'review-lead': 0.0} claims-stopped`  
**And** the guard says claims are stopped at 90 % — verify: the same command ends with `claims-stopped`  

**When** the Review Lead's reading reaches $1.00, so the day reaches the line  
**Then** `budget.json` says the steps are stopped — verify: the same command prints `10.0 {'dev': 9.0, 'review-lead': 1.0} steps-stopped`  
**And** every registered Agent has one `notice` that points at `budget.json` — verify: `grep -h '"ref":"budget.json"' "$FACTORY_HOME/gate/state/.factory/agents/"*/inbox.jsonl | grep -c '"item":"notice"'` prints `2`  
**And** the notice tells the Agent to finish its step — verify: `grep -h '"ref":"budget.json"' "$FACTORY_HOME/gate/state/.factory/agents/lab-1-dev/inbox.jsonl" | grep -c "finish your current step"` prints `1`  

**When** the Dev Agent's reading drops from $9.00 to $2.00, and a third reading reports a plan window of 99 % but is six minutes old  
```bash
write_reading "$SESSION_DEV" 2.0 0
write_reading "$SESSION_STALE" 0.0 360
python3 - "$FACTORY_HOME/meter/$SESSION_STALE.json" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
path = sys.argv[1]
d = json.load(open(path))
d["session_id"] = "$SESSION_STALE"
d["five_hour"] = {"used_pct": 99.0, "resets_at": int((datetime.now(UTC) + timedelta(hours=2)).timestamp())}
json.dump(d, open(path, "w"))
PY
```  
**Then** the drop starts a new baseline and is logged — verify: `grep -c "the meter reading dropped" "$RUN_DIR/evidence/runner.log"` prints `1`  
**And** the spend of the day is the two live readings — verify: the same budget command prints `1.0 {'dev': 0.0, 'review-lead': 1.0} normal` (the Dev Agent's $9.00 left with the new baseline)  
**And** the stale 99 % did not raise the plan guard — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/budget.json")); print(d["guard"], d.get("five_hour", {}).get("used_pct"))'` prints `normal 37.5`: the stale window moved nothing, and the runner kept the last value it saw  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/"*
launchctl bootout "gui/$(id -u)/dev.celestia.cfuat-uat15.runner" 2>/dev/null || true
rm -rf "$FACTORY_HOME"
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-04/summary.md`.
