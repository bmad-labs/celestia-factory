# TC-2.8-01: `channel create` writes the header in the right folder

Proves Story 2.8 acceptance criterion 1 on a real runner: `celestia channel create` writes `channel.created`
as the first line with its members and visibility, puts a Channel whose members all belong to Lab `1` in
`.factory/labs/lab-1/channels/` with the prefix dropped, refuses a name and a member set that disagree with
`CF101`, and refuses a name another request already opened with `CF302`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-12`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-28/home`, served by the real `runner_app.py`
(`--repo cfuat/uat28`), and the real `celestia` CLI at `$FACTORY_HOME/bin/celestia`. Each shell registers
itself in `registry/sessions.json` with `write-session.py`, so the runner binds the caller by its process tree
(AD-2). The config is deliberately missing, so the runner serves the socket with health problem `config`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] No `team-room` or Lab Channel file exists (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/team-room.jsonl"` and `test ! -e "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/general.jsonl"`)

---

### TC-2.8-01: A shared Channel, a Lab Channel, and three refusals

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.channel.create.md`; `02-factory-records/channel.created.md`; `README.md` D24; `ARCHITECTURE-SPINE.md` AD-2

**Given** a shell is registered as `po`  
**When** it creates a public shared Channel and a private Lab Channel, then sends three bad creates  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  C="$FACTORY_HOME/bin/celestia"
  "$C" channel create > "$RUN_DIR/evidence/tc-2801-create-shared.json" 2>&1 <<JSON
{"request_id": "po:channel:team-room", "channel": "team-room", "visibility": "public", "members": ["po", "architect"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2801-create-shared.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$C" channel create > "$RUN_DIR/evidence/tc-2801-create-lab.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:channel:lab-1-general", "channel": "lab-1-general", "visibility": "private", "members": ["lab-1-dev", "lab-1-validator"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2801-create-lab.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$C" channel create > "$RUN_DIR/evidence/tc-2801-taken.json" 2>&1 <<JSON
{"request_id": "po:channel:team-room-again", "channel": "team-room", "visibility": "public", "members": ["po"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2801-taken.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$C" channel create > "$RUN_DIR/evidence/tc-2801-no-prefix.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:channel:standup", "channel": "standup", "visibility": "private", "members": ["lab-1-dev", "lab-1-validator"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2801-no-prefix.json"
  "$C" channel create > "$RUN_DIR/evidence/tc-2801-mixed.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:channel:lab-1-mixed", "channel": "lab-1-mixed", "visibility": "private", "members": ["lab-1-dev", "po"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2801-mixed.json"
'  
**Then** each good create answers a `record_id` and exits 0 — verify: `head -1` of `tc-2801-create-shared.json` and `tc-2801-create-lab.json` carries `"status": "ok", "code": "CF000"` and a `record_id`, and `tail -1` prints `exit=0`  
**And** `.factory/channels/team-room.jsonl` opens with `channel.created`, `members` `["po","architect"]`, `visibility` `public`, `agent` `po` — verify: `head -1 "$FACTORY_HOME/gate/state/.factory/channels/team-room.jsonl"`  
**And** the Lab Channel is `.factory/labs/lab-1/channels/general.jsonl`, with the `lab-1-` prefix dropped and `agent` `lab-1-dev` — verify: `head -1 "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/general.jsonl"`, and `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/lab-1-general.jsonl"`  
**And** a second create of `team-room` is refused with `CF302`, exit 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2801-taken.json"` carries `"code": "CF302"`, `tail -1` prints `exit=3`, and the file still holds one line  
**And** a name without the Lab prefix is refused with `CF101` naming `channel`, exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2801-no-prefix.json"` carries `"code": "CF101"` and `channel:`, `tail -1` prints `exit=2`, and `standup.jsonl` exists nowhere  
**And** a prefix with a shared member is refused with `CF101` naming `channel`, exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2801-mixed.json"` carries `"code": "CF101"` and `drop the prefix`, `tail -1` prints `exit=2`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/channels/team-room.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/general.jsonl"
```

## Observed (2026-11-01)

1. The shared create answered `record_id` `01a19476-42bc-7314-9416-a9aec1a63090`, exit 0; the Lab create
   answered `01a19476-5590-74d8-939d-f3793c8b7669`, exit 0.
2. `channels/team-room.jsonl` holds one line: `channel.created`, `agent` `po`, `owner` `po`, `visibility`
   `public`, `members` `["po","architect"]`.
3. `labs/lab-1/channels/general.jsonl` holds one line: `channel.created`, `agent` `lab-1-dev`, `owner`
   `lab-1-dev`, `visibility` `private`, `members` `["lab-1-dev","lab-1-validator"]`; no
   `channels/lab-1-general.jsonl` exists.
4. The second `team-room` create answered `CF302` "A Channel named team-room exists; join it or choose another
   name", exit 3, and the file kept one line.
5. `standup` with Lab members answered `CF101` "channel: every member is in lab-1; name the Channel
   lab-1-<name> so its file stays in that Lab's folder", exit 2. `lab-1-mixed` with `po` answered `CF101`
   "channel: the name puts the file in lab-1, but not every member is in lab-1; drop the prefix", exit 2.
   Neither wrote a file.
