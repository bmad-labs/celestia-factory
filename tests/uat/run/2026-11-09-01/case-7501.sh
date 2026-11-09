#!/bin/bash
# Generated from TC-7.5-01-the-interviews-channel-and-a-question-that-wakes.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-09-01
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

echo '===== block 1 (case line 46) ====='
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
echo "--- verify case line 69: Then** the start answered with its success line"
_out=$( grep -Ec '^Started on .*\. Agents running: ' "$RUN_DIR/evidence/tc-7501-start.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 69 PASS expected=1"; else echo "VERIFY 69 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 70: And** channels/interviews.jsonl holds one channel.created"
_out=$( grep -c '^created 1$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 70 PASS expected=1"; else echo "VERIFY 70 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 71: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^channel interviews$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 71 PASS expected=1"; else echo "VERIFY 71 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 71: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^owner operations-director$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 71 PASS expected=1"; else echo "VERIFY 71 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 71: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^visibility public$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 71 PASS expected=1"; else echo "VERIFY 71 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 71: And** the line names interviews, owner operations-directo"
_out=$( grep -c '^members po,architect,delivery-manager,review-lead,operations-director$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 71 PASS expected=1"; else echo "VERIFY 71 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 72: And** the writer is the runner, not an Agent"
_out=$( grep -c '^writer runner$' "$RUN_DIR/evidence/tc-7501-channel.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 72 PASS expected=1"; else echo "VERIFY 72 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '--- given-state wait: the PO Agent is idle (max 300 s) ---'
for _ in $(seq 1 60); do
  _st=$(python3 -c 'import json,sys
d=json.load(open(sys.argv[1]))["sessions"]
print(next((s["status"] for s in d if s["agent_id"]=="po"),"absent"))' "$FACTORY_HOME/registry/sessions.json")
  echo "  po-status $_st"
  [ "$_st" = "idle" ] && break
  sleep 5
done | tee "$RUN_DIR/evidence/tc-7501-po-idle-wait.txt"

echo '===== block 2 (case line 76) ====='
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
tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'factory-wake' \
  > "$RUN_DIR/evidence/tc-7501-po-wakes-before.txt"
cat "$RUN_DIR/evidence/tc-7501-po-wakes-before.txt"
echo "--- verify case line 99: Then** the registry names the PO as idle"
_out=$( grep -c '^po-idle True$' "$RUN_DIR/evidence/tc-7501-po-idle.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 99 PASS expected=1"; else echo "VERIFY 99 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '===== block 3 (case line 103) ====='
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
# In the Operations Director's own pane, so the caller is a bound session (AD-2).
tmux -L celestia send-keys -t "factory:Asmoday" \
  "!sh $RUN_DIR/evidence/tc-7501-post.sh $RUN_DIR/evidence/tc-7501-question.json $RUN_DIR/evidence/tc-7501-answer.json"
sleep 1
tmux -L celestia send-keys -t "factory:Asmoday" Enter
sleep 5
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
echo "--- verify case line 162: Then** the post answered one receiver, the PO"
_out=$( grep -c "^delivered \['po'\]$" "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 162 PASS expected=1"; else echo "VERIFY 162 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 163: And** the Channel holds one channel.message with topic "
_out=$( grep -c '^topic interview$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 163 PASS expected=1"; else echo "VERIFY 163 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 163: And** the Channel holds one channel.message with topic "
_out=$( grep -c '^to po$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 163 PASS expected=1"; else echo "VERIFY 163 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 163: And** the Channel holds one channel.message with topic "
_out=$( grep -c '^message-id True$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 163 PASS expected=1"; else echo "VERIFY 163 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 164: And** the PO's inbox holds one message item for that messa"
_out=$( grep -c '^items 1$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 164 PASS expected=1"; else echo "VERIFY 164 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 164: And** the PO's inbox holds one message item for that messa"
_out=$( grep -c '^item-kind message$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 164 PASS expected=1"; else echo "VERIFY 164 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 164: And** the PO's inbox holds one message item for that messa"
_out=$( grep -c '^item-copies-no-text True$' "$RUN_DIR/evidence/tc-7501-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 164 PASS expected=1"; else echo "VERIFY 164 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 165: And** one wake reaches the PO's tab"
_out=$( tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'factory-wake' 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
_want=$(( $( cat "$RUN_DIR/evidence/tc-7501-po-wakes-before.txt" ) + 1 ))
if [ "$_out" = "$_want" ]; then echo "VERIFY 165 PASS expected=one-more-than-baseline want=$_want"; else echo "VERIFY 165 FAIL expected=one-more-than-baseline want=$_want observed=$_out rc=$_rc"; fi

echo "--- verify case line 166: And** the PO works and acks that item, so the live wake path"
_out=$( grep -c '^item-acked 1$' "$RUN_DIR/evidence/tc-7501-ack.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 166 PASS expected=1"; else echo "VERIFY 166 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '--- verify case line 125: the PO works and acks the item (within 180 s) ---'
_acks_before=$(python3 -c 'import json,sys; print(sum(len(line["items"]) for line in map(json.loads, open(sys.argv[1])) if line["kind"]=="inbox.acked"))' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl")
echo "  acks-before $_acks_before"
_item_id=$(python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" <<'PY'
import json, pathlib, sys
lines = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line]
message = [line for line in lines if line["kind"] == "channel.message"][-1]
print(message["id"])
PY
)
echo "  message $_item_id"
_acked=0
for _ in $(seq 1 36); do
  _acked=$(python3 - "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$_item_id" <<'PY'
import json, sys
inbox = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
refs = [line for line in inbox if line["kind"] == "inbox.item" and line["ref"] == sys.argv[2]]
print(1 if refs and all(item["id"] in acked for item in refs) else 0)
PY
)
  [ "$_acked" = "1" ] && break
  sleep 5
done
_acks_after=$(python3 -c 'import json,sys; print(sum(len(line["items"]) for line in map(json.loads, open(sys.argv[1])) if line["kind"]=="inbox.acked"))' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl")
printf 'item %s acked %s\nacks-before %s\nacks-after %s\n' "$_item_id" "$_acked" "$_acks_before" "$_acks_after" \
  | tee "$RUN_DIR/evidence/tc-7501-ack.txt"
if [ "$_acked" = "1" ]; then echo "VERIFY 125 PASS item-acked"; else echo "VERIFY 125 FAIL item-not-acked"; fi

echo '===== block 4 (case line 170) ====='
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
tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'factory-wake' \
  > "$RUN_DIR/evidence/tc-7501-po-wakes-paused.txt"
cat > "$RUN_DIR/evidence/tc-7501-question-2.json" <<'JSON'
{"request_id": "operations-director:uat:tc-7-5-01b", "channel": "interviews", "to": ["po"],
 "topic": "interview", "text": "UAT TC-7.5-01: this question waits while the Factory is paused."}
JSON
tmux -L celestia send-keys -t "factory:Asmoday" \
  "!sh $RUN_DIR/evidence/tc-7501-post.sh $RUN_DIR/evidence/tc-7501-question-2.json $RUN_DIR/evidence/tc-7501-answer-2.json"
sleep 1
tmux -L celestia send-keys -t "factory:Asmoday" Enter
sleep 30
tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'factory-wake' \
  > "$RUN_DIR/evidence/tc-7501-po-wakes-after-paused.txt"
python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  "$RUN_DIR/evidence/tc-7501-po-wakes-paused.txt" \
  "$RUN_DIR/evidence/tc-7501-po-wakes-after-paused.txt" \
  > "$RUN_DIR/evidence/tc-7501-paused-facts.txt" <<'PY'
import json, pathlib, sys
channel = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line]
inbox = [json.loads(line) for line in pathlib.Path(sys.argv[2]).read_text().splitlines() if line]
second = [line for line in channel if line["kind"] == "channel.message"][-1]
items = [line for line in inbox if line["kind"] == "inbox.item" and line["ref"] == second["id"]]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
print("second-items", len(items))
print("second-unacked", all(item["id"] not in acked for item in items))
print("wake-delta", int(pathlib.Path(sys.argv[4]).read_text()) - int(pathlib.Path(sys.argv[3]).read_text()))
PY
cat "$RUN_DIR/evidence/tc-7501-paused-facts.txt"
echo "--- verify case line 242: Then** the paused state is recorded"
_out=$( python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["paused"])' "$FACTORY_HOME/gate/state/.factory/control.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "True" ]; then echo "VERIFY 242 PASS expected=True"; else echo "VERIFY 242 FAIL expected=True observed=$_out rc=$_rc"; fi

echo "--- verify case line 243: And** the PO took the pause notice and settled before the ba"
_out=$( grep -c '^settled True$' "$RUN_DIR/evidence/tc-7501-settle.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 243 PASS expected=1"; else echo "VERIFY 243 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 244: And** the second question wrote its item"
_out=$( grep -c '^second-items 1$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 244 PASS expected=1"; else echo "VERIFY 244 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 245: And** the item waits unacked while the Factory is paused"
_out=$( grep -c '^second-unacked True$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 245 PASS expected=1"; else echo "VERIFY 245 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 246: And** no wake reaches the PO's tab"
_out=$( grep -c '^wake-delta 0$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 246 PASS expected=1"; else echo "VERIFY 246 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '--- observe case line 211: the resume answer and the waiting item acked ---'
python3 - "$FACTORY_HOME/gate/state/.factory/control.json" "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-7501-resume-facts.txt" <<'PY'
import json, pathlib, sys
control = json.load(open(sys.argv[1]))
lines = [json.loads(line) for line in pathlib.Path(sys.argv[2]).read_text().splitlines() if line]
inbox = [json.loads(line) for line in pathlib.Path(sys.argv[3]).read_text().splitlines() if line]
second = [line for line in lines if line["kind"] == "channel.message"][-1]
items = [line for line in inbox if line["kind"] == "inbox.item" and line["ref"] == second["id"]]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
print("paused", control["paused"])
print("second-acked", bool(items) and all(item["id"] in acked for item in items))
PY
cat "$RUN_DIR/evidence/tc-7501-resume-facts.txt"

echo '===== block 5 (case line 250) ====='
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
echo "--- verify case line 273: Then** the resume answered running"
_out=$( grep -c '"state": "running"' "$RUN_DIR/evidence/tc-7501-resume.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 273 PASS expected=1"; else echo "VERIFY 273 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 274: And** the PO acks the waiting item on the next tick"
_out=$( grep -c '^resumed True$' "$RUN_DIR/evidence/tc-7501-resumed.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 274 PASS expected=1"; else echo "VERIFY 274 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo '===== block 6 (case line 278) ====='
export FACTORY_HOME
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" resume >/dev/null 2>&1 || true
sleep 2
"$FACTORY_HOME/bin/celestia" stop >/dev/null 2>&1 || true
rm -f "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl"
