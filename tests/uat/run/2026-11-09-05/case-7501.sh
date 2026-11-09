#!/bin/bash
# Generated from TC-7.5-01-the-interviews-channel-and-a-question-that-wakes.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-09-05
export HARNESS=/Users/admin/celestia-factory/tests/uat/harness/story-3-7
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

echo '===== block 1 (case line 55) ====='
export RUN_DIR
: "${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export FACTORY_HOME
mkdir -p "$RUN_DIR/evidence"
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts" \
  > "$RUN_DIR/evidence/tc-7501-start.txt" 2>&1
python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  > "$RUN_DIR/evidence/tc-7501-channel.txt" <<'PY'
import json, pathlib, sys
lines = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line]
headers = [line for line in lines if line["kind"] == "channel.created"]
print("created", len(headers))
header = headers[0]
print("channel", header["channel"])
print("owner", header["owner"])
print("visibility", header["visibility"])
print("members", ",".join(header["members"]))
print("writer", header["agent"])
PY
cat "$RUN_DIR/evidence/tc-7501-channel.txt"
echo "--- verify case line 78: Then** the start answered with its success line"
_out=$( grep -Ec '^Started on .*\. Agents running: ' "$RUN_DIR/evidence/tc-7501-start.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 78 PASS expected=1"; else echo "VERIFY 78 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 79: And** channels/interviews.jsonl holds one channel.created"
_out=$( grep -c '^created 1$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 79 PASS expected=1"; else echo "VERIFY 79 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 80: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^channel interviews$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 80 PASS expected=1"; else echo "VERIFY 80 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 80: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^owner operations-director$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 80 PASS expected=1"; else echo "VERIFY 80 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 80: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^visibility public$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 80 PASS expected=1"; else echo "VERIFY 80 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 80: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^members po,architect,delivery-manager,review-lead,operations-director$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 80 PASS expected=1"; else echo "VERIFY 80 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 81: And** the writer is the runner, not an Agent"
_out=$( grep -c '^writer runner$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 81 PASS expected=1"; else echo "VERIFY 81 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '===== block 2 (case line 85) ====='
export RUN_DIR FACTORY_HOME
# `celestia start` answers before the sessions finish booting, so the idle premise is waited for, not
# assumed: the registry is read until it says `idle`, up to 300 s.
cat > "$RUN_DIR/evidence/tc-7501-po-idle.py" <<'PY'
import json, sys
sessions = json.load(open(sys.argv[1]))["sessions"]
status = next((session["status"] for session in sessions if session["agent_id"] == "po"), "absent")
print("po-idle", status == "idle")
PY
for _ in $(seq 1 60); do
  python3 "$RUN_DIR/evidence/tc-7501-po-idle.py" "$FACTORY_HOME/registry/sessions.json" \
    | grep -qx 'po-idle True' && break
  sleep 5
done
python3 "$RUN_DIR/evidence/tc-7501-po-idle.py" "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/tc-7501-po-idle.txt"
cat "$RUN_DIR/evidence/tc-7501-po-idle.txt"
python3 -c 'import json,sys; print([(s["agent_id"], s["status"]) for s in json.load(open(sys.argv[1]))["sessions"]])' \
  "$FACTORY_HOME/registry/sessions.json"
echo "--- verify case line 105: Then** the registry names the PO as idle"
_out=$( grep -c '^po-idle True$' "$RUN_DIR/evidence/tc-7501-po-idle.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 105 PASS expected=1"; else echo "VERIFY 105 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '===== block 3 (case line 109) ====='
export RUN_DIR FACTORY_HOME
cat > "$RUN_DIR/evidence/tc-7501-question.json" <<'JSON'
{"request_id": "operations-director:uat:tc-7-5-01", "channel": "interviews", "to": ["po"],
 "topic": "interview", "text": "UAT TC-7.5-01: which document did you read twice while planning the last Story?"}
JSON
cat > "$RUN_DIR/evidence/tc-7501-post.sh" <<'SH'
#!/bin/sh
"$FACTORY_HOME/bin/celestia" channel post < "$1" | tee "$2"
SH
chmod +x "$RUN_DIR/evidence/tc-7501-post.sh"
# The OD's boot turn still runs when `celestia start` answers, and a line typed during a turn is queued
# and executed minutes later. Wait for the session to be `idle` and for its transcript to end on an
# assistant turn, so the line is typed into a prompt that takes it now.
cat > "$RUN_DIR/evidence/tc-7501-od-ready.py" <<'PY'
import json, sys
from pathlib import Path

sessions = json.load(open(sys.argv[1]))["sessions"]
status = next(
    (session["status"] for session in sessions if session["agent_id"] == "operations-director"),
    "absent",
)
folder = Path(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else None
files = (
    sorted(folder.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)
    if folder is not None and folder.is_dir()
    else []
)
rows = [json.loads(row) for row in open(files[0]) if row.strip()] if files else []
turns = [row for row in rows if row.get("type") in ("user", "assistant")]
idle = status == "idle"
done = bool(turns) and turns[-1].get("type") == "assistant"
print("od-ready", idle and done)
print("od-idle", idle)
print("od-turn-done", done)
PY
for _ in $(seq 1 60); do
  python3 "$RUN_DIR/evidence/tc-7501-od-ready.py" "$FACTORY_HOME/registry/sessions.json" \
    "$(ls -td "$FACTORY_HOME"/claude/projects/*-work-operations-director 2>/dev/null | head -1)" \
    | grep -qx 'od-ready True' && break
  sleep 5
done
python3 "$RUN_DIR/evidence/tc-7501-od-ready.py" "$FACTORY_HOME/registry/sessions.json" \
  "$(ls -td "$FACTORY_HOME"/claude/projects/*-work-operations-director 2>/dev/null | head -1)" \
  > "$RUN_DIR/evidence/tc-7501-od-ready.txt"
cat "$RUN_DIR/evidence/tc-7501-od-ready.txt"
# In the Operations Director's own pane, so the caller is a bound session (AD-2).
tmux -L celestia send-keys -t "factory:Asmoday" \
  "!sh $RUN_DIR/evidence/tc-7501-post.sh $RUN_DIR/evidence/tc-7501-question.json $RUN_DIR/evidence/tc-7501-answer.json"
sleep 1
tmux -L celestia send-keys -t "factory:Asmoday" Enter
# The answer file is what the facts below read: wait for it, up to 300 s, instead of guessing a delay.
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7501-answer.json" && break
  sleep 5
done
cat "$RUN_DIR/evidence/tc-7501-answer.json"
python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  "$RUN_DIR/evidence/tc-7501-answer.json" \
  > "$RUN_DIR/evidence/tc-7501-facts.txt" <<'PY'
import json, pathlib, sys
channel = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line]
inbox = [json.loads(line) for line in pathlib.Path(sys.argv[2]).read_text().splitlines() if line]
answer = json.loads(pathlib.Path(sys.argv[3]).read_text())
data = answer.get("data") or {}
message = [line for line in channel if line["kind"] == "channel.message"][-1]
items = [line for line in inbox if line["kind"] == "inbox.item" and line["ref"] == message["id"]]
print("delivered", data.get("delivered_to"))
print("topic", message["topic"])
print("to", ",".join(message["to"]))
print("message-id", message["id"] == data.get("record_id"))
print("items", len(items))
print("item-kind", items[0]["item"])
print("item-copies-no-text", "text" not in items[0])
PY
cat "$RUN_DIR/evidence/tc-7501-facts.txt"
# The ack of this one item, not of every item the inbox ever held: the item's id is the `inbox.item`
# whose ref is the message id, and only an ack naming it counts.
cat > "$RUN_DIR/evidence/tc-7501-po-acked.py" <<'PY'
import json, sys
channel = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
inbox = [json.loads(line) for line in open(sys.argv[2]) if line.strip()]
message = [line for line in channel if line["kind"] == "channel.message"][-1]
items = [line["id"] for line in inbox if line["kind"] == "inbox.item" and line["ref"] == message["id"]]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
print("item-acked", sum(1 for item in items if item in acked))
PY
for _ in $(seq 1 60); do
  python3 "$RUN_DIR/evidence/tc-7501-po-acked.py" \
    "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
    "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" | grep -qx 'item-acked 1' && break
  sleep 3
done
python3 "$RUN_DIR/evidence/tc-7501-po-acked.py" \
  "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" > "$RUN_DIR/evidence/tc-7501-ack.txt"
cat "$RUN_DIR/evidence/tc-7501-ack.txt"
# The wake is proven from the PO's own transcript: its TUI keeps no doorbell line in scrollback, so the
# pane cannot show one. Each wake is a `[factory-wake id=w-<n>]` user row. The question's wake is the one
# distinct id between the item and its ack; the pause notice and the paused question are counted later
# from the same reader.
cat > "$RUN_DIR/evidence/tc-7501-wakes.py" <<'PY'
import json, re, sys
from datetime import UTC, datetime
from pathlib import Path

DOORBELL = re.compile(r"\[factory-wake id=([a-z0-9-]+)\]")


def moment(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def text_of(entry):
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(block.get("text", "") for block in content if isinstance(block, dict))
    return ""


channel = [json.loads(row) for row in Path(sys.argv[2]).read_text().splitlines() if row]
inbox = [json.loads(row) for row in Path(sys.argv[3]).read_text().splitlines() if row]
wakes = []
for row in Path(sys.argv[1]).read_text().splitlines():
    if not row.strip():
        continue
    entry = json.loads(row)
    if entry.get("type") != "user" or not isinstance(entry.get("timestamp"), str):
        continue
    wakes.extend((moment(entry["timestamp"]), wake_id) for wake_id in DOORBELL.findall(text_of(entry)))
wakes.sort()

# Match by the case's own request id: the Channel also carries the OD's answer to a stale item, and
# position would count that row instead of this case's question.
def asked(suffix):
    return next(
        (
            row for row in channel
            if row["kind"] == "channel.message"
            and row["request_id"] == f"operations-director:uat:tc-7-5-01{suffix}"
        ),
        None,
    )
items = [row for row in inbox if row["kind"] == "inbox.item"]
acks = [row for row in inbox if row["kind"] == "inbox.acked"]


def item_of(message):
    return next((row for row in items if row["ref"] == message["id"]), None)


def acked_at(item):
    return next(
        (moment(row["time"]) for row in acks if item["id"] in row["items"]),
        datetime.now(UTC),
    )


def between(start, end):
    return sorted({wake_id for when, wake_id in wakes if start <= when <= end})


first = asked("")
first_item = item_of(first) if first else None
question_wakes = (
    between(moment(first_item["time"]), acked_at(first_item)) if first_item else []
)
notices = sorted((row for row in items if row["item"] == "notice"), key=lambda row: row["time"])
pause = (
    next((row for row in notices if moment(row["time"]) > moment(first["time"])), None)
    if first
    else None
)
pause_wakes = between(moment(pause["time"]), acked_at(pause)) if pause else []
second = asked("b")
second_item = item_of(second) if second else None
resume = (
    next((row for row in notices if moment(row["time"]) > moment(second_item["time"])), None)
    if second_item
    else None
)
paused_wakes = (
    between(
        moment(second_item["time"]),
        moment(resume["time"]) if resume else datetime.now(UTC),
    )
    if second_item
    else []
)
print("wakes", len({wake_id for _, wake_id in wakes}))
print("question-wake-id", ",".join(question_wakes))
print("question-wakes", len(question_wakes))
print("pause-wakes", len(pause_wakes))
print("paused-wakes", len(paused_wakes))
PY
PO_TRANSCRIPT=$(ls -t "$FACTORY_HOME"/claude/projects/*-work-po/*.jsonl 2>/dev/null | head -1)
python3 "$RUN_DIR/evidence/tc-7501-wakes.py" "$PO_TRANSCRIPT" \
  "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-7501-wakes-question.txt"
cat "$RUN_DIR/evidence/tc-7501-wakes-question.txt"
echo "--- verify case line 315: Then** the Operations Director was idle with a finished turn"
_out=$( grep -c '^od-ready True$' "$RUN_DIR/evidence/tc-7501-od-ready.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 315 PASS expected=1"; else echo "VERIFY 315 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 316: And** the post answered one receiver, the PO"
_out=$( grep -c "^delivered \['po'\]$" "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 316 PASS expected=1"; else echo "VERIFY 316 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 317: And** the Channel holds one channel.message with topic "
_out=$( grep -c '^topic interview$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 317 PASS expected=1"; else echo "VERIFY 317 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 317: And** the Channel holds one channel.message with topic "
_out=$( grep -c '^to po$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 317 PASS expected=1"; else echo "VERIFY 317 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 317: And** the Channel holds one channel.message with topic "
_out=$( grep -c '^message-id True$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 317 PASS expected=1"; else echo "VERIFY 317 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 318: And** the PO's inbox holds one message item for that messa"
_out=$( grep -c '^items 1$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 318 PASS expected=1"; else echo "VERIFY 318 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 318: And** the PO's inbox holds one message item for that messa"
_out=$( grep -c '^item-kind message$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 318 PASS expected=1"; else echo "VERIFY 318 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 318: And** the PO's inbox holds one message item for that messa"
_out=$( grep -c '^item-copies-no-text True$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 318 PASS expected=1"; else echo "VERIFY 318 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 319: And** one wake reaches the PO between the item and its ack, "
_out=$( grep -c '^question-wake-id w-' "$RUN_DIR/evidence/tc-7501-wakes-question.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 319 PASS expected=1"; else echo "VERIFY 319 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 319: And** one wake reaches the PO between the item and its ack, "
_out=$( grep -c '^question-wakes 1$' "$RUN_DIR/evidence/tc-7501-wakes-question.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 319 PASS expected=1"; else echo "VERIFY 319 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 320: And** the PO works and acks that item, so the live wake path"
_out=$( grep -c '^item-acked 1$' "$RUN_DIR/evidence/tc-7501-ack.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 320 PASS expected=1"; else echo "VERIFY 320 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '===== block 4 (case line 324) ====='
export RUN_DIR FACTORY_HOME
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" pause --json > "$RUN_DIR/evidence/tc-7501-pause.json" 2>&1
cp "$FACTORY_HOME/gate/state/.factory/control.json" "$RUN_DIR/evidence/tc-7501-control-paused.json"
# The pause rings every Agent with a `notice`. Read the baseline only after the PO has taken that
# notice: an `inbox.acked` naming the notice item proves its wake landed, and the PO idle again proves
# it settled. The predicate reads notices created at or after `paused_at`, because an inbox keeps the
# notices of every earlier pause and one left unacked would make `settled True` unreachable.
cat > "$RUN_DIR/evidence/tc-7501-po-settled.py" <<'PY'
import json, sys
from datetime import datetime

def moment(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

control = json.load(open(sys.argv[3]))
paused_at = control.get("paused_at")
inbox = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
notices = [
    line for line in inbox
    if line["kind"] == "inbox.item"
    and line["item"] == "notice"
    and paused_at
    and moment(line["time"]) >= moment(paused_at)
]
sessions = json.load(open(sys.argv[2]))["sessions"]
status = next((session["status"] for session in sessions if session["agent_id"] == "po"), "absent")
print("settled", bool(notices) and all(item["id"] in acked for item in notices) and status == "idle")
PY
for _ in $(seq 1 60); do
  python3 "$RUN_DIR/evidence/tc-7501-po-settled.py" \
    "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
    "$FACTORY_HOME/registry/sessions.json" \
    "$RUN_DIR/evidence/tc-7501-control-paused.json" | grep -qx 'settled True' && break
  sleep 5
done
python3 "$RUN_DIR/evidence/tc-7501-po-settled.py" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  "$FACTORY_HOME/registry/sessions.json" \
  "$RUN_DIR/evidence/tc-7501-control-paused.json" > "$RUN_DIR/evidence/tc-7501-settle.txt"
cat "$RUN_DIR/evidence/tc-7501-settle.txt"
PO_TRANSCRIPT=$(ls -t "$FACTORY_HOME"/claude/projects/*-work-po/*.jsonl 2>/dev/null | head -1)
cat > "$RUN_DIR/evidence/tc-7501-question-2.json" <<'JSON'
{"request_id": "operations-director:uat:tc-7-5-01b", "channel": "interviews", "to": ["po"],
 "topic": "interview", "text": "UAT TC-7.5-01: this question waits while the Factory is paused."}
JSON
# The pause notice starts a turn in the OD's pane too, so the same readiness gate holds before this line.
for _ in $(seq 1 60); do
  python3 "$RUN_DIR/evidence/tc-7501-od-ready.py" "$FACTORY_HOME/registry/sessions.json" \
    "$(ls -td "$FACTORY_HOME"/claude/projects/*-work-operations-director 2>/dev/null | head -1)" \
    | grep -qx 'od-ready True' && break
  sleep 5
done
tmux -L celestia send-keys -t "factory:Asmoday" \
  "!sh $RUN_DIR/evidence/tc-7501-post.sh $RUN_DIR/evidence/tc-7501-question-2.json $RUN_DIR/evidence/tc-7501-answer-2.json"
sleep 1
tmux -L celestia send-keys -t "factory:Asmoday" Enter
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7501-answer-2.json" && break
  sleep 5
done
cat "$RUN_DIR/evidence/tc-7501-answer-2.json"
# The item now waits: give it 30 s to stay unacked and un-rung while the Factory is paused.
sleep 30
python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-7501-paused-facts.txt" <<'PY'
import json, pathlib, sys
channel = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line]
inbox = [json.loads(line) for line in pathlib.Path(sys.argv[2]).read_text().splitlines() if line]
second = [line for line in channel if line["kind"] == "channel.message"][-1]
items = [line for line in inbox if line["kind"] == "inbox.item" and line["ref"] == second["id"]]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
print("second-items", len(items))
print("second-unacked", all(item["id"] not in acked for item in items))
PY
cat "$RUN_DIR/evidence/tc-7501-paused-facts.txt"
# The same transcript reader as the question leg: no wake may follow the second item while the Factory is
# paused, and the pause notice's own wake must still be there, so the zero is not a reader that sees none.
python3 "$RUN_DIR/evidence/tc-7501-wakes.py" "$PO_TRANSCRIPT" \
  "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-7501-wakes-paused.txt"
cat "$RUN_DIR/evidence/tc-7501-wakes-paused.txt"
echo "--- verify case line 410: Then** the paused state is recorded"
_out=$( python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["paused"])' "$FACTORY_HOME/gate/state/.factory/control.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "True" ]; then echo "VERIFY 410 PASS expected=True"; else echo "VERIFY 410 FAIL expected=True observed=$_out rc=$_rc"; fi

echo "--- verify case line 411: And** the PO took the pause notice and settled before the se"
_out=$( grep -c '^settled True$' "$RUN_DIR/evidence/tc-7501-settle.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 411 PASS expected=1"; else echo "VERIFY 411 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 412: And** the second question wrote its item"
_out=$( grep -c '^second-items 1$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 412 PASS expected=1"; else echo "VERIFY 412 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 413: And** the item waits unacked while the Factory is paused"
_out=$( grep -c '^second-unacked True$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 413 PASS expected=1"; else echo "VERIFY 413 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 414: And** no wake reaches the PO after the second item"
_out=$( grep -c '^paused-wakes 0$' "$RUN_DIR/evidence/tc-7501-wakes-paused.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 414 PASS expected=1"; else echo "VERIFY 414 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 415: And** the same transcript reader saw the pause notice's own "
_out=$( grep -c '^pause-wakes 1$' "$RUN_DIR/evidence/tc-7501-wakes-paused.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 415 PASS expected=1"; else echo "VERIFY 415 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '===== block 5 (case line 419) ====='
export RUN_DIR FACTORY_HOME
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" resume --json > "$RUN_DIR/evidence/tc-7501-resume.json" 2>&1
cat > "$RUN_DIR/evidence/tc-7501-resumed.py" <<'PY'
import json, sys
channel = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
inbox = [json.loads(line) for line in open(sys.argv[2]) if line.strip()]
second = [line for line in channel if line["kind"] == "channel.message"][-1]
items = [line["id"] for line in inbox if line["kind"] == "inbox.item" and line["ref"] == second["id"]]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
print("resumed", bool(items) and all(item in acked for item in items))
PY
for _ in $(seq 1 36); do
  python3 "$RUN_DIR/evidence/tc-7501-resumed.py" \
    "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
    "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" | grep -qx 'resumed True' && break
  sleep 5
done
python3 "$RUN_DIR/evidence/tc-7501-resumed.py" \
  "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" > "$RUN_DIR/evidence/tc-7501-resumed.txt"
cat "$RUN_DIR/evidence/tc-7501-resumed.txt"
echo "--- verify case line 442: Then** the resume answered running"
_out=$( grep -c '"state": "running"' "$RUN_DIR/evidence/tc-7501-resume.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 442 PASS expected=1"; else echo "VERIFY 442 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 443: And** the PO acks the waiting item on the next tick"
_out=$( grep -c '^resumed True$' "$RUN_DIR/evidence/tc-7501-resumed.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 443 PASS expected=1"; else echo "VERIFY 443 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '===== block 6 (case line 447) ====='
export FACTORY_HOME
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" resume >/dev/null 2>&1 || true
sleep 2
"$FACTORY_HOME/bin/celestia" stop >/dev/null 2>&1 || true
rm -f "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl"
# A deleted Channel leaves inbox items that point at its messages; the PO would read one and answer
# a conversation that no longer exists. Prune them, keeping every live message and every notice.
python3 "$HARNESS/prune-orphan-items.py" "$FACTORY_HOME/gate/state/.factory"
