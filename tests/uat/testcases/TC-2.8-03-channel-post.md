# TC-2.8-03: `channel post` writes one message, one item per receiver, then rings

Proves Story 2.8 acceptance criterion 3 on a real runner: a member's `celestia channel post` appends one
`channel.message`, writes one `inbox.item` per receiver that points at the message id and copies no text, and
the runner's wake path runs after the item is written; a non-member is refused with `CF205`, and a ref that
is not a path or a link is refused with `CF101` or `CF103`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-12`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-28/home`, served by the real `runner_app.py`
(`--repo cfuat/uat28`), and the real `celestia` CLI at `$FACTORY_HOME/bin/celestia`. Shells register
themselves in `registry/sessions.json` with `write-session.py`, so the runner binds each caller by its process
tree (AD-2). The config is deliberately missing, so the runner serves the socket with health problem
`config`; the wake therefore stops at the pin gate, and the log line names the step.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] `lab-1-tc2803` and the validator's Lab inbox do not exist (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/tc2803.jsonl"` and `test ! -e "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/inbox.jsonl"`)

---

### TC-2.8-03: One message, one item per receiver, the wake attempt, and four refusals

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.channel.post.md`; `02-factory-records/channel.message.md`; `02-factory-records/inbox.item.md`; `05-claude-code-integration/wake.md`; `README.md` D24, D25

**Given** a Lab Channel is open and no session named `lab-1-validator` is registered  
**When** `lab-1-dev` posts to it, then the receiver reads its inbox and the Channel, then a non-member and three bad refs follow  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  python3 - "$FACTORY_HOME" <<PY
import json, sys
from pathlib import Path
path = Path(sys.argv[1]) / "registry/sessions.json"
document = json.loads(path.read_text())
document["sessions"] = [entry for entry in document["sessions"] if entry["agent_id"] != "lab-1-validator"]
path.write_text(json.dumps(document, indent=2) + "\n")
PY
  C="$FACTORY_HOME/bin/celestia"
  "$C" channel create > /dev/null 2>&1 <<JSON
{"request_id": "lab-1-dev:channel:lab-1-tc2803", "channel": "lab-1-tc2803", "visibility": "private", "members": ["lab-1-dev", "lab-1-validator"]}
JSON
  before=$(wc -l < "$RUN_DIR/evidence/runner.log")
  "$C" channel post > "$RUN_DIR/evidence/tc-2803-post.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:post:tc2803", "channel": "lab-1-tc2803", "to": ["lab-1-validator"], "topic": "test data", "text": "Which seed user do your holdout runs log in with?", "refs": ["docs/spec.md"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2803-post.json"
  sleep 1
  tail -n +$((before+1)) "$RUN_DIR/evidence/runner.log" \
    | grep -E "no session to wake|no wake" > "$RUN_DIR/evidence/tc-2803-wake-attempt.log"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-validator validator
  "$C" inbox > "$RUN_DIR/evidence/tc-2803-inbox-read.json" 2>&1 <<JSON
{}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2803-inbox-read.json"
  "$C" records tail --record channel --channel lab-1-tc2803 --n 1 \
    > "$RUN_DIR/evidence/tc-2803-tail.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2803-tail.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" architect architect
  "$C" channel post > "$RUN_DIR/evidence/tc-2803-non-member.json" 2>&1 <<JSON
{"request_id": "architect:post:tc2803", "channel": "lab-1-tc2803", "to": ["lab-1-dev"], "topic": "hi", "text": "hello"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2803-non-member.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$C" channel post > "$RUN_DIR/evidence/tc-2803-ref-newline.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:post:tc2803-nl", "channel": "lab-1-tc2803", "to": ["lab-1-validator"], "topic": "ref", "text": "see file", "refs": ["docs/spec.md\nfile body"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2803-ref-newline.json"
  python3 -c "import json; print(json.dumps({\"request_id\": \"lab-1-dev:post:tc2803-long\", \"channel\": \"lab-1-tc2803\", \"to\": [\"lab-1-validator\"], \"topic\": \"ref\", \"text\": \"see file\", \"refs\": [\"x\" * 2049]}))" \
    > "$RUN_DIR/evidence/tc-2803-ref-long-request.json"
  "$C" channel post < "$RUN_DIR/evidence/tc-2803-ref-long-request.json" \
    > "$RUN_DIR/evidence/tc-2803-ref-long.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2803-ref-long.json"
  "$C" channel post > "$RUN_DIR/evidence/tc-2803-ref-holdout.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:post:tc2803-holdout", "channel": "lab-1-tc2803", "to": ["lab-1-validator"], "topic": "ref", "text": "see file", "refs": [".ai-aftifacts/planning-artifacts/holdouts/checkout.md"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2803-ref-holdout.json"
'  
**Then** the post answers the message `record_id` and `delivered_to` `["lab-1-validator"]`, exit 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2803-post.json"`  
**And** the Channel file gains one `channel.message` with `from`, `to`, `topic`, `status` `open`, `via` `channel-post` and the ref — verify: `tail -1 "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/tc2803.jsonl"`  
**And** the validator's Lab inbox holds one `inbox.item` whose `ref` is the message id and whose fields hold no `text` — verify: `cat "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/inbox.jsonl"`  
**And** the runner rang for that item and the wake stopped because no live session exists — verify: `cat "$RUN_DIR/evidence/tc-2803-wake-attempt.log"` names `lab-1-validator` and says `no session to wake`  
**And** `celestia inbox` reads the item and acks it — verify: `head -1 "$RUN_DIR/evidence/tc-2803-inbox-read.json"` carries `"item": "message"` and the message id as `ref`, and `grep -c '"kind":"inbox.acked"'` on the inbox file prints `1`  
**And** `records tail --record channel --channel lab-1-tc2803 --n 1` answers the message whole — verify: `head -1 "$RUN_DIR/evidence/tc-2803-tail.json"` carries `"kind": "channel.message"` and exit 0  
**And** a non-member's post is refused with `CF205`, exit 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2803-non-member.json"` carries `"code": "CF205"` naming `lab-1-tc2803`  
**And** a ref with a line break is refused with `CF101` naming `refs`, exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2803-ref-newline.json"`  
**And** a 2049-character ref is refused with `CF101` naming `refs` and the limit, exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2803-ref-long.json"`  
**And** a holdout ref is refused with `CF103`, exit 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2803-ref-holdout.json"`  
**And** the four refusals wrote no message — verify: the Channel file holds exactly two lines, the header and the one message  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/tc2803.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/inbox.jsonl"
# The runner keeps its request-id index in memory: restart it before this case runs again in the same home.
```

## Observed (2026-11-01)

1. The post answered `record_id` `01a19479-d4ec-703a-9e1a-aaf07f25569c` and `delivered_to`
   `["lab-1-validator"]`, exit 0. The Lab Channel held the header and one `channel.message` with `from`
   `lab-1-dev`, `to` `["lab-1-validator"]`, `topic` `test data`, `status` `open`, `via` `channel-post`, `refs`
   `["docs/spec.md"]`.
2. The validator's item is in `labs/lab-1/agents/lab-1-validator/inbox.jsonl`, kind `inbox.item`, `item`
   `message`, `ref` `01a19479-d4ec-703a-9e1a-aaf07f25569c`, `summary` `New message in lab-1-tc2803 from
   lab-1-dev: test data`, and it holds no `text`.
3. The runner log shows `lab-1-validator: no session to wake` at 07:19:34,767, 2 ms after the item write at
   07:19:34,765: the wake ran after the commit, through the real `WakeAgentCommand`, and stopped because no
   live session exists.
4. `celestia inbox` as `lab-1-validator` answered the item and wrote one `inbox.acked`.
   `records tail --record channel --channel lab-1-tc2803 --n 1` answered the message whole, so a Lab Channel
   is readable with Story 2.3's command.
5. The non-member answered `CF205` "You are not a member of lab-1-tc2803; ask its owner to add you", exit 3.
   The newline ref answered `CF101` "refs: a ref holds a line break; give the path or the link, never the file
   body", the 2049-character ref answered `CF101` "refs: a ref is 2049 characters; the limit is 2048", both
   exit 2; the holdout ref answered `CF103`, exit 3. The Channel file kept two lines.
