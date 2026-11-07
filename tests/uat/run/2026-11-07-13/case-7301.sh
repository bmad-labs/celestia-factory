#!/bin/bash
# Generated from TC-7.3-01-the-first-loop-of-a-day-writes-one-daily-review-item.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-13
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

snap() {
  local tag="$1"
  local dir="$RUN_DIR/evidence/$tag"
  mkdir -p "$dir/factory-wiki" "$dir/agents" "$dir/channels" "$dir/doorbell" "$dir/registry"
  cp -R "$FACTORY/wiki/." "$dir/factory-wiki/" 2>/dev/null
  cp "$FACTORY"/agents/*/inbox.jsonl "$dir/agents/" 2>/dev/null
  cp "$FACTORY/escalations.jsonl" "$dir/escalations.jsonl" 2>/dev/null
  cp -R "$FACTORY/channels/." "$dir/channels/" 2>/dev/null
  cp "$FACTORY_HOME"/registry/doorbell/*.bell "$dir/doorbell/" 2>/dev/null
  cp "$UAT_GH_LOG" "$dir/gh-calls.jsonl" 2>/dev/null
  cp "$FACTORY_HOME/registry/sessions.json" "$dir/registry/sessions.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/write-journal.txt" "$dir/registry/write-journal.txt" 2>/dev/null
  echo "snap $tag"
}

echo '===== block 1 (case line 37) ====='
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
echo "--- verify case line 66: Then** the day's inbox holds no daily-review item at the r"
_out=$( grep -c '"item":"daily-review"' "$FACTORY/agents/operations-director/inbox.jsonl" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 66 PASS expected=0"; else echo "VERIFY 66 FAIL expected=0 observed=$_out rc=$_rc"; fi

echo "--- verify case line 67: And** the Operations Director is registered from a live shel"
_out=$( grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7301-od-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 67 PASS expected=1"; else echo "VERIFY 67 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 68: And** the runner restarted and warmed"
_out=$( grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7301-harness-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "3" ]; then echo "VERIFY 68 PASS expected=3"; else echo "VERIFY 68 FAIL expected=3 observed=$_out rc=$_rc"; fi
snap 7301-after-1

echo '===== block 2 (case line 72) ====='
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
echo "--- verify case line 104: Then** the Operations Director holds exactly one daily-revi"
_out=$( grep -c '^items 1$' "$RUN_DIR/evidence/tc-7301-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 104 PASS expected=1"; else echo "VERIFY 104 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 105: And** its key is the day's own"
_out=$( grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 105 PASS expected=1"; else echo "VERIFY 105 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 105: And** its key is the day's own"
_out=$( grep -c "^key runner:daily-review:$(date +%F)$" "$RUN_DIR/evidence/tc-7301-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 105 PASS expected=1"; else echo "VERIFY 105 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 106: And** it is addressed to the Operations Director and points "
_out=$( grep -c '^to-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 106 PASS expected=1"; else echo "VERIFY 106 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 106: And** it is addressed to the Operations Director and points "
_out=$( grep -c '^ref-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 106 PASS expected=1"; else echo "VERIFY 106 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 107: And** its summary names the day and reports/<date>.md"
_out=$( grep -c '^summary-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 107 PASS expected=1"; else echo "VERIFY 107 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 108: And** the runner rang the Operations Director's doorbell whi"
_out=$( grep -c '^wake-rung True$' "$RUN_DIR/evidence/tc-7301-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 108 PASS expected=1"; else echo "VERIFY 108 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7301-after-2

echo '===== block 3 (case line 112) ====='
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
echo "--- verify case line 140: Then** the same day still holds one daily-review item"
_out=$( grep -c '^items 1$' "$RUN_DIR/evidence/tc-7301-facts-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 140 PASS expected=1"; else echo "VERIFY 140 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 141: And** it is the same record, so no second item"
_out=$( grep -c '^same True$' "$RUN_DIR/evidence/tc-7301-facts-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 141 PASS expected=1"; else echo "VERIFY 141 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 142: And** the first notice had rung the bell, so the count below"
_out=$( grep -c '^bell-before [1-9]' "$RUN_DIR/evidence/tc-7301-facts-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 142 PASS expected=1"; else echo "VERIFY 142 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 143: And** the two later loops rang no second bell"
_out=$( grep -c '^bell-still True$' "$RUN_DIR/evidence/tc-7301-facts-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 143 PASS expected=1"; else echo "VERIFY 143 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 143: And** the two later loops rang no second bell"
_out=$( grep -c '^bell-after [1-9]' "$RUN_DIR/evidence/tc-7301-facts-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 143 PASS expected=1"; else echo "VERIFY 143 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7301-after-3

echo '===== block 4 (case line 147) ====='
export RUN_DIR
kill "$(cat "$RUN_DIR/evidence/tc-7301-od-pid.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
