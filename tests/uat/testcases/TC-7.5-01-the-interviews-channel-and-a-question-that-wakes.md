# TC-7.5-01: The `interviews` Channel opens at start, and a question wakes its Agent

Proves Story 7.5 acceptance criterion 1 (`epics.md:1890-1891`, FR-24, AD-3, AD-12): `control.start`
creates the public Factory Channel `interviews` with the five shared Agents as members and writes nothing
when the header exists; the Operations Director posts one interview question in it, and the target Agent's
inbox gains one `message` item and one wake. A question posted while the Factory is paused writes its item
and rings nobody.

**Status**: BLOCKED, run `tests/uat/run/2026-11-08-01`: 7 of 22 checks PASS and 1 FAILS on a case defect
that is now fixed; 14 could not run. The guest's LiteLLM key is over budget (`429 Budget has been
exceeded!`), so no Agent turn ran, the Operations Director's queued post never executed, and the live legs
never happened. The header, the pause record and the resume answer are correct. A rerun needs a funded key.
See that run's `summary.md` and the round in `spec-7-5-interviews.md`.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` and its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, five live sessions in the Factory's private tmux server
`-L celestia`. It needs a real `celestia start` with the User's GitHub App and keychain, and it spends
real Claude Code turns on the Agents the pause and the question wake. No scratch home: `control.start`
reads the Blueprint, the Claude Code pin and the deploy.

**Harness gate**: Control YES — the case runs the real `celestia start`, the real `celestia channel post`
inside the Operations Director's own pane, and the real `celestia pause`/`resume`. Observation YES — the
Channel file, the target's inbox file and the wake line are read from disk and from the pane, never from
the product's own report.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PRODUCT_ROOT` names the product repo and `FACTORY_HOME` its Factory home (verify: `test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"; echo $?` prints `0`)  
- [ ] The Factory is not running, so this case's own `start` is the one that opens the Channel (verify: `"$FACTORY_HOME/bin/celestia" status` prints `The Factory runner is not running; run the command again in a minute`; `launchctl print "gui/$(id -u)/dev.celestia.bmad-labs-celestia-factory-test.runner"` fails with `Could not find service`; `test ! -S "$FACTORY_HOME/registry/runner.sock" && echo no-socket` prints `no-socket`). `celestia stop` boots the launchd job out, so `status` has no runner to read; `Stopped. No Agent runs.` is the summary the runner itself prints while it is up and no Agent runs  
- [ ] No `interviews` Channel exists yet, because no earlier start of this build wrote one (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" && echo no-interviews` prints `no-interviews`)  
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-7.5-01: The Channel, the question, one item, one wake, and no wake while paused

**Priority**: Critical
**Design Ref**: `02-factory-records/channel.created.md`; `02-factory-records/channel.message.md` (the
`interview` topic); `02-factory-records/inbox.item.md`; `03-ingress-api/rpc/agent.channel.post.md`;
`shared/domain/rules/wake_policy.py` `may_wake`; AD-3, AD-12; Story 7.5 AC 1, Story 1.14

**Given** the Factory is stopped and no `interviews` Channel exists  
**When** the User runs `celestia start <blueprint path>`  
```bash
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
```  
**Then** the start answered with its success line (verify: `grep -Ec '^Started on .*\. Agents running: ' "$RUN_DIR/evidence/tc-7501-start.txt"` prints `1`. `celestia start` without `--json` prints the presenter's plain text, never the response object, so `"status": "ok"` cannot appear)  
**And** `channels/interviews.jsonl` holds one `channel.created` line (verify: `grep -c '^created 1$' "$RUN_DIR/evidence/tc-7501-channel.txt"` prints `1`)  
**And** the line names `interviews`, owner `operations-director`, `public`, and the five shared Agents (verify: `grep -c '^channel interviews$' "$RUN_DIR/evidence/tc-7501-channel.txt"` prints `1`, `grep -c '^owner operations-director$' "$RUN_DIR/evidence/tc-7501-channel.txt"` prints `1`, `grep -c '^visibility public$' "$RUN_DIR/evidence/tc-7501-channel.txt"` prints `1`, `grep -c '^members po,architect,delivery-manager,review-lead,operations-director$' "$RUN_DIR/evidence/tc-7501-channel.txt"` prints `1`)  
**And** the writer is the runner, not an Agent (verify: `grep -c '^writer runner$' "$RUN_DIR/evidence/tc-7501-channel.txt"` prints `1`)  

**Given** the PO Agent is idle and its wake line count is recorded  
```bash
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
```  
**Then** the registry names the PO as `idle` (verify: `grep -c '^po-idle True$' "$RUN_DIR/evidence/tc-7501-po-idle.txt"` prints `1`, and the block's registry line holds `('po', 'idle')`)  

**When** the Operations Director asks one question in `interviews`, from its own pane  
```bash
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
```  
**Then** the post answered one receiver, the PO (verify: `grep -c "^delivered \['po'\]$" "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`)  
**And** the Channel holds one `channel.message` with `topic` `interview`, addressed to the PO (verify: `grep -c '^topic interview$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^to po$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^message-id True$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`)  
**And** the PO's inbox holds one `message` item for that message, and it copies no text (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^item-kind message$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^item-copies-no-text True$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`)  
**And** one wake reaches the PO's tab (verify: `tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'factory-wake'` prints one more than `cat "$RUN_DIR/evidence/tc-7501-po-wakes-before.txt"`)  
**And** the PO works and acks that item, so the live wake path held (verify: `grep -c '^item-acked 1$' "$RUN_DIR/evidence/tc-7501-ack.txt"` prints `1`. The count names this item's id, so an ack from an earlier session does not count)  

**When** the Factory pauses, the PO settles, and a second question is posted to the same Agent  
```bash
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
```  
**Then** the paused state is recorded (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["paused"])' "$FACTORY_HOME/gate/state/.factory/control.json"` prints `True`)  
**And** the PO took the pause notice and settled before the baseline (verify: `grep -c '^settled True$' "$RUN_DIR/evidence/tc-7501-settle.txt"` prints `1`)  
**And** the second question wrote its item (verify: `grep -c '^second-items 1$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt"` prints `1`)  
**And** the item waits unacked while the Factory is paused (verify: `grep -c '^second-unacked True$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt"` prints `1`)  
**And** no wake reaches the PO's tab (verify: `grep -c '^wake-delta 0$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt"` prints `1`)  

**When** the Factory resumes  
```bash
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
```  
**Then** the resume answered `running` (verify: `grep -c '"state": "running"' "$RUN_DIR/evidence/tc-7501-resume.json"` prints `1`)  
**And** the PO acks the waiting item on the next tick (verify: `grep -c '^resumed True$' "$RUN_DIR/evidence/tc-7501-resumed.txt"` prints `1`. The value is computed after the wait, so a timeout reads `resumed False`, not a pass)  

**Cleanup**:
```bash
export FACTORY_HOME
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" resume >/dev/null 2>&1 || true
sleep 2
"$FACTORY_HOME/bin/celestia" stop >/dev/null 2>&1 || true
rm -f "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl"
```

---

## Notes for the run

- The pause leg proves the Story 1.14 gate on a real interview: `wake_policy.may_wake` rings nobody while
  the Factory is paused unless the item is a `notice`, so the second question waits unacked and the tab's
  count does not move. The resume leg proves the item was waiting, not lost. The baseline waits for the
  PO to take the pause's own `notice` first: `control.pause` sends one to every Agent and it rings the
  pane, so counting before that settle would put the pause's wake inside the paused leg.
- `celestia channel post` refuses a caller that is not a bound session (`CF207`, "This process is not
  inside a session the Factory runner started"), so the post runs in the Operations Director's own pane,
  the same way TC-2.8-05 posts from the Delivery Manager's pane. `CF201` is the Role refusal, a different
  check.
- The live answer — the PO posting one reply with `reply_to` naming the question — is TC-7.5-02's blocked
  leg, not this case's subject. This case ends at the item and the wake.
- Run `2026-11-08-01` fixed four counting defects here: the start is checked on its plain success line, the
  settle predicate counts only the pause's own notice, the ack counts only the ack naming this message's
  item, and the resume flag is computed after the wait. Every count now names the one item or the one pause
  it is about, because the live inbox carries the history of earlier runs.
