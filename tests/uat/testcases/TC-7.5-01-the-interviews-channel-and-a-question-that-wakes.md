# TC-7.5-01: The `interviews` Channel opens at start, and a question wakes its Agent

Proves Story 7.5 acceptance criterion 1 (`epics.md:1890-1891`, FR-24, AD-3, AD-12): `control.start`
creates the public Factory Channel `interviews` with the five shared Agents as members and writes nothing
when the header exists; the Operations Director posts one interview question in it, and the target Agent's
inbox gains one `message` item and one wake. A question posted while the Factory is paused writes its item
and rings nobody.

**Status**: BLOCKED, run `tests/uat/run/2026-11-09-02`: 17 of 24 checks PASS and 7 FAIL, all from two
defects in this case's own tooling, now fixed. Every product leg held on live turns: the header, the
question's `message` item, one wake, the paused item with no wake, and the resume ack. A rerun confirms the
fixes. The earlier run `2026-11-08-01` was blocked by the guest's LiteLLM budget; see each run's
`summary.md` and the rounds in `spec-7-5-interviews.md`.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` and its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, five live sessions in the Factory's private tmux server
`-L celestia`. It needs a real `celestia start` with the User's GitHub App and keychain, and it spends
real Claude Code turns on the Agents the pause and the question wake. No scratch home: `control.start`
reads the Blueprint, the Claude Code pin and the deploy.

**Model mapping (test bed, not a product change)**: the profiles shipped on that product home name the
LiteLLM proxy ids `copilot-opus-5.5` and `copilot-sonnet-5.5` (`config/profiles/*.toml` in the installed
runtime and in the deployed copy), so a guest signed in to a Claude subscription answers
`model_not_found` on every turn. Before the run, add
`ANTHROPIC_DEFAULT_OPUS_MODEL=claude-opus-5-5` and `ANTHROPIC_DEFAULT_SONNET_MODEL=claude-sonnet-5-5`
to the `env` block of the guest's `~/.claude/settings.json`, so the families resolve to real models; back
the file up first and restore it after the run. The product repo, the deployed runtime and every profile
file stay untouched (run `2026-11-09-02`, attempt 1 and its repair).

**Harness gate**: Control YES — the case runs the real `celestia start`, the real `celestia channel post`
inside the Operations Director's own pane, and the real `celestia pause`/`resume`. Observation YES — the
Channel file, the target's inbox file and the PO's Claude Code transcript are read from disk, never from
the product's own report and never from a pane's scrollback, which keeps no wake line.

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

**Given** the PO Agent is idle  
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
```  
**Then** the Operations Director was idle with a finished turn before the line was typed (verify: `grep -c '^od-ready True$' "$RUN_DIR/evidence/tc-7501-od-ready.txt"` prints `1`; the file's `od-idle` and `od-turn-done` lines name which half failed when it is `False`)  
**And** the post answered one receiver, the PO (verify: `grep -c "^delivered \['po'\]$" "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`)  
**And** the Channel holds one `channel.message` with `topic` `interview`, addressed to the PO (verify: `grep -c '^topic interview$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^to po$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^message-id True$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`)  
**And** the PO's inbox holds one `message` item for that message, and it copies no text (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^item-kind message$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`, `grep -c '^item-copies-no-text True$' "$RUN_DIR/evidence/tc-7501-facts.txt"` prints `1`)  
**And** one wake reaches the PO between the item and its ack, and no other wake does (verify: `grep -c '^question-wake-id w-' "$RUN_DIR/evidence/tc-7501-wakes-question.txt"` prints `1`, `grep -c '^question-wakes 1$' "$RUN_DIR/evidence/tc-7501-wakes-question.txt"` prints `1`. The wake is the transcript's `[factory-wake id=w-<n>]` row; the pane keeps no such line)  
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
```  
**Then** the paused state is recorded (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["paused"])' "$FACTORY_HOME/gate/state/.factory/control.json"` prints `True`)  
**And** the PO took the pause notice and settled before the second question (verify: `grep -c '^settled True$' "$RUN_DIR/evidence/tc-7501-settle.txt"` prints `1`)  
**And** the second question wrote its item (verify: `grep -c '^second-items 1$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt"` prints `1`)  
**And** the item waits unacked while the Factory is paused (verify: `grep -c '^second-unacked True$' "$RUN_DIR/evidence/tc-7501-paused-facts.txt"` prints `1`)  
**And** no wake reaches the PO after the second item (verify: `grep -c '^paused-wakes 0$' "$RUN_DIR/evidence/tc-7501-wakes-paused.txt"` prints `1`)  
**And** the same transcript reader saw the pause notice's own wake, so the zero is not a reader that sees nothing (verify: `grep -c '^pause-wakes 1$' "$RUN_DIR/evidence/tc-7501-wakes-paused.txt"` prints `1`)  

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
# A deleted Channel leaves inbox items that point at its messages; the PO would read one and answer
# a conversation that no longer exists. Prune them, keeping every live message and every notice.
HARNESS="${HARNESS:-$(git -C "$RUN_DIR" rev-parse --show-toplevel)/tests/uat/harness/story-3-7}"
python3 "$HARNESS/prune-orphan-items.py" "$FACTORY_HOME/gate/state/.factory"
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
- Run `2026-11-09-02` fixed how the wake is observed. A pane capture cannot prove a wake: the TUI redraws
  and keeps no `[factory-wake …]` line, so the old counter read `0` while the PO had woken and acked. The
  wake is now read from the PO's transcript, where each doorbell is a user row with a `w-<n>` id, and the
  paused leg keeps the pause notice's own wake as its positive control.
- The same run fixed when the post is typed. `celestia start` answers while the sessions still boot, and a
  line typed during a turn is queued: wait for the OD to be `idle` with a finished turn, then wait for the
  answer file, and let the records carry the timing.
