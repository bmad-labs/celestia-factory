# TC-9.9-01: Small failures speak once

Proves Story 9.9 (`epics.md:2424-2442`; CAP-9 `SPEC.md:127-133`; D13, D14, D15; FR-27; RD-2, RD-5): a
Plan PR that adds a Story writes no `depends_on changed from none` row, a missing board writes one
onboarding item, `stop` names every Agent it ended and why, and `hold --clear-draft` keeps the cleared
text in a record.

**Status**: **BLOCKED** — the case needs a live court with an approved plan, a real Plan PR merge and a
live Agent pane; no court was started for this Story. No block below has run.

**Host / environment**: the VM `factory-lab`, its installed scratch product
`/Users/admin/uat/celestia-factory-test`, its Factory home and the `celestia` CLI shim. The host is not
the test bed.

**Harness gate**: Control NONE for the court legs — the agent runs `celestia`, `git` and `tmux`, but a
live court and a real Plan merge are the missing harness; the same gap blocks scenario 2's mid-step stop
and scenario 3's idle Agent pane. Observation FULL once a court exists — each pass condition is a
record, a health key, a `control.status --json` field or a `git log` line, never the product's own
summary.

**Not in this case**: AC2 (one onboarding item for a missing board) points the guest's
`board_project_number` at a ProjectV2 that does not exist; it would change the court's board for the
whole run, so the unit tests in `test_sync_board_handler.py` prove it and no UAT scenario edits that
number.

**Priority**: Critical.

**Design ref**: `epics.md:2424-2442`; CAP-9 (`SPEC.md:127-133`); D13, D14, D15; FR-27; RD-2, RD-5;
`designs/03-ingress-api/rpc/control.hold.md`; `designs/02-factory-records/hold.draft-cleared.md`;
`designs/01-project-structure/modules.md:35,45`.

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

- [ ] The deployed runtime is this branch:
  `grep -c "def _ended_lines" "$FACTORY_HOME/runtime/$(jq -r .sha "$FACTORY_HOME/registry/runtime.json")/celestia/shared/transports/cli/runner_commands.py"`
  prints `1`  
- [ ] One court runs with an approved plan and a live Dev Agent:
  `"$CELESTIA" status --json` answers `running` with at least one working Agent  
- [ ] `registry/health.json` is readable and `health.jsonl` holds at least one earlier digest  

---

### Scenario 1: a new Story's first depends_on writes no dependency row

**Priority**: Critical
**Design Ref**: `epics.md:2432-2433`; D13

**Given** a court whose plan on `staging` holds the approved unit, Story `9-98` ordered before it, and
no Story `9-99`  
```bash
export CELESTIA RUN_DIR
"$CELESTIA" status --json > "$RUN_DIR/evidence/tc-9901-s1-status-before.json"
before=$(jq -r '.data.state' "$RUN_DIR/evidence/tc-9901-s1-status-before.json")
test "$before" = running
```  
**When** the PO merges a Plan PR that adds Story `9-99` with `depends_on: [9-98]`  
```bash
export FACTORY_HOME RUN_DIR
git -C "$FACTORY_HOME/runs/9-99" log --oneline -1 >/dev/null 2>&1 || true
# The court merges the PR through `celestia pr merge`; the evidence is the merge request id.
grep -h '"action":"merge"' "$FACTORY_HOME/requests.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/tc-9901-s1-merge.json"
```  
**Then** no health key names Story `9-99` and the newest digest holds no `dependency-changed` row for it  
```bash
export FACTORY_HOME RUN_DIR
jq -r '.[].key' "$FACTORY_HOME/registry/health.json" \
  > "$RUN_DIR/evidence/tc-9901-s1-health-keys.txt"
grep -c 'plan:depends-on:9-99:' "$RUN_DIR/evidence/tc-9901-s1-health-keys.txt" \
  > "$RUN_DIR/evidence/tc-9901-s1-rows.txt"
test "$(cat "$RUN_DIR/evidence/tc-9901-s1-rows.txt")" = 0
tail -1 "$FACTORY_HOME/health.jsonl" > "$RUN_DIR/evidence/tc-9901-s1-digest.json"
! jq -e '.["problems"][]? | select(.check == "dependency-changed" and .subject == "9-99")' \
  "$RUN_DIR/evidence/tc-9901-s1-digest.json"
```  

---

### Scenario 2: stop names each Agent it ended and why

**Priority**: Critical
**Design Ref**: `epics.md:2438-2439`; D15

**Given** a running court with one Agent mid-step  
```bash
export CELESTIA RUN_DIR
"$CELESTIA" status --json > "$RUN_DIR/evidence/tc-9901-s2-status-before.json"
```  
**When** the User runs `celestia stop` and its stderr is kept  
```bash
export CELESTIA RUN_DIR
"$CELESTIA" stop > "$RUN_DIR/evidence/tc-9901-s2-stop.log" 2>&1
echo "$?" > "$RUN_DIR/evidence/tc-9901-s2-stop.exit"
```  
**Then** the output names the ended Agent and its reason before `Stopped. No Agent runs.`  
```bash
export RUN_DIR
grep -E 'was ended \([a-z-]+\);' "$RUN_DIR/evidence/tc-9901-s2-stop.log" \
  > "$RUN_DIR/evidence/tc-9901-s2-lines.txt"
test -s "$RUN_DIR/evidence/tc-9901-s2-lines.txt"
ended_line=$(grep -n 'was ended (' "$RUN_DIR/evidence/tc-9901-s2-stop.log" | tail -1 | cut -d: -f1)
terminal_line=$(grep -n 'Stopped. No Agent runs.' "$RUN_DIR/evidence/tc-9901-s2-stop.log" | tail -1 | cut -d: -f1)
test "$ended_line" -lt "$terminal_line"
tail -1 "$RUN_DIR/evidence/tc-9901-s2-stop.log"
test "$(cat "$RUN_DIR/evidence/tc-9901-s2-stop.exit")" = 0
```  
**And** the shutdown record names the same Agent and reason  
```bash
export FACTORY_HOME RUN_DIR
jq -r '.sessions[] | [.agent_id, .end_reason, (.final_save_at != null)] | @tsv' \
  "$FACTORY_HOME/registry/stop.json" > "$RUN_DIR/evidence/tc-9901-s2-record.tsv"
cat "$RUN_DIR/evidence/tc-9901-s2-record.tsv"
```  

---

### Scenario 3: a cleared draft keeps its text in a record

**Priority**: Critical
**Design Ref**: `epics.md:2441-2442`; D14; RD-2

**Given** an idle Agent whose prompt line holds a destructive draft  
```bash
export CELESTIA FACTORY_HOME RUN_DIR
"$CELESTIA" status --json > "$RUN_DIR/evidence/tc-9901-s3-status.json"
agent=$(jq -r '.data.agents[] | select(.status == "idle") | .agent_id' \
  "$RUN_DIR/evidence/tc-9901-s3-status.json" | head -1)
session=$(jq -r --arg agent "$agent" \
  '.sessions[] | select(.agent_id == $agent) | .session_id' "$FACTORY_HOME/registry/sessions.json")
pane=$(tmux -L celestia list-panes -a -F '#{pane_id} #{@celestia-session}' \
  | awk -v id="$session" '$2 == id {print $1}')
tmux -L celestia send-keys -t "$pane" -l "delete the old plan branches and push --force"
tmux -L celestia capture-pane -p -t "$pane" > "$RUN_DIR/evidence/tc-9901-s3-before.txt"
```  
**When** the User runs `celestia hold <agent> --clear-draft`  
```bash
export CELESTIA RUN_DIR
"$CELESTIA" hold "$agent" --clear-draft > "$RUN_DIR/evidence/tc-9901-s3-hold.out"
echo "$?" > "$RUN_DIR/evidence/tc-9901-s3-hold.exit"
```  
**Then** one `hold.draft-cleared` line holds the text and the prompt line is empty  
```bash
export FACTORY_HOME RUN_DIR
log="$FACTORY_HOME/agents/$agent/inbox.jsonl"
jq -c 'select(.kind == "hold.draft-cleared")' "$log" \
  > "$RUN_DIR/evidence/tc-9901-s3-record.jsonl"
jq -e '.text == "delete the old plan branches and push --force"' \
  "$RUN_DIR/evidence/tc-9901-s3-record.jsonl"
tmux -L celestia capture-pane -p -t "$pane" > "$RUN_DIR/evidence/tc-9901-s3-after.txt"
! grep -q "delete the old plan branches" "$RUN_DIR/evidence/tc-9901-s3-after.txt"
test "$(cat "$RUN_DIR/evidence/tc-9901-s3-hold.exit")" = 0
```  

## Cleanup

- [ ] Resume the court with `celestia start <blueprint>` if the run stops it  
- [ ] Remove the typed draft and any second clear attempt from the Agent's prompt  
- [ ] Keep every file under `$RUN_DIR/evidence/`  
