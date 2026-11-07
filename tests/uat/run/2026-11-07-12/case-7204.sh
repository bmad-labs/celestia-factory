#!/bin/bash
# Generated from TC-7.2-04-the-daily-run-lints-the-factory-and-lab-wikis.md; blocks verbatim.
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

echo '===== block 1 (case line 36) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7204-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7204-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
cat > "$RUN_DIR/evidence/tc-7204-lab-write-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki:lab-seed", "wiki": "lab-1", "page": "testing/seed-user.md",
 "text": "# Seed user\n\nOne seed user serves every test.", "log_line": "testing/seed-user: first page"}
JSON
cat > "$RUN_DIR/evidence/tc-7204-factory-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:factory-page", "wiki": "factory",
 "page": "testing/test-users.md",
 "text": "# Test users\n\nOne seed user serves the e2e tests.", "log_line": "testing/test-users: first page"}
JSON
# One long-lived subshell per Role: the runner binds the caller by its process tree, so the Factory write
# must come from the Operations Director's own shell, not the Dev Agent's (AD-2).
(
  while [ ! -e "$RUN_DIR/evidence/tc-7204-dev-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7204-lab-write-request.json" \
    > "$RUN_DIR/evidence/tc-7204-lab-write.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7204-od-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7204-factory-write-request.json" \
    > "$RUN_DIR/evidence/tc-7204-factory-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7204-dev-session.txt" 2>&1
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7204-od-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DEV" "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7204-standins.txt"
: > "$RUN_DIR/evidence/tc-7204-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7204-lab-write.json" && break
  sleep 1
done
: > "$RUN_DIR/evidence/tc-7204-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7204-factory-write.json" && break
  sleep 1
done
python3 - "$FACTORY" <<'PY'
import pathlib, sys
factory = pathlib.Path(sys.argv[1])
# A crash between a page write and its index line leaves an index that names a page which is gone; the
# Lab page keeps a link to a page nobody wrote.
index = factory / "wiki/index.md"
index.write_text(index.read_text() + "- [gone.md](gone.md)\n", encoding="utf-8")
page = factory / "labs/lab-1/wiki/testing/seed-user.md"
page.write_text(page.read_text() + "\nSee [the notes](notes/gone.md).\n", encoding="utf-8")
PY
for path in wiki/index.md labs/lab-1/wiki/testing/seed-user.md; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The edited files and their journal lines are in place before this restart, so the state commit reads them
# as the runner's own writes and not as a stray change.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7204-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7204-harness-2.txt"
cat "$RUN_DIR/evidence/tc-7204-lab-write.json" "$RUN_DIR/evidence/tc-7204-factory-write.json"
echo "--- verify case line 101: Then** both wikis were written by the real command"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-lab-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 101 PASS expected=1"; else echo "VERIFY 101 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 101: Then** both wikis were written by the real command"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-factory-write.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 101 PASS expected=1"; else echo "VERIFY 101 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 102: And** each Role is registered from its own shell"
_out=$( grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7204-dev-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 102 PASS expected=1"; else echo "VERIFY 102 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 102: And** each Role is registered from its own shell"
_out=$( grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7204-od-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 102 PASS expected=1"; else echo "VERIFY 102 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 103: And** the runner restarted over the edited trees, and its wa"
_out=$( grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7204-harness-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "3" ]; then echo "VERIFY 103 PASS expected=3"; else echo "VERIFY 103 FAIL expected=3 observed=$_out rc=$_rc"; fi
snap 7204-after-1

echo '===== block 2 (case line 107) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY_HOME" <<'PY'
import datetime, json, pathlib, sys
home = pathlib.Path(sys.argv[1])
yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
path = home / "registry/wiki-lint.json"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps({"day": yesterday}) + "\n", encoding="utf-8")
print("yesterday", yesterday)
PY
sleep 75
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7204-notices.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
def notices(agent):
    path = factory / "agents" / agent / "inbox.jsonl"
    if not path.exists():
        return []
    return [row for row in map(json.loads, path.read_text().splitlines())
            if row["kind"] == "inbox.item" and row["item"] == "notice"]
for agent in ("operations-director", "delivery-manager"):
    items = notices(agent)
    print("agent", agent, len(items))
    for item in items:
        print("ref", item["ref"])
        print("key", item["request_id"])
lint_keys = [item["request_id"] for agent in ("operations-director", "delivery-manager")
             for item in notices(agent) if item["request_id"].startswith("runner:wiki-lint:")]
print("lint_keys", len(lint_keys))
print("lengths_ok", len(lint_keys) == 2 and all(len(key) <= 128 for key in lint_keys))
PY
python3 -c 'import json,sys; print("day", json.load(open(sys.argv[1]))["day"])' \
  "$FACTORY_HOME/registry/wiki-lint.json" > "$RUN_DIR/evidence/tc-7204-day.txt"
cat "$RUN_DIR/evidence/tc-7204-notices.txt" "$RUN_DIR/evidence/tc-7204-day.txt"
echo "--- verify case line 144: Then** the Operations Director holds one Factory notice that"
_out=$( grep -c '^agent operations-director 1$' "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 144 PASS expected=1"; else echo "VERIFY 144 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 144: Then** the Operations Director holds one Factory notice that"
_out=$( grep -c '^ref wiki/gone.md$' "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 144 PASS expected=1"; else echo "VERIFY 144 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 145: And** its key is the exact runner:wiki-lint:<day>:<folder>:"
_out=$( grep -c "^key runner:wiki-lint:$(date +%F):wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' gone.md index-extra gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 145 PASS expected=1"; else echo "VERIFY 145 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 146: And** the Delivery Manager holds one Lab notice that names t"
_out=$( grep -c '^agent delivery-manager 1$' "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 146 PASS expected=1"; else echo "VERIFY 146 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 146: And** the Delivery Manager holds one Lab notice that names t"
_out=$( grep -c '^ref labs/lab-1/wiki/testing/seed-user.md$' "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 146 PASS expected=1"; else echo "VERIFY 146 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 146: And** the Delivery Manager holds one Lab notice that names t"
_out=$( grep -c "^key runner:wiki-lint:$(date +%F):labs/lab-1/wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' testing/seed-user.md link-missing testing/notes/gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 146 PASS expected=1"; else echo "VERIFY 146 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 147: And** both keys fit the record schema's 128-character limit"
_out=$( grep -c '^lint_keys 2$' "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 147 PASS expected=1"; else echo "VERIFY 147 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 147: And** both keys fit the record schema's 128-character limit"
_out=$( grep -c '^lengths_ok True$' "$RUN_DIR/evidence/tc-7204-notices.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 147 PASS expected=1"; else echo "VERIFY 147 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 148: And** the lint recorded today"
_out=$( grep -c "^day $(date +%F)$" "$RUN_DIR/evidence/tc-7204-day.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 148 PASS expected=1"; else echo "VERIFY 148 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7204-after-2

echo '===== block 3 (case line 152) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sleep 75
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7204-notices-2.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
path = factory / "agents/operations-director/inbox.jsonl"
items = [row for row in map(json.loads, path.read_text().splitlines())
         if row["kind"] == "inbox.item" and row["item"] == "notice"]
print("notices", len(items))
PY
cat "$RUN_DIR/evidence/tc-7204-notices-2.txt"
echo "--- verify case line 166: Then** the second loop wrote no notice"
_out=$( grep -c '^notices 1$' "$RUN_DIR/evidence/tc-7204-notices-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 166 PASS expected=1"; else echo "VERIFY 166 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7204-after-3

echo '===== block 4 (case line 170) ====='
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY" "$FACTORY_HOME" <<'PY'
import datetime, json, pathlib, sys
factory, home = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
entries = "".join(f"- [gone-{n}.md](gone-{n}.md)\n" for n in range(12))
(factory / "wiki/index.md").write_text(
    "# Index\n\n- [testing/test-users.md](testing/test-users.md)\n" + entries, encoding="utf-8")
yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
(home / "registry/wiki-lint.json").write_text(json.dumps({"day": yesterday}) + "\n", encoding="utf-8")
PY
for path in wiki/index.md; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The runner keeps its journal in memory, so the edit is read as the runner's own only by a new process,
# the same restart block 1 makes after journaling its two edited files.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7204-harness-3.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7204-harness-3.txt"
sleep 75
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7204-capped.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
refs = [(row["ref"], row["request_id"]) for row in
        map(json.loads, (factory / "agents/operations-director/inbox.jsonl").read_text().splitlines())
        if row["kind"] == "inbox.item" and row["item"] == "notice"]
gone = [key for ref, key in refs if pathlib.PurePosixPath(ref).name.startswith("gone-")]
print("capped", len(gone))
print("distinct", len(set(gone)))
print("total", len(refs))
PY
cat "$RUN_DIR/evidence/tc-7204-capped.txt"
echo "--- verify case line 204: Then** the runner restarted over the journaled index"
_out=$( grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7204-harness-3.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "3" ]; then echo "VERIFY 204 PASS expected=3"; else echo "VERIFY 204 FAIL expected=3 observed=$_out rc=$_rc"; fi

echo "--- verify case line 205: And** the cap held at ten notices for the twelve findings"
_out=$( grep -c '^capped 10$' "$RUN_DIR/evidence/tc-7204-capped.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 205 PASS expected=1"; else echo "VERIFY 205 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 206: And** each of the ten carries its own finding key"
_out=$( grep -c '^distinct 10$' "$RUN_DIR/evidence/tc-7204-capped.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 206 PASS expected=1"; else echo "VERIFY 206 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 207: And** the day's earlier Factory notice is still there"
_out=$( grep -c '^total 11$' "$RUN_DIR/evidence/tc-7204-capped.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 207 PASS expected=1"; else echo "VERIFY 207 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7204-after-4

echo '===== block 5 (case line 211) ====='
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7204-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7204-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
