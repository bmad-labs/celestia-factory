#!/bin/bash
# Generated from TC-7.4-01-a-story-session-log-becomes-slice-files.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-14
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

snap() {
  local tag="$1"
  local dir="$RUN_DIR/evidence/$tag"
  mkdir -p "$dir/factory-wiki" "$dir/agents" "$dir/channels" "$dir/doorbell" "$dir/registry" "$dir/slices"
  cp -R "$FACTORY/wiki/." "$dir/factory-wiki/" 2>/dev/null
  cp "$FACTORY"/agents/*/inbox.jsonl "$dir/agents/" 2>/dev/null
  cp "$FACTORY/escalations.jsonl" "$dir/escalations.jsonl" 2>/dev/null
  cp -R "$FACTORY/channels/." "$dir/channels/" 2>/dev/null
  cp "$FACTORY_HOME"/registry/doorbell/*.bell "$dir/doorbell/" 2>/dev/null
  cp "$UAT_GH_LOG" "$dir/gh-calls.jsonl" 2>/dev/null
  cp "$FACTORY_HOME/registry/sessions.json" "$dir/registry/sessions.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/write-journal.txt" "$dir/registry/write-journal.txt" 2>/dev/null
  cp -R "$FACTORY_HOME"/slices/. "$dir/slices/" 2>/dev/null
  echo "snap $tag"
}

echo '===== block 1 (case line 39) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7401-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7401-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
# Stop the runner so the seeds are on disk before it reads its write journal; it restarts below.
pgrep -fl "runner_app.py --home /tmp/cfuat-37" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 2
OD_SESSION=0b1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5
DEV_SESSION=6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5
TRANSCRIPT="$FACTORY_HOME/claude/projects/-tmp-cfuat-37-work-lab-1-story-7-4/$DEV_SESSION.jsonl"
mkdir -p "$(dirname "$TRANSCRIPT")"
python3 - "$FACTORY" "$TRANSCRIPT" "$OD_SESSION" "$DEV_SESSION" <<'PY'
import json, pathlib, sys
factory, transcript = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
od_session, dev_session = sys.argv[3], sys.argv[4]
sha = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"

def record(kind, request_id, time, fields):
    counter[0] += 1
    return {"id": "0199a6f0-0740-7000-8000-%012d" % counter[0],
            "time": time, "agent": "runner", "kind": kind, "request_id": request_id, **fields}
counter = [0]

runs = factory / "runs/7-4/state.jsonl"
runs.parent.mkdir(parents=True, exist_ok=True)
runs.write_text("\n".join(json.dumps(record(
    "run.state-changed", f"delivery-manager:run:7-4:{to}",
    {"claimed": "2026-11-07T09:00:00Z", "building": "2026-11-07T10:00:00Z",
     "merged": "2026-11-07T12:00:00Z"}[to],
    {"story_id": "7-4", "from": None, "to": to,
     **({"lab_id": "lab-1", "sha": sha} if to == "claimed" else {})})) for to in ("claimed", "building", "merged")) + "\n")

def session(agent_id, session_id, cwd):
    return record("session.started", f"runner:start:{session_id}", "2026-11-07T08:59:00Z", {
        "agent_id": agent_id, "session_id": session_id, "resumed": False,
        "display_name": agent_id, "cwd": cwd, "model": "claude-sonnet-5-5", "effort": "high",
        "autocompact_window": 500000, "runtime_sha": sha,
        "transcript": str(transcript) if agent_id == "lab-1-dev" else "<none>",
        **({"story_id": "7-4"} if agent_id == "lab-1-dev" else {})})

dev = factory / "labs/lab-1/agents/lab-1-dev/sessions.jsonl"
dev.parent.mkdir(parents=True, exist_ok=True)
dev.write_text(json.dumps(session("lab-1-dev", dev_session, "/tmp/cfuat-37/home/work/lab-1")) + "\n")
od = factory / "agents/operations-director/sessions.jsonl"
od.parent.mkdir(parents=True, exist_ok=True)
od.write_text(json.dumps(session("operations-director", od_session,
                                 "/tmp/cfuat-37/home/work/operations-director")) + "\n")

def entry(kind, time, **fields):
    return {"type": kind, "timestamp": time, **fields}

lines = [
    entry("user", "2026-11-07T09:05:00Z", message={"content": "build Story 7-4"}),
    entry("attachment", "2026-11-07T10:30:00Z"),
    entry("assistant", "2026-11-07T11:00:00Z",
          message={"content": [{"type": "tool_use", "id": "toolu_keep", "name": "Read"}]}),
    entry("system", "2026-11-07T11:30:00Z", subtype="compact_boundary", content="Conversation compacted"),
    entry("user", "2026-11-07T11:30:00Z", isCompactSummary=True, message={"content": "The summary"}),
    entry("user", "2026-11-07T13:00:00Z", message={"content": "after the merge"}),
]
transcript.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
subagents = transcript.parent / transcript.stem / "subagents"
subagents.mkdir(parents=True, exist_ok=True)
(subagents / "agent-a1.jsonl").write_text("\n".join(json.dumps(line) for line in [
    entry("user", "2026-11-07T11:01:00Z", message={"content": "check the diff"}),
    entry("assistant", "2026-11-07T11:02:00Z"),
]) + "\n")
(subagents / "agent-a1.meta.json").write_text(json.dumps({"agentType": "Explore", "toolUseId": "toolu_keep"}))
print("seeded", runs, dev, od, transcript)
PY
for path in runs/7-4/state.jsonl labs/lab-1/agents/lab-1-dev/sessions.jsonl \
  agents/operations-director/sessions.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7401-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7401-harness-2.txt"
echo "--- verify case line 120: Then** the runner restarted with the seeds journalled"
_out=$( grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7401-harness-2.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "3" ]; then echo "VERIFY 120 PASS expected=3"; else echo "VERIFY 120 FAIL expected=3 observed=$_out rc=$_rc"; fi

echo "--- verify case line 121: And** the transcript, its subagent and the three logs exist"
_out=$( test -f "$FACTORY_HOME/claude/projects/-tmp-cfuat-37-work-lab-1-story-7-4/6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5.jsonl" && echo 1 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 121 PASS expected=1"; else echo "VERIFY 121 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7401-after-1

echo '===== block 2 (case line 125) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SESSION_ID=0b1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5 \
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7401-od-session.txt" 2>&1
sh -c '
  . "$HARNESS/env.sh"
  celestia session-log <<"JSON"
{"agent_id": "lab-1-dev", "story_id": "7-4"}
JSON
' > "$RUN_DIR/evidence/tc-7401-answer.json" 2>&1
cat "$RUN_DIR/evidence/tc-7401-answer.json"
python3 - "$RUN_DIR/evidence/tc-7401-answer.json" \
  "$FACTORY_HOME/slices/7-4/lab-1-dev-7-4-0.jsonl" \
  > "$RUN_DIR/evidence/tc-7401-facts.txt" <<'PY'
import json, pathlib, sys
answer = json.loads(pathlib.Path(sys.argv[1]).read_text())
slice_path = pathlib.Path(sys.argv[2])
data = answer.get("data") or {}
slices = data.get("slices") or []
print("status", answer.get("status"))
print("slices", len(slices))
if slices:
    one = slices[0]
    print("session", one["session_id"])
    print("entries", one["entries"])
    print("compacted", one["compacted"])
    print("path-ok", one["path"] == str(slice_path) and slice_path.is_file())
lines = slice_path.read_text().splitlines() if slice_path.exists() else []
print("lines", len(lines))
print("has-attachment", any('"attachment"' in line for line in lines))
print("has-marker", any(line.startswith('{"type":"subagent"') for line in lines))
print("has-summary", any('"isCompactSummary":true' in line for line in lines))
PY
cat "$RUN_DIR/evidence/tc-7401-facts.txt"
echo "--- verify case line 162: Then** the call answered ok with one slice"
_out=$( grep -c '^status ok$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 162 PASS expected=1"; else echo "VERIFY 162 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 162: Then** the call answered ok with one slice"
_out=$( grep -c '^slices 1$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 162 PASS expected=1"; else echo "VERIFY 162 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 163: And** the slice names the Dev Agent's session and holds its "
_out=$( grep -c '^session 6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 163 PASS expected=1"; else echo "VERIFY 163 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 163: And** the slice names the Dev Agent's session and holds its "
_out=$( grep -c '^entries 6$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 163 PASS expected=1"; else echo "VERIFY 163 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 164: And** it is flagged as crossing a compaction, and the summar"
_out=$( grep -c '^compacted True$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 164 PASS expected=1"; else echo "VERIFY 164 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 164: And** it is flagged as crossing a compaction, and the summar"
_out=$( grep -c '^has-summary True$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 164 PASS expected=1"; else echo "VERIFY 164 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 165: And** the file sits under the runner home's slices/7-4/ an"
_out=$( grep -c '^path-ok True$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 165 PASS expected=1"; else echo "VERIFY 165 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 166: And** the dropped kinds and the turn after the merge are abs"
_out=$( grep -c '^has-attachment False$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 166 PASS expected=1"; else echo "VERIFY 166 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 166: And** the dropped kinds and the turn after the merge are abs"
_out=$( grep -c '^lines 7$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 166 PASS expected=1"; else echo "VERIFY 166 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 166: And** the dropped kinds and the turn after the merge are abs"
_out=$( grep -c '^has-marker True$' "$RUN_DIR/evidence/tc-7401-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 166 PASS expected=1"; else echo "VERIFY 166 FAIL expected=1 observed=$_out rc=$_rc"; fi
snap 7401-after-2

echo '===== block 3 (case line 170) ====='
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-4 \
  > "$RUN_DIR/evidence/tc-7401-dev-session.txt" 2>&1
sh -c '
  . "$HARNESS/env.sh"
  celestia session-log <<"JSON"
{"agent_id": "lab-1-dev", "story_id": "7-4"}
JSON
' > "$RUN_DIR/evidence/tc-7401-refused.json" 2>&1
cat "$RUN_DIR/evidence/tc-7401-refused.json"
grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7401-refused.json"
echo "--- verify case line 184: Then** the Dev Agent is refused CF201"
_out=$( grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7401-refused.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 184 PASS expected=1"; else echo "VERIFY 184 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 185: And** the refusal names no slice path"
_out=$( grep -c '"slices"' "$RUN_DIR/evidence/tc-7401-refused.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 185 PASS expected=0"; else echo "VERIFY 185 FAIL expected=0 observed=$_out rc=$_rc"; fi
snap 7401-after-3

echo '===== block 4 (case line 189) ====='
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
