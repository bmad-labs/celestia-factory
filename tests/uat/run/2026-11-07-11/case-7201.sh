#!/bin/bash
# Generated from TC-7.2-01-the-librarian-folds-a-proposal-into-the-factory-wiki.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-11
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

snap() {
  local tag="$1"
  local dir="$RUN_DIR/evidence/$tag"
  mkdir -p "$dir/factory-wiki" "$dir/lab-1-wiki" "$dir/agents" "$dir/registry" "$dir/proposals"
  cp -R "$FACTORY/wiki/." "$dir/factory-wiki/" 2>/dev/null
  cp -R "$FACTORY/labs/lab-1/wiki/." "$dir/lab-1-wiki/" 2>/dev/null
  cp -R "$FACTORY/wiki-proposals/." "$dir/proposals/" 2>/dev/null
  cp "$FACTORY/agents/operations-director/inbox.jsonl" "$dir/agents/operations-director-inbox.jsonl" 2>/dev/null
  cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$dir/agents/delivery-manager-inbox.jsonl" 2>/dev/null
  cp "$FACTORY/labs/lab-1/agents/lab-1-dev/inbox.jsonl" "$dir/agents/lab-1-dev-inbox.jsonl" 2>/dev/null
  cp "$FACTORY_HOME/registry/wiki-lint.json" "$dir/registry/wiki-lint.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/write-journal.txt" "$dir/registry/write-journal.txt" 2>/dev/null
  cp "$FACTORY_HOME/registry/sessions.json" "$dir/registry/sessions.json" 2>/dev/null
  echo "snap $tag"
}

echo '===== block 1 (case line 32) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7201-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7201-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
cat > "$RUN_DIR/evidence/tc-7201-proposal-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki-propose:test-users", "slug": "test-users", "topic": "test users",
 "text": "Use one seed user for the App Validator and the e2e tests."}
JSON
# Each call runs inside the long-lived subshell whose pid `write-session.py` registers: the runner binds
# the caller by its process tree, so one shell per Role (AD-2). A shared pid would let the last
# registered Role answer every call.
(
  while [ ! -e "$RUN_DIR/evidence/tc-7201-dev-go" ]; do sleep 1; done
  celestia wiki propose < "$RUN_DIR/evidence/tc-7201-proposal-request.json" \
    > "$RUN_DIR/evidence/tc-7201-proposal.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7201-od-go" ]; do sleep 1; done
  celestia records tail --record wiki-proposals --n 200 \
    > "$RUN_DIR/evidence/tc-7201-proposals-tail.json" 2>&1
  PROPOSAL=$(awk '$1 == "proposal" {print $2}' "$RUN_DIR/evidence/tc-7201-proposal-id.txt")
  celestia wiki write < "$RUN_DIR/evidence/tc-7201-write-request.json" \
    > "$RUN_DIR/evidence/tc-7201-write.json" 2>&1
  while [ ! -e "$RUN_DIR/evidence/tc-7201-retry-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7201-write-request.json" \
    > "$RUN_DIR/evidence/tc-7201-write-2.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7201-dev-session.txt" 2>&1
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7201-od-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DEV" "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7201-standins.txt"
: > "$RUN_DIR/evidence/tc-7201-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7201-proposal.json" && break
  sleep 1
done
python3 - "$RUN_DIR/evidence/tc-7201-proposal.json" > "$RUN_DIR/evidence/tc-7201-proposal-id.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1]))
print("proposal", answer["data"]["record_id"])
print("path", answer["data"]["proposal_path"])
PY
cat "$RUN_DIR/evidence/tc-7201-proposal-id.txt"
PROPOSAL=$(awk '$1 == "proposal" {print $2}' "$RUN_DIR/evidence/tc-7201-proposal-id.txt")
cat > "$RUN_DIR/evidence/tc-7201-write-request.json" <<JSON
{"request_id": "operations-director:wiki:testing-test-users", "wiki": "factory",
 "page": "testing/test-users.md",
 "text": "# Test users\n\nUse one seed user for the App Validator and the e2e tests.",
 "log_line": "testing/test-users: new page from proposal test-users",
 "closes": ["$PROPOSAL"]}
JSON
: > "$RUN_DIR/evidence/tc-7201-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7201-write.json" && break
  sleep 1
done
python3 - "$RUN_DIR/evidence/tc-7201-proposals-tail.json" > "$RUN_DIR/evidence/tc-7201-open.txt" <<'PY'
import json, sys
records = json.load(open(sys.argv[1]))["data"]["records"]
closed = {row.get("proposal_id") for row in records if row["kind"] == "wiki.proposal-closed"}
open_ones = [row for row in records if row["kind"] == "wiki.proposed" and row["id"] not in closed]
print("open", len(open_ones))
PY
python3 - "$FACTORY" "$PROPOSAL" > "$RUN_DIR/evidence/tc-7201-wiki.txt" <<'PY'
import json, pathlib, sys
factory, proposal = pathlib.Path(sys.argv[1]), sys.argv[2]
page = (factory / "wiki/testing/test-users.md").read_text()
index = (factory / "wiki/index.md").read_text()
log = (factory / "wiki/log.md").read_text()
rows = [json.loads(line) for line in (factory / "wiki-proposals/index.jsonl").read_text().splitlines()]
closes = [row for row in rows if row["kind"] == "wiki.proposal-closed"]
print("page", page.splitlines()[0])
print("listed", "- [testing/test-users.md](testing/test-users.md)" in index)
print("log_lines", len(log.splitlines()))
print("closes", len(closes))
if closes:
    row = closes[0]
    print("result", row["result"], row["page"])
    print("key", row["request_id"] == f"operations-director:wiki-close:{proposal}")
PY
cat "$RUN_DIR/evidence/tc-7201-open.txt" "$RUN_DIR/evidence/tc-7201-wiki.txt"
echo "--- verify case line 120: Then** the runner answered and the deploy finished"
_out=$( grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7201-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 120 PASS expected=1"; else echo "VERIFY 120 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 120: Then** the runner answered and the deploy finished"
_out=$( grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7201-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 120 PASS expected=1"; else echo "VERIFY 120 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 121: And** each Role is registered from its own shell"
_out=$( grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7201-dev-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 121 PASS expected=1"; else echo "VERIFY 121 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 121: And** each Role is registered from its own shell"
_out=$( grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7201-od-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 121 PASS expected=1"; else echo "VERIFY 121 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 122: And** both stand-ins are live pids"
_out=$( kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7201-standins.txt")"; echo $? 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 122 PASS expected=0"; else echo "VERIFY 122 FAIL expected=0 observed=$_out rc=$_rc"; fi

echo "--- verify case line 123: And** the Dev Agent's proposal landed ok with its record i"
_out=$( grep -c '^proposal ' "$RUN_DIR/evidence/tc-7201-proposal-id.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 123 PASS expected=1"; else echo "VERIFY 123 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 123: And** the Dev Agent's proposal landed ok with its record i"
_out=$( grep -c '^path wiki-proposals/test-users.md$' "$RUN_DIR/evidence/tc-7201-proposal-id.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 123 PASS expected=1"; else echo "VERIFY 123 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 124: And** the proposal log holds one open proposal before the fo"
_out=$( grep -c '^open 1$' "$RUN_DIR/evidence/tc-7201-open.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 124 PASS expected=1"; else echo "VERIFY 124 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 125: And** the fold answered ok with the page path"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7201-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 125 PASS expected=1"; else echo "VERIFY 125 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 125: And** the fold answered ok with the page path"
_out=$( grep -c '"path": "wiki/testing/test-users.md"' "$RUN_DIR/evidence/tc-7201-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 125 PASS expected=1"; else echo "VERIFY 125 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 126: And** the page holds the learned text, index.md lists it, "
_out=$( grep -c '^page # Test users$' "$RUN_DIR/evidence/tc-7201-wiki.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 126 PASS expected=1"; else echo "VERIFY 126 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 126: And** the page holds the learned text, index.md lists it, "
_out=$( grep -c '^listed True$' "$RUN_DIR/evidence/tc-7201-wiki.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 126 PASS expected=1"; else echo "VERIFY 126 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 126: And** the page holds the learned text, index.md lists it, "
_out=$( grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7201-wiki.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 126 PASS expected=1"; else echo "VERIFY 126 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 127: And** one wiki.proposal-closed names the proposal with me"
_out=$( grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7201-wiki.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 127 PASS expected=1"; else echo "VERIFY 127 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 127: And** one wiki.proposal-closed names the proposal with me"
_out=$( grep -c '^result merged testing/test-users.md$' "$RUN_DIR/evidence/tc-7201-wiki.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 127 PASS expected=1"; else echo "VERIFY 127 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 127: And** one wiki.proposal-closed names the proposal with me"
_out=$( grep -c '^key True$' "$RUN_DIR/evidence/tc-7201-wiki.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 127 PASS expected=1"; else echo "VERIFY 127 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7201-after-1

echo '===== block 2 (case line 131) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7201-retry-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7201-write-2.json" && break
  sleep 1
done
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7201-retry.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in (factory / "wiki-proposals/index.jsonl").read_text().splitlines()]
print("closes", len([row for row in rows if row["kind"] == "wiki.proposal-closed"]))
print("log_lines", len((factory / "wiki/log.md").read_text().splitlines()))
print("archive", (factory / "wiki/archive").exists())
PY
cat "$RUN_DIR/evidence/tc-7201-write-2.json" "$RUN_DIR/evidence/tc-7201-retry.txt"
echo "--- verify case line 149: Then** the retry still answered ok"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7201-write-2.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 149 PASS expected=1"; else echo "VERIFY 149 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 150: And** the proposal still has exactly one close record"
_out=$( grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7201-retry.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 150 PASS expected=1"; else echo "VERIFY 150 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 151: And** the retry added no log line and no archive copy"
_out=$( grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7201-retry.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 151 PASS expected=1"; else echo "VERIFY 151 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 151: And** the retry added no log line and no archive copy"
_out=$( grep -c '^archive False$' "$RUN_DIR/evidence/tc-7201-retry.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 151 PASS expected=1"; else echo "VERIFY 151 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7201-after-2

echo '===== block 3 (case line 155) ====='
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7201-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7201-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
