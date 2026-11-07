# TC-7.3-01: The first loop of a day writes one `daily-review` item and wakes the Operations Director

Proves Story 7.3 acceptance criterion 1 (`epics.md:1844-1845`, FR-23): the first `loop` of a local day
appends one `inbox.item` of `item: daily-review` to the Operations Director's inbox, keyed
`runner:daily-review:<YYYY-MM-DD>`, whose `ref` is the Factory Wiki folder `wiki` and whose summary names
the day and the page `reports/<date>.md`; it then wakes the Operations Director once. Later loops of the
same day write no second item and ring no second bell.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the real
`runner_app.py`, whose `loop` runs `knowledge.daily-review`. One `sleep` process is registered as an idle
`operations-director` session, so a wake can ring the doorbell. No real GitHub, keychain, product repo,
Claude Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner and its real `loop` timer. Observation
YES — it reads the Operations Director's inbox log and the doorbell file, never the product's own report.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-7.3-01: one item, one wake, and a second loop that writes nothing

**Priority**: Critical
**Design Ref**: `02-factory-records/inbox.item.md` (`item: daily-review`); `01-project-structure/modules.md`
(`loop`, `WakeAgentCommand`); `shared/domain/rules/daily_review.py`; `shared/domain/rules/inbox.py`
`notice`; `epics.md:1844-1845`; D10, AD-12

**Given** a fresh harness home, its first loop's item removed, and an idle Operations Director session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7301-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7301-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
# The harness's own first loop may already have written the day's item. Stop the runner, drop that one
# line, journal the file, then register the session and restart: the next loop is the day's first with no
# item, which is the fact this case proves.
pgrep -fl "runner_app.py --home /tmp/cfuat-37" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 2
mkdir -p "$FACTORY/agents/operations-director"
python3 - "$FACTORY/agents/operations-director/inbox.jsonl" <<'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
kept = [line for line in path.read_text().splitlines() if '"item":"daily-review"' not in line] if path.exists() else []
path.write_text("\n".join(kept) + ("\n" if kept else ""))
print("kept", len(kept))
PY
grep -qx "agents/operations-director/inbox.jsonl" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "agents/operations-director/inbox.jsonl" >> "$FACTORY_HOME/registry/write-journal.txt"
sleep 3600 & OD_PID=$!
printf '%s\n' "$OD_PID" > "$RUN_DIR/evidence/tc-7301-od-pid.txt"
SESSION_PID=$OD_PID python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7301-od-session.txt" 2>&1
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7301-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7301-harness-2.txt" "$RUN_DIR/evidence/tc-7301-od-session.txt"
```  
**Then** the day's inbox holds no `daily-review` item at the restart (verify: `grep -c '"item":"daily-review"' "$FACTORY/agents/operations-director/inbox.jsonl"` prints `0`)  
**And** the Operations Director is registered from a live shell (verify: `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7301-od-session.txt"` prints `1`)  
**And** the runner restarted and warmed (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7301-harness-2.txt"` prints `3`)  

**When** the loop runs on that day  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
# One loop is 60 s; 180 s is the budget.
for _ in $(seq 1 36); do
  test -f "$FACTORY/agents/operations-director/inbox.jsonl" &&
    grep -q '"item":"daily-review"' "$FACTORY/agents/operations-director/inbox.jsonl" && break
  sleep 5
done
cp "$FACTORY/agents/operations-director/inbox.jsonl" "$RUN_DIR/evidence/tc-7301-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/operations-director.bell" "$RUN_DIR/evidence/tc-7301-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-7301-facts.txt" <<'PY'
import datetime, json, pathlib, sys
evidence = pathlib.Path(sys.argv[1])
today = datetime.date.today().isoformat()
rows = [json.loads(line) for line in (evidence / "tc-7301-inbox.jsonl").read_text().splitlines()]
items = [row for row in rows if row["kind"] == "inbox.item" and row.get("item") == "daily-review"]
bell = evidence / "tc-7301-bell.txt"
wakes = []
if bell.exists():
    wakes = [line for line in bell.read_text().splitlines() if line.startswith("[factory-wake id=")]
print("items", len(items))
print("key", items[0]["request_id"] if items else "absent")
print("key-ok", bool(items) and items[0]["request_id"] == f"runner:daily-review:{today}")
print("to-ok", bool(items) and items[0]["to"] == "operations-director")
print("ref-ok", bool(items) and items[0]["ref"] == "wiki")
print("summary", items[0]["summary"] if items else "absent")
print("summary-ok", bool(items) and f"reports/{today}.md" in items[0]["summary"] and today in items[0]["summary"])
print("wake-rung", bool(wakes))
PY
cat "$RUN_DIR/evidence/tc-7301-facts.txt"
```  
**Then** the Operations Director holds exactly one `daily-review` item (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-7301-facts.txt"` prints `1`)  
**And** its key is the day's own (verify: `grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` prints `1`, and `grep -c "^key runner:daily-review:$(date +%F)$" "$RUN_DIR/evidence/tc-7301-facts.txt"` prints `1`)  
**And** it is addressed to the Operations Director and points at the Factory Wiki folder (verify: `grep -c '^to-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` prints `1` and `grep -c '^ref-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` prints `1`)  
**And** its summary names the day and `reports/<date>.md` (verify: `grep -c '^summary-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` prints `1`)  
**And** the runner rang the Operations Director's doorbell while the item waited (verify: `grep -c '^wake-rung True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` prints `1`)  

**When** two more loops run on the same day  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
BELL="$FACTORY_HOME/registry/doorbell/operations-director.bell"
cp "$BELL" "$RUN_DIR/evidence/tc-7301-bell-before.txt" 2>/dev/null || : > "$RUN_DIR/evidence/tc-7301-bell-before.txt"
sleep 130
cp "$FACTORY/agents/operations-director/inbox.jsonl" "$RUN_DIR/evidence/tc-7301-inbox-2.jsonl"
cp "$BELL" "$RUN_DIR/evidence/tc-7301-bell-after.txt" 2>/dev/null || : > "$RUN_DIR/evidence/tc-7301-bell-after.txt"
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-7301-facts-2.txt" <<'PY'
import json, pathlib, sys
evidence = pathlib.Path(sys.argv[1])
def keys(name):
    rows = [json.loads(line) for line in (evidence / name).read_text().splitlines()]
    return [row["request_id"] for row in rows if row["kind"] == "inbox.item" and row.get("item") == "daily-review"]
def rings(name):
    # One line per rung that landed; the file is the bell the Operations Director's hook reads.
    path = evidence / name
    return sum(1 for line in path.read_text().splitlines() if line.startswith("[factory-wake id="))
first, second = keys("tc-7301-inbox.jsonl"), keys("tc-7301-inbox-2.jsonl")
before, after = rings("tc-7301-bell-before.txt"), rings("tc-7301-bell-after.txt")
print("items", len(second))
print("same", first == second)
print("bell-before", before)
print("bell-after", after)
print("bell-still", before == after)
PY
cat "$RUN_DIR/evidence/tc-7301-facts-2.txt"
```  
**Then** the same day still holds one `daily-review` item (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` prints `1`)  
**And** it is the same record, so no second item (verify: `grep -c '^same True$' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` prints `1`)  
**And** the first notice had rung the bell, so the count below is a real one (verify: `grep -c '^bell-before [1-9]' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` prints `1`)  
**And** the two later loops rang no second bell (verify: `grep -c '^bell-still True$' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` prints `1`, and `grep -c '^bell-after [1-9]' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(cat "$RUN_DIR/evidence/tc-7301-od-pid.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
