# TC-2.8-02: `channel add-member` follows the owner and public rules

Proves Story 2.8 acceptance criterion 2 on a real runner: the owner may add anyone, any Agent may add itself
to a `public` Channel, and every other add is refused with `CF201`; an unknown Channel is `CF102`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-12`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-28/home`, served by the real `runner_app.py`
(`--repo cfuat/uat28`), and the real `celestia` CLI at `$FACTORY_HOME/bin/celestia`. Each shell registers
itself in `registry/sessions.json` with `write-session.py`, so the runner binds the caller by its process tree
(AD-2). The config is deliberately missing, so the runner serves the socket with health problem `config`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] Neither `tc-2802-public` nor `lab-1-tc2802` exists (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/tc-2802-public.jsonl"` and `test ! -e "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/tc2802.jsonl"`)

---

### TC-2.8-02: The owner adds, a public Channel lets an Agent join itself, the rest are refused

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.channel.add-member.md`; `02-factory-records/channel.member-added.md`; `README.md` D24

**Given** a shell is registered as `po`  
**When** it opens a public Channel, then a Lab owner adds a shared Agent, a shared Agent joins the public Channel itself, and four bad adds follow  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  C="$FACTORY_HOME/bin/celestia"
  "$C" channel create > /dev/null 2>&1 <<JSON
{"request_id": "po:channel:tc-2802-public", "channel": "tc-2802-public", "visibility": "public", "members": ["po"]}
JSON
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$C" channel create > /dev/null 2>&1 <<JSON
{"request_id": "lab-1-dev:channel:lab-1-tc2802", "channel": "lab-1-tc2802", "visibility": "private", "members": ["lab-1-dev", "lab-1-validator"]}
JSON
  "$C" channel add-member > "$RUN_DIR/evidence/tc-2802-owner-add.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:channel-join:architect", "channel": "lab-1-tc2802", "member": "architect"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2802-owner-add.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" architect architect
  "$C" channel add-member > "$RUN_DIR/evidence/tc-2802-self-join.json" 2>&1 <<JSON
{"request_id": "architect:channel-join:tc-2802-public", "channel": "tc-2802-public", "member": "architect"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2802-self-join.json"
  "$C" channel add-member > "$RUN_DIR/evidence/tc-2802-private.json" 2>&1 <<JSON
{"request_id": "architect:channel-join:lab-1-tc2802", "channel": "lab-1-tc2802", "member": "architect"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2802-private.json"
  "$C" channel add-member > "$RUN_DIR/evidence/tc-2802-other.json" 2>&1 <<JSON
{"request_id": "architect:channel-join:review-lead", "channel": "tc-2802-public", "member": "review-lead"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2802-other.json"
  "$C" channel add-member > "$RUN_DIR/evidence/tc-2802-unknown.json" 2>&1 <<JSON
{"request_id": "architect:channel-join:nope", "channel": "nope", "member": "architect"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2802-unknown.json"
'  
**Then** the owner adds the shared Agent and exits 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2802-owner-add.json"` carries `"code": "CF000"` and a `record_id`, `tail -1` prints `exit=0`  
**And** the Lab Channel gains `channel.member-added` with `member` `architect`, written by `lab-1-dev` — verify: `tail -1 "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/tc2802.jsonl"`  
**And** an Agent adds itself to the public Channel and exits 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2802-self-join.json"` carries `"code": "CF000"`, and `tail -1 "$FACTORY_HOME/gate/state/.factory/channels/tc-2802-public.jsonl"` carries `"member":"architect"`  
**And** an Agent joining a private Channel it does not own is refused with `CF201`, exit 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2802-private.json"` carries `"code": "CF201"` and `tail -1` prints `exit=3`  
**And** a non-owner adding another Agent to a public Channel is refused with `CF201`, exit 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2802-other.json"` carries `"code": "CF201"` and `tail -1` prints `exit=3`  
**And** an unknown Channel is refused with `CF102`, exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2802-unknown.json"` carries `"code": "CF102"` naming `nope`, `tail -1` prints `exit=2`  
**And** the three refusals wrote no line — verify: each file holds one `channel.created` line and one or two `channel.member-added` lines only  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/channels/tc-2802-public.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/tc2802.jsonl"
```

## Observed (2026-11-01)

1. `lab-1-dev` added `architect` to its private Lab Channel: `record_id`
   `01a19478-a505-76bb-a0c8-91e604a8e01e` and exit 0; the file gained `channel.member-added` with `agent`
   `lab-1-dev`, `channel` `lab-1-tc2802`, `member` `architect`.
2. `architect` added itself to `tc-2802-public`: `record_id` `01a19478-a581-7460-879a-7deed3e127d0` and
   exit 0; the public file gained `channel.member-added` with `agent` `architect`.
3. `architect` joining `lab-1-tc2802` was refused `CF201` "Only the Channel owner may add another Agent; an
   Agent may add itself to a public Channel", exit 3, and wrote nothing. `architect` adding `review-lead` to
   the public Channel was refused the same way, exit 3. `nope` answered `CF102` "No Channel named nope; create
   it first", exit 2.
