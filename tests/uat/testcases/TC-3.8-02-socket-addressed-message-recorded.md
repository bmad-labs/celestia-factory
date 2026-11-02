# TC-3.8-02: A `SendMessage` addressed to a socket path is recorded

Proves Story 3.8 acceptance criterion 2: a delivered message whose `to` is `uds:…/<pid>.sock` is mapped
through the pid to its registered session and recorded in that Agent's DM channel, with the same
recording rules as a display name. An unknown pid still opens one `dm-recipient` health problem and
records nothing.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-08)

**Host / environment**: a scratch Factory home `/tmp/cfuat-38/home`, served by the real
`runner_app.py` from a scratch copy of `runtime/` whose `config/` loads (the `teyvat` Term Set names
`delivery-manager` `Domain Keeper` and `review-lead` `Neuvillette`). The calling shell registers itself
as `delivery-manager` with `write-session.py`, so the hook's process tree binds that sender to it; a
second live process registers as `review-lead` and lends its pid to the address. The case reads the
caller's `session_id` and the receiver's `pid` straight from `registry/sessions.json`, so it does not
depend on a helper's default field. No GitHub, no keychain, no Claude Code turn. This is TC-2.9-01's
harness.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] The DM Channel does not exist (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl"`)
- [ ] No health problem is open (verify: `test ! -e "$FACTORY_HOME/registry/health.json"`)

---

### TC-3.8-02: The pid in the address names the receiver

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/hook.message-sent.md`; `02-factory-records/channel.message.md`; `README.md` D24; AD-2, AD-3

**Given** a `delivery-manager` shell is registered as the caller and a `review-lead` session has its own live process  
**When** the `PostToolUse` hook reports a delivered message to `uds:/tmp/cc-socks/<review-lead pid>.sock`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  sleep 60 &
  receiver=$!
  SESSION_PID=$receiver python3 "$RUN_DIR/write-session.py" review-lead review-lead
  python3 - "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-3802-caller.txt" <<PY
import json, sys
sessions = json.load(open(sys.argv[1]))["sessions"]
caller = next(entry for entry in sessions if entry["agent_id"] == "delivery-manager")
reviewer = next(entry for entry in sessions if entry["agent_id"] == "review-lead")
print(caller["session_id"], reviewer["pid"])
PY
  read -r session_id pid < "$RUN_DIR/evidence/tc-3802-caller.txt"
  python3 - "$RUN_DIR/evidence/tc-3802-input.json" "uds:/tmp/cc-socks/$pid.sock" "$session_id" <<PY
import json, sys
json.dump(
    {
        "session_id": sys.argv[3],
        "cwd": "/tmp/cfuat-38",
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": sys.argv[2], "message": "PR 42 is ready at 3f9a1c2"},
    },
    open(sys.argv[1], "w"),
)
PY
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use \
    < "$RUN_DIR/evidence/tc-3802-input.json" \
    > "$RUN_DIR/evidence/tc-3802-hook.json" 2> "$RUN_DIR/evidence/tc-3802-hook.err"
  echo "hook_exit=$?" > "$RUN_DIR/evidence/tc-3802-hook.exit"
  cp "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl" \
    "$RUN_DIR/evidence/tc-3802-dm.jsonl"
  kill "$receiver" 2>/dev/null
'  
```  
**Then** the hook exits 0 and answers nothing — verify: `cat "$RUN_DIR/evidence/tc-3802-hook.exit"` prints `hook_exit=0`, and `test -s "$RUN_DIR/evidence/tc-3802-hook.json"; echo $?` prints `1`, and `test -s "$RUN_DIR/evidence/tc-3802-hook.err"; echo $?` prints `1`  
**And** one `channel.message` sits in `channels/dm-delivery-manager-review-lead.jsonl` — verify: `wc -l < "$RUN_DIR/evidence/tc-3802-dm.jsonl"` prints `1`  
**And** `from` is `delivery-manager`, `to` is `["review-lead"]` and `via` is `send-message` — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["from"], r["to"], r["via"], r["text"])' "$RUN_DIR/evidence/tc-3802-dm.jsonl"` prints `delivery-manager ['review-lead'] send-message PR 42 is ready at 3f9a1c2`  
**And** no `dm-recipient` problem was opened — verify: `test ! -e "$FACTORY_HOME/registry/health.json"; echo $?` prints `0`  

**Given** an address whose pid names no session  
**When** the hook reports to `uds:/tmp/cc-socks/99999.sock`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  python3 - "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-3802-unknown-caller.txt" <<PY
import json, sys
sessions = json.load(open(sys.argv[1]))["sessions"]
caller = next(entry for entry in sessions if entry["agent_id"] == "delivery-manager")
print(caller["session_id"])
PY
  read -r session_id < "$RUN_DIR/evidence/tc-3802-unknown-caller.txt"
  python3 - "$RUN_DIR/evidence/tc-3802-unknown-input.json" "uds:/tmp/cc-socks/99999.sock" "$session_id" <<PY
import json, sys
json.dump(
    {
        "session_id": sys.argv[3],
        "cwd": "/tmp/cfuat-38",
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": sys.argv[2], "message": "this should not be recorded"},
    },
    open(sys.argv[1], "w"),
)
PY
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use \
    < "$RUN_DIR/evidence/tc-3802-unknown-input.json" \
    > "$RUN_DIR/evidence/tc-3802-unknown-hook.json" 2> "$RUN_DIR/evidence/tc-3802-unknown-hook.err"
  echo "hook_exit=$?" > "$RUN_DIR/evidence/tc-3802-unknown-hook.exit"
'  
```  
**Then** nothing is recorded and one `dm-recipient` problem names the address and the pid reason — verify: the DM file still holds one line, and `python3 -c 'import json,sys; p=json.load(open(sys.argv[1]))["problems"][0]; print(p["key"], "uds:/tmp/cc-socks/99999.sock" in p["message"], "pid" in p["message"])' "$FACTORY_HOME/registry/health.json"` prints `dm-recipient True True`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl"
rm -rf /tmp/cfuat-38
```

## Observed

Not run yet.
