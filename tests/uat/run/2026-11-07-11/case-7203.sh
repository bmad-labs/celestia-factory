#!/bin/bash
# Generated from TC-7.2-03-the-librarian-declines-a-lesson-with-no-evidence.md; blocks verbatim.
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
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7203-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7203-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PROPOSAL=0199a6f0-0720-7000-8000-000000000720
python3 - "$FACTORY" "$PROPOSAL" <<'PY'
import json, pathlib, sys
factory, proposal = pathlib.Path(sys.argv[1]), sys.argv[2]
(factory / "wiki-proposals").mkdir(parents=True, exist_ok=True)
(factory / "wiki-proposals/team-speed.md").write_text(
    "# Team speed\n\n## Lesson\n\nSmaller Stories merge faster.\n", encoding="utf-8")
record = {
    "id": proposal, "time": "2026-11-07T09:00:00Z", "agent": "lab-1-dev",
    "kind": "wiki.proposed", "request_id": "lab-1-dev:wiki-propose:team-speed",
    "proposal_path": "wiki-proposals/team-speed.md", "topic": "team speed",
}
(factory / "wiki-proposals/index.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
PY
echo "$PROPOSAL" > "$RUN_DIR/evidence/tc-7203-proposal-id.txt"
for path in wiki-proposals/index.jsonl wiki-proposals/team-speed.md; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The two seeded files and their journal lines are written before this restart, so the state commit does
# not read them as a stray change made behind the runner's back.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7203-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7203-harness-2.txt"
cat > "$RUN_DIR/evidence/tc-7203-decline-request.json" <<JSON
{"request_id": "operations-director:wiki-decline:team-speed",
 "proposal_id": "$PROPOSAL",
 "reason": "The lesson links no Decision Record, issue or merged PR, so it stands on nothing"}
JSON
cat > "$RUN_DIR/evidence/tc-7203-decline-again-request.json" <<JSON
{"request_id": "operations-director:wiki-decline:team-speed:2",
 "proposal_id": "$PROPOSAL",
 "reason": "Declined twice by mistake"}
JSON
cat > "$RUN_DIR/evidence/tc-7203-fold-request.json" <<JSON
{"request_id": "operations-director:wiki:testing-refused", "wiki": "factory",
 "page": "testing/refused.md", "text": "# Refused\n\nThis fold must not land.",
 "log_line": "testing/refused: a declined proposal cannot fold", "closes": ["$PROPOSAL"]}
JSON
# One long-lived subshell per Role: the runner binds the caller by its process tree, so a shared pid
# would let the last registered Role answer both calls (AD-2).
(
  while [ ! -e "$RUN_DIR/evidence/tc-7203-od-go" ]; do sleep 1; done
  celestia wiki decline < "$RUN_DIR/evidence/tc-7203-decline-request.json" \
    > "$RUN_DIR/evidence/tc-7203-decline.json" 2>&1
  while [ ! -e "$RUN_DIR/evidence/tc-7203-retry-go" ]; do sleep 1; done
  celestia wiki decline < "$RUN_DIR/evidence/tc-7203-decline-request.json" \
    > "$RUN_DIR/evidence/tc-7203-decline-retry.json" 2>&1
  celestia wiki decline < "$RUN_DIR/evidence/tc-7203-decline-again-request.json" \
    > "$RUN_DIR/evidence/tc-7203-decline-again.json" 2>&1
  celestia wiki write < "$RUN_DIR/evidence/tc-7203-fold-request.json" \
    > "$RUN_DIR/evidence/tc-7203-fold.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7203-dev-go" ]; do sleep 1; done
  celestia records tail --record wiki-proposals --n 200 \
    > "$RUN_DIR/evidence/tc-7203-tail.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7203-od-session.txt" 2>&1
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7203-dev-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_OD" "$STANDIN_DEV" > "$RUN_DIR/evidence/tc-7203-standins.txt"
cat "$RUN_DIR/evidence/tc-7203-od-session.txt" "$RUN_DIR/evidence/tc-7203-dev-session.txt"
echo "--- verify case line 105: Then** the runner restarted over the seeded home, and its wa"
_out=$( grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7203-harness-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "3" ]; then echo "VERIFY 105 PASS expected=3"; else echo "VERIFY 105 FAIL expected=3 observed=$_out rc=$_rc"; fi

echo "--- verify case line 106: And** the proposal record and its file are in place"
_out=$( test -s "$FACTORY/wiki-proposals/team-speed.md"; echo $? 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 106 PASS expected=0"; else echo "VERIFY 106 FAIL expected=0 observed=$_out rc=$_rc"; fi

echo "--- verify case line 107: And** each Role is registered from its own shell"
_out=$( grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7203-od-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 107 PASS expected=1"; else echo "VERIFY 107 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 107: And** each Role is registered from its own shell"
_out=$( grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7203-dev-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 107 PASS expected=1"; else echo "VERIFY 107 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 108: And** both stand-ins are live pids"
_out=$( kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7203-standins.txt")"; echo $? 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 108 PASS expected=0"; else echo "VERIFY 108 FAIL expected=0 observed=$_out rc=$_rc"; fi
snap 7203-after-1

echo '===== block 2 (case line 112) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PROPOSAL=$(cat "$RUN_DIR/evidence/tc-7203-proposal-id.txt")
: > "$RUN_DIR/evidence/tc-7203-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7203-decline.json" && break
  sleep 1
done
python3 - "$FACTORY" "$PROPOSAL" > "$RUN_DIR/evidence/tc-7203-closed.txt" <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in (pathlib.Path(sys.argv[1]) / "wiki-proposals/index.jsonl").read_text().splitlines()]
closes = [row for row in rows if row["kind"] == "wiki.proposal-closed"]
print("closes", len(closes))
if closes:
    row = closes[0]
    print("result", row["result"])
    print("reason", row["reason"])
    print("key", row["request_id"] == f"operations-director:wiki-close:{sys.argv[2]}")
PY
cat "$RUN_DIR/evidence/tc-7203-decline.json" "$RUN_DIR/evidence/tc-7203-closed.txt"
echo "--- verify case line 134: Then** the decline answered ok with its record id"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 134 PASS expected=1"; else echo "VERIFY 134 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 134: Then** the decline answered ok with its record id"
_out=$( grep -c '"record_id"' "$RUN_DIR/evidence/tc-7203-decline.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 134 PASS expected=1"; else echo "VERIFY 134 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 135: And** one wiki.proposal-closed names it, declined, with "
_out=$( grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-closed.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 135 PASS expected=1"; else echo "VERIFY 135 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 135: And** one wiki.proposal-closed names it, declined, with "
_out=$( grep -c '^result declined$' "$RUN_DIR/evidence/tc-7203-closed.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 135 PASS expected=1"; else echo "VERIFY 135 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 135: And** one wiki.proposal-closed names it, declined, with "
_out=$( grep -c '^reason The lesson links no Decision Record, issue or merged PR, so it stands on nothing$' "$RUN_DIR/evidence/tc-7203-closed.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 135 PASS expected=1"; else echo "VERIFY 135 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 136: And** its key is the derived <agent>:wiki-close:<proposal i"
_out=$( grep -c '^key True$' "$RUN_DIR/evidence/tc-7203-closed.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 136 PASS expected=1"; else echo "VERIFY 136 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7203-after-2

echo '===== block 3 (case line 140) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PROPOSAL=$(cat "$RUN_DIR/evidence/tc-7203-proposal-id.txt")
: > "$RUN_DIR/evidence/tc-7203-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7203-tail.json" && break
  sleep 1
done
python3 - "$RUN_DIR/evidence/tc-7203-tail.json" "$PROPOSAL" > "$RUN_DIR/evidence/tc-7203-read.txt" <<'PY'
import json, sys
rows = json.load(open(sys.argv[1]))["data"]["records"]
closed = [row for row in rows if row["kind"] == "wiki.proposal-closed" and row["proposal_id"] == sys.argv[2]]
print("closed", len(closed))
print("proposer_reads_reason", "stands on nothing" in closed[0]["reason"] if closed else False)
PY
: > "$RUN_DIR/evidence/tc-7203-retry-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7203-decline-retry.json" &&
    test -s "$RUN_DIR/evidence/tc-7203-decline-again.json" &&
    test -s "$RUN_DIR/evidence/tc-7203-fold.json" && break
  sleep 1
done
for path in wiki/testing/refused.md wiki/log.md wiki/index.md; do
  test -e "$FACTORY/$path"; echo "$path=$?" >> "$RUN_DIR/evidence/tc-7203-fold-paths.txt"
done
python3 - "$RUN_DIR/evidence/tc-7203-decline.json" "$RUN_DIR/evidence/tc-7203-decline-retry.json" \
  "$FACTORY" > "$RUN_DIR/evidence/tc-7203-retry.txt" <<'PY'
import json, pathlib, sys
first, retry = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
rows = [json.loads(line) for line in (pathlib.Path(sys.argv[3]) / "wiki-proposals/index.jsonl").read_text().splitlines()]
print("same", first["data"]["record_id"] == retry["data"]["record_id"])
print("closes", len([row for row in rows if row["kind"] == "wiki.proposal-closed"]))
PY
cat "$RUN_DIR/evidence/tc-7203-read.txt" "$RUN_DIR/evidence/tc-7203-decline-retry.json" \
  "$RUN_DIR/evidence/tc-7203-decline-again.json" "$RUN_DIR/evidence/tc-7203-fold.json" \
  "$RUN_DIR/evidence/tc-7203-fold-paths.txt" "$RUN_DIR/evidence/tc-7203-retry.txt"
echo "--- verify case line 178: Then** the proposer's read shows the one close and its reaso"
_out=$( grep -c '^closed 1$' "$RUN_DIR/evidence/tc-7203-read.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 178 PASS expected=1"; else echo "VERIFY 178 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 178: Then** the proposer's read shows the one close and its reaso"
_out=$( grep -c '^proposer_reads_reason True$' "$RUN_DIR/evidence/tc-7203-read.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 178 PASS expected=1"; else echo "VERIFY 178 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 179: And** the retry with the same reason answered ok with the "
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline-retry.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 179 PASS expected=1"; else echo "VERIFY 179 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 179: And** the retry with the same reason answered ok with the "
_out=$( grep -c '^same True$' "$RUN_DIR/evidence/tc-7203-retry.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 179 PASS expected=1"; else echo "VERIFY 179 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 180: And** the retry with another reason is refused CF104"
_out=$( grep -c '"code": "CF104"' "$RUN_DIR/evidence/tc-7203-decline-again.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 180 PASS expected=1"; else echo "VERIFY 180 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 180: And** the retry with another reason is refused CF104"
_out=$( grep -c 'another reason' "$RUN_DIR/evidence/tc-7203-decline-again.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 180 PASS expected=1"; else echo "VERIFY 180 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 181: And** a fold of the declined proposal is refused CF101 bef"
_out=$( grep -c '"code": "CF101"' "$RUN_DIR/evidence/tc-7203-fold.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 181 PASS expected=1"; else echo "VERIFY 181 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 181: And** a fold of the declined proposal is refused CF101 bef"
_out=$( grep -c 'closed as declined' "$RUN_DIR/evidence/tc-7203-fold.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 181 PASS expected=1"; else echo "VERIFY 181 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 182: And** the refused fold wrote no page, no log line and no ind"
_out=$( grep -c '^wiki/testing/refused.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 182 PASS expected=1"; else echo "VERIFY 182 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 182: And** the refused fold wrote no page, no log line and no ind"
_out=$( grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 182 PASS expected=1"; else echo "VERIFY 182 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 182: And** the refused fold wrote no page, no log line and no ind"
_out=$( grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 182 PASS expected=1"; else echo "VERIFY 182 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 183: And** the log still holds one close record"
_out=$( grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-retry.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 183 PASS expected=1"; else echo "VERIFY 183 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7203-after-3

echo '===== block 4 (case line 187) ====='
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7203-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7203-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
