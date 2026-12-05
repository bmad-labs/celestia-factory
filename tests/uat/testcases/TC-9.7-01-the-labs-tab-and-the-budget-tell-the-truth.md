# TC-9.7-01: The Labs tab and the budget tell the truth

Proves Story 9.7 (`epics.md:2374-2401`; CAP-7 `SPEC.md:102-118`; D7, D8, D9, D19; FR-45, NFR-3;
AD-13): the Labs tab holds one pane per Agent, an ended session keeps its pane with
`session ended <reason> at <time>`, a destroyed Lab closes its panes, an old first-seen meter reading
adds $0 while a new session counts in full, and every status line names the Role, the model, the effort
and the running subagent count.

**Status**: **NOT RUN** — drivable on `factory-lab` once this branch is deployed to the runtime, not
scheduled. No block below has run, so the live status-line input of Claude Code 2.1.308 is unmeasured
(Q2) and the case records it as evidence.

**Host / environment**: the VM `factory-lab`, its installed scratch product
`/Users/admin/uat/celestia-factory-test`, its Factory home and the `celestia` CLI shim. The host is not
the test bed.

**Harness gate**: Control PARTIAL — the agent drives `celestia`, `tmux` and file reads; the Lab Agents'
model turns are the court's. Observation FULL — pane lists, pane captures, `sessions.jsonl` records,
`meter/` files and `budget.json` are read back; the product's own summary is never the observation.
The gate is unmeasured until the case runs.

**Priority**: Critical.

**Design ref**: `epics.md:2374-2401`; CAP-7 (`SPEC.md:102-118`); D7, D8, D9, D19; FR-45, NFR-3; AD-13;
`designs/04-egress-api/tmux.md:9,17-18`; `designs/05-claude-code-integration/status-line.md:11-13`;
`reliability-decisions.md` RD-3, RD-5.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export PRODUCT="${PRODUCT:-/Users/admin/uat/celestia-factory-test}"
export CELESTIA="${CELESTIA:-$FACTORY_HOME/bin/celestia}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export HARNESS="$PROJECT_ROOT/tests/uat/harness"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The deployed runtime is this branch:
  `grep -c "print_pane_end" "$FACTORY_HOME/runtime/$(jq -r .sha "$FACTORY_HOME/registry/runtime.json")/celestia/shared/api/impl/tmux_cli_api.py"`
  prints `1`  
- [ ] No Agent runs before the case: `"$CELESTIA" stop` answers `Stopped.` and
  `tmux -L celestia list-panes -a -F '#{pane_id}'` prints nothing  
- [ ] The Factory runs one court: `"$CELESTIA" start "$PRODUCT"` exits 0 and `"$CELESTIA" status`
  answers `running`  
- [ ] `factory.toml` sets a budget line high enough for the day, and today's `budget.json` is absent or
  its `day` differs from today's local date  

---

### Scenario 1: the first Lab Agent replaces the placeholder pane

**Priority**: Critical
**Design Ref**: `epics.md:2382-2385`; CAP-7; D7; `tmux.md:9`

**Given** `celestia open` made the Labs tab's placeholder in the CLI process and no Lab Agent runs  
```bash
export PROJECT_ROOT FACTORY_HOME CELESTIA RUN_DIR
"$CELESTIA" open > "$RUN_DIR/evidence/tc-9701-s1-open.txt" 2>&1
tmux -L celestia list-windows -t factory -F '#{window_name} #{window_id}' \
  > "$RUN_DIR/evidence/tc-9701-s1-windows.txt" 2>&1
tmux -L celestia list-panes -s -t factory -F '#{window_id} #{pane_id} #{@celestia-placeholder}' \
  > "$RUN_DIR/evidence/tc-9701-s1-panes-before.txt" 2>&1
grep -c ' 1$' "$RUN_DIR/evidence/tc-9701-s1-panes-before.txt" \
  > "$RUN_DIR/evidence/tc-9701-s1-placeholders-before.txt"
```  
**When** the first Lab Agent of the run launches (`lab-create` or its first Story claim)  
**Then** the placeholder pane the CLI made is gone: no pane carries the option  
(verify:
`tmux -L celestia list-panes -s -t factory -F '#{pane_id} #{@celestia-placeholder}' | grep -c ' 1$'` prints
`0`, and `cat "$RUN_DIR/evidence/tc-9701-s1-placeholders-before.txt"` printed `1`)  

**And** the Labs tab holds one pane per Agent and no extra pane  
(verify: count the panes whose window is the `Labs` window and compare it with the number of live
`lab-*-*` entries in `"$FACTORY_HOME/registry/sessions.json"`; the counts are equal)  

---

### Scenario 2: an ended session keeps its pane with the end line

**Priority**: Critical
**Design Ref**: `epics.md:2387-2388`; RD-5; `tmux.md:17`; G3

**Given** a Lab's Dev session is registered, then ends `story-end` while the Factory and its tab run  
```bash
export FACTORY_HOME RUN_DIR
export HARNESS="${HARNESS:?export HARNESS to tests/uat/harness}"
LOG="$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl"
"$HARNESS/wait_until.sh" 900 5 -- jq -e '.sessions[] | select(.agent_id == "lab-1-dev")' \
  "$FACTORY_HOME/registry/sessions.json"
jq -r '.sessions[] | select(.agent_id == "lab-1-dev") | .window_id' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-9701-s2-pane.txt"
"$HARNESS/wait_until.sh" 900 5 -- grep -q '"end_reason":"story-end"' "$LOG"
grep '"end_reason":"story-end"' "$LOG" | tail -1 > "$RUN_DIR/evidence/tc-9701-s2-end.json"
tmux -L celestia list-panes -s -t factory -F '#{pane_id}' > "$RUN_DIR/evidence/tc-9701-s2-panes.txt"
```  
> The pane id is the one the Dev session's registry entry held before it ended; it is saved before the
> end record exists and checked again after.

**When** the session's pane is read after its `session.ended` record exists  
**Then** the pane still exists (it is not a dead-pane "Pane is dead" line only)  
(verify: the pane id from the end record is in `"$RUN_DIR/evidence/tc-9701-s2-panes.txt"`)  

**And** its last line is `session ended <reason> at <time>`, the time from the record  
(verify:
`tmux -L celestia capture-pane -p -t "<pane>" -S -1 > "$RUN_DIR/evidence/tc-9701-s2-tail.txt"` prints
`session ended story-end at <ISO-8601 UTC>`, matching the record's `time` to the second)  

**And** the pane is kept, so the tab still shows the session's scrollback above the line  
(verify: `tmux -L celestia capture-pane -p -t "<pane>" -S -40 | wc -l` prints more than `1`)  

---

### Scenario 3: a destroyed Lab closes its panes

**Priority**: Critical
**Design Ref**: `epics.md:2390-2391`; RD-5; `tmux.md:18`

**Given** a Lab whose Story ended and whose App Validator is the last live session  
```bash
export PROJECT_ROOT FACTORY_HOME RUN_DIR
export HARNESS="$PROJECT_ROOT/tests/uat/harness"
. "$HARNESS/env.sh"
cat "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl" \
  | jq -r 'select(.kind == "session.started") | .session_id' | sort -u \
  > "$RUN_DIR/evidence/tc-9701-s3-lab-sessions.txt"
tmux -L celestia list-panes -s -t factory -F '#{pane_id} #{@celestia-session}' \
  > "$RUN_DIR/evidence/tc-9701-s3-panes-before.txt" 2>&1
grep -F -f "$RUN_DIR/evidence/tc-9701-s3-lab-sessions.txt" \
  "$RUN_DIR/evidence/tc-9701-s3-panes-before.txt" \
  > "$RUN_DIR/evidence/tc-9701-s3-lab-panes-before.txt" || true
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-9701-s3-destroy.json" 2>&1
{"request_id": "delivery-manager:request:lab-destroy:lab-1:tc9701", "action": "lab-destroy", "lab_id": "lab-1"}
JSON
"$HARNESS/wait_until.sh" 300 5 -- grep -q '"end_reason":"lab-destroyed"' \
  "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl"
# The record lands before the pane sweep, so wait on the panes themselves, not the record.
"$HARNESS/wait_until.sh" 120 2 -- sh -c \
  "! tmux -L celestia list-panes -s -t factory -F '#{pane_id} #{@celestia-session}' \
   | grep -F -f '$RUN_DIR/evidence/tc-9701-s3-lab-sessions.txt' >/dev/null"
tmux -L celestia list-panes -s -t factory -F '#{pane_id} #{@celestia-session}' \
  > "$RUN_DIR/evidence/tc-9701-s3-panes-after.txt" 2>&1
grep -F -f "$RUN_DIR/evidence/tc-9701-s3-lab-sessions.txt" \
  "$RUN_DIR/evidence/tc-9701-s3-panes-after.txt" \
  > "$RUN_DIR/evidence/tc-9701-s3-lab-panes-after.txt" || true
```  
**When** the Lab's ended record carries `lab-destroyed`  
**Then** every pane whose session option names one of the Lab's Agents is closed, the ended Dev's pane included  
(verify: `test -s "$RUN_DIR/evidence/tc-9701-s3-lab-panes-before.txt"` succeeds,
`test ! -s "$RUN_DIR/evidence/tc-9701-s3-lab-panes-after.txt"` succeeds, and the Validator's record
holds `"end_reason":"lab-destroyed"`)  

---

### Scenario 4: an old first-seen reading adds $0 and the status line names the Role

**Priority**: Critical
**Design Ref**: `epics.md:2393-2401`; CAP-7; AD-13; RD-3, RD-5; D19; `status-line.md:11-13`

**Given** one meter file from yesterday for a session the runner never saw, and one ended session today  
whose reading is stable  
```bash
export FACTORY_HOME RUN_DIR
OLD="8b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
DEV="$(cat "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl" \
  | jq -r 'select(.kind == "session.started") | .session_id' | tail -1)"
cp "$FACTORY_HOME/gate/state/.factory/budget.json" "$RUN_DIR/evidence/tc-9701-s4-budget-before.json"
mkdir -p "$FACTORY_HOME/meter"
python3 - "$FACTORY_HOME/meter" "$OLD" > "$RUN_DIR/evidence/tc-9701-s4-old-reading.json" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
meter, session = sys.argv[1], sys.argv[2]
written = (datetime.now(UTC) - timedelta(days=1)).isoformat(timespec="seconds").replace("+00:00", "Z")
document = {"session_id": session, "cost_usd": 104.83, "written_at": written}
open(f"{meter}/{session}.json", "w", encoding="utf-8").write(json.dumps(document))
print(json.dumps(document))
PY
python3 - "$FACTORY_HOME/gate/state/.factory" "$OLD" <<'PY'
import json, sys
from datetime import UTC, datetime
root, session = sys.argv[1], sys.argv[2]
path = f"{root}/agents/operations-director/sessions.jsonl"
import os
os.makedirs(os.path.dirname(path), exist_ok=True)
line = {"id": "0198c0de-0000-7000-8000-000000000002", "time": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "agent": "runner", "kind": "session.started", "request_id": f"runner:session:{session}:start",
        "agent_id": "operations-director", "session_id": session, "display_name": "Asmoday", "model": "claude-sonnet-5-5",
        "effort": "high", "transcript": "/nonexistent"}
open(path, "a", encoding="utf-8").write(json.dumps(line) + "\n")
PY
"$HARNESS/wait_until.sh" 120 5 -- jq -e '.by_role["operations-director"] == 0' \
  "$FACTORY_HOME/gate/state/.factory/budget.json" >/dev/null
cp "$FACTORY_HOME/registry/meter.json" "$RUN_DIR/evidence/tc-9701-s4-meter.json"
cp "$FACTORY_HOME/gate/state/.factory/budget.json" "$RUN_DIR/evidence/tc-9701-s4-budget-after.json"
sleep 5
cp "$FACTORY_HOME/gate/state/.factory/budget.json" "$RUN_DIR/evidence/tc-9701-s4-budget-later.json"
```  
**When** the meter pass reads the old reading  
**Then** the old reading's baseline is the reading itself, so it adds $0  
(verify: `jq --arg id "$OLD" '.sessions[$id] | .cost_usd == .baseline_usd' "$RUN_DIR/evidence/tc-9701-s4-meter.json"`
prints `true`)  

**And** the day total moved by less than one dollar after the seed, not by $104.83  
(verify: `jq -r '.spent_usd' after` minus `before` is below `1`, and the five-second-later copy equals
the after copy)  

**And** the ended session's whole cost is in today's total and in `dev`  
(verify: `jq '.spent_usd' "$RUN_DIR/evidence/tc-9701-s4-budget-after.json"` is at least the Dev
session's `cost_usd` from `"$FACTORY_HOME/meter/$DEV.json"`, and `jq '.by_role.dev'` is at least that
cost; `by_role.dev` is not absent)  

**And** the old session's Role is `operations-director`, from its `sessions.jsonl` line, and its spend is 0  
(verify: `jq -r '.by_role["operations-director"]' "$RUN_DIR/evidence/tc-9701-s4-budget-after.json"`
prints `0`; the key is present, so `dev` from the earlier Lab cannot satisfy it)  

**And** a live Factory Agent pane's status line reads  
`<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>`, with `0 sub`
shown when the session runs none  
(verify: `tmux -L celestia capture-pane -p -t "<live Factory Agent pane>" -S -2 | tail -1` matches that shape,
holds `Dev Agent`, `claude-sonnet-5-5 high`, `0 sub` or `N sub`, `$`, `ctx` and `5h`; copy the line and
the session's `meter/<id>.json` as evidence)  

---

## Cleanup

- [ ] Remove the seeded old reading and its `sessions.jsonl` line:
  `rm -f "$FACTORY_HOME/meter/8b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e.json"` and remove the
  `8b2c3d4e-…` line from `agents/operations-director/sessions.jsonl`  
- [ ] Leave the destroyed Lab's folder as the case found it after `lab-destroy`  
- [ ] Keep the run's evidence folder.  
- [ ] Stop the VM with `tart-box stop`, then write the result after `tart-box status` says it is off.  
