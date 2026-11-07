#!/bin/bash
# Generated from TC-7.2-02-only-the-operations-director-writes-the-factory-wiki.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-12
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
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7202-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7202-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
cat > "$RUN_DIR/evidence/tc-7202-dm-write-request.json" <<'JSON'
{"request_id": "delivery-manager:wiki:factory-notes", "wiki": "factory", "page": "notes.md",
 "text": "# Notes\n\nThe DM tried this.", "log_line": "notes: dm write"}
JSON
cat > "$RUN_DIR/evidence/tc-7202-dev-write-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki:factory-notes", "wiki": "factory", "page": "notes.md",
 "text": "# Notes\n\nThe Dev Agent tried this.", "log_line": "notes: dev write"}
JSON
cat > "$RUN_DIR/evidence/tc-7202-dev-decline-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki-decline:x",
 "proposal_id": "0199a6f0-0600-7000-8000-000000000600",
 "reason": "a Dev Agent is not the Librarian"}
JSON
cat > "$RUN_DIR/evidence/tc-7202-od-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:factory-notes", "wiki": "factory", "page": "notes.md",
 "text": "# Notes\n\nThe Librarian wrote this.", "log_line": "notes: first factory page"}
JSON
# One long-lived subshell per Role: the runner binds the caller by its process tree, so a shared pid
# would let the last registered Role answer for all three (AD-2).
(
  while [ ! -e "$RUN_DIR/evidence/tc-7202-dm-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7202-dm-write-request.json" \
    > "$RUN_DIR/evidence/tc-7202-dm-write.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7202-dev-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7202-dev-write-request.json" \
    > "$RUN_DIR/evidence/tc-7202-dev-write.json" 2>&1
  celestia wiki decline < "$RUN_DIR/evidence/tc-7202-dev-decline-request.json" \
    > "$RUN_DIR/evidence/tc-7202-dev-decline.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7202-od-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7202-od-write-request.json" \
    > "$RUN_DIR/evidence/tc-7202-od-write.json" 2>&1
  celestia wiki decline --help > "$RUN_DIR/evidence/tc-7202-decline-help.txt" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-7202-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7202-dev-session.txt" 2>&1
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7202-od-session.txt" 2>&1
printf '%s %s %s\n' "$STANDIN_DM" "$STANDIN_DEV" "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7202-standins.txt"
cat "$RUN_DIR/evidence/tc-7202-dm-session.txt" "$RUN_DIR/evidence/tc-7202-dev-session.txt" \
  "$RUN_DIR/evidence/tc-7202-od-session.txt"
echo "--- verify case line 89: Then** the runner answered and the deploy finished"
_out=$( grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 89 PASS expected=1"; else echo "VERIFY 89 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 89: Then** the runner answered and the deploy finished"
_out=$( grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 89 PASS expected=1"; else echo "VERIFY 89 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 90: And** each Role is registered from its own shell"
_out=$( grep -c 'registered delivery-manager delivery-manager' "$RUN_DIR/evidence/tc-7202-dm-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 90 PASS expected=1"; else echo "VERIFY 90 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 90: And** each Role is registered from its own shell"
_out=$( grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7202-dev-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 90 PASS expected=1"; else echo "VERIFY 90 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 90: And** each Role is registered from its own shell"
_out=$( grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7202-od-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 90 PASS expected=1"; else echo "VERIFY 90 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 91: And** the three stand-ins are live pids"
_out=$( kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7202-standins.txt")"; echo $? 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 91 PASS expected=0"; else echo "VERIFY 91 FAIL expected=0 observed=$_out rc=$_rc"; fi
snap 7202-after-1

echo '===== block 2 (case line 95) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7202-dm-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7202-dm-write.json" && break
  sleep 1
done
for path in wiki/notes.md wiki/log.md wiki/index.md; do
  test -e "$FACTORY/$path"; echo "$path=$?" >> "$RUN_DIR/evidence/tc-7202-dm-paths.txt"
done
cat "$RUN_DIR/evidence/tc-7202-dm-write.json" "$RUN_DIR/evidence/tc-7202-dm-paths.txt"
echo "--- verify case line 108: Then** the runner refused with CF201"
_out=$( grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dm-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 108 PASS expected=1"; else echo "VERIFY 108 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 108: Then** the runner refused with CF201"
_out=$( grep -c '"status": "refused"' "$RUN_DIR/evidence/tc-7202-dm-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 108 PASS expected=1"; else echo "VERIFY 108 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 109: And** the message names the Librarian"
_out=$( grep -c 'Librarian' "$RUN_DIR/evidence/tc-7202-dm-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 109 PASS expected=1"; else echo "VERIFY 109 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 110: And** the refusal wrote no page, no log line and no index"
_out=$( grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 110 PASS expected=1"; else echo "VERIFY 110 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 110: And** the refusal wrote no page, no log line and no index"
_out=$( grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 110 PASS expected=1"; else echo "VERIFY 110 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 110: And** the refusal wrote no page, no log line and no index"
_out=$( grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 110 PASS expected=1"; else echo "VERIFY 110 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7202-after-2

echo '===== block 3 (case line 114) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7202-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7202-dev-decline.json" &&
    test -s "$RUN_DIR/evidence/tc-7202-dev-write.json" && break
  sleep 1
done
for path in wiki/notes.md wiki/log.md wiki/index.md; do
  test -e "$FACTORY/$path"; echo "$path=$?" >> "$RUN_DIR/evidence/tc-7202-dev-paths.txt"
done
cat "$RUN_DIR/evidence/tc-7202-dev-write.json" "$RUN_DIR/evidence/tc-7202-dev-decline.json" \
  "$RUN_DIR/evidence/tc-7202-dev-paths.txt"
echo "--- verify case line 129: Then** the Factory write is refused with CF201"
_out=$( grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 129 PASS expected=1"; else echo "VERIFY 129 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 130: And** the decline is refused with CF201 before any proposa"
_out=$( grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-decline.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 130 PASS expected=1"; else echo "VERIFY 130 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 131: And** the two refusals wrote no page, no log line and no ind"
_out=$( grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 131 PASS expected=1"; else echo "VERIFY 131 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 131: And** the two refusals wrote no page, no log line and no ind"
_out=$( grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 131 PASS expected=1"; else echo "VERIFY 131 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 131: And** the two refusals wrote no page, no log line and no ind"
_out=$( grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 131 PASS expected=1"; else echo "VERIFY 131 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7202-after-3

echo '===== block 4 (case line 135) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7202-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7202-od-write.json" &&
    test -s "$RUN_DIR/evidence/tc-7202-decline-help.txt" && break
  sleep 1
done
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7202-od-page.txt" <<'PY'
import pathlib, sys
factory = pathlib.Path(sys.argv[1])
print("page", (factory / "wiki/notes.md").read_text().splitlines()[0])
print("log_lines", len((factory / "wiki/log.md").read_text().splitlines()))
print("listed", "- [notes.md](notes.md)" in (factory / "wiki/index.md").read_text())
PY
cat "$RUN_DIR/evidence/tc-7202-od-write.json" "$RUN_DIR/evidence/tc-7202-decline-help.txt" \
  "$RUN_DIR/evidence/tc-7202-od-page.txt"
echo "--- verify case line 154: Then** the Librarian's write answered ok with the page pat"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7202-od-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 154 PASS expected=1"; else echo "VERIFY 154 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 154: Then** the Librarian's write answered ok with the page pat"
_out=$( grep -c '"path": "wiki/notes.md"' "$RUN_DIR/evidence/tc-7202-od-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 154 PASS expected=1"; else echo "VERIFY 154 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 155: And** the page holds the Librarian's text, one log line and "
_out=$( grep -c '^page # Notes$' "$RUN_DIR/evidence/tc-7202-od-page.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 155 PASS expected=1"; else echo "VERIFY 155 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 155: And** the page holds the Librarian's text, one log line and "
_out=$( grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7202-od-page.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 155 PASS expected=1"; else echo "VERIFY 155 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 155: And** the page holds the Librarian's text, one log line and "
_out=$( grep -c '^listed True$' "$RUN_DIR/evidence/tc-7202-od-page.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 155 PASS expected=1"; else echo "VERIFY 155 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 156: And** the decline contract names its three fields and the er"
_out=$( grep -c '^celestia wiki decline — agent.wiki.decline$' "$RUN_DIR/evidence/tc-7202-decline-help.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 156 PASS expected=1"; else echo "VERIFY 156 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 156: And** the decline contract names its three fields and the er"
_out=$( python3 -c 'import sys; text = open(sys.argv[1]).read(); print(all(field in text for field in ("request_id", "proposal_id", "reason")))' "$RUN_DIR/evidence/tc-7202-decline-help.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "True" ]; then echo "VERIFY 156 PASS expected=True"; else echo "VERIFY 156 FAIL expected=True observed=$_out rc=$_rc"; fi

echo "--- verify case line 156: And** the decline contract names its three fields and the er"
_out=$( grep -c 'CF201' "$RUN_DIR/evidence/tc-7202-decline-help.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 156 PASS expected=1"; else echo "VERIFY 156 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7202-after-4

echo '===== block 5 (case line 160) ====='
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7202-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7202-standins.txt")" \
  "$(awk '{print $3}' "$RUN_DIR/evidence/tc-7202-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
