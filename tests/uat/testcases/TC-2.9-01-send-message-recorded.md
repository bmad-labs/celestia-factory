# TC-2.9-01: A delivered `SendMessage` is recorded in its sorted `dm-` Channel

Proves Story 2.9 acceptance criterion 1 on a real runner: the `PostToolUse` hook of a registered session
reports a delivered `SendMessage`, the runner binds the sender from the socket's process tree (AD-2), maps the
receiver's display name to its fixed id with the active Term Set, and appends one `channel.message` with `via`
`send-message` to `channels/dm-<id-a>-<id-b>.jsonl`, ids sorted. The hook never denies and prints nothing.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-13`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-29/home`, served by the real `runner_app.py` from a
scratch copy of `runtime/` whose `config/` holds a filled `factory.toml`, the `teyvat` Term Set, the five
Profiles and the `python` preset's `quality.toml`, so the config loads. A stand-in `claude` at
`/tmp/cfuat-29/tools/claude/2.1.308/claude` answers `agents --json` with the registry's sessions, so the tick
keeps them and opens no `claude-agents` problem. The shell registers itself in `registry/sessions.json` with
`write-session.py`, so the hook's process tree binds to that session. No GitHub, no keychain, no product repo,
no Claude Code turn.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] No health problem is open (verify: `python3 -c 'import json,os,sys; p=sys.argv[1]; d=json.load(open(p)) if os.path.exists(p) else {"problems": []}; print([x["key"] for x in d["problems"]])' "$FACTORY_HOME/registry/health.json"` prints `[]`)
- [ ] The `dm-delivery-manager-review-lead` Channel does not exist (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl"`)

---

### TC-2.9-01: One `channel.message` with the sender bound and the name mapped

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/hook.message-sent.md`; `02-factory-records/channel.message.md`; `05-claude-code-integration/hooks.md` `PostToolUse`; `README.md` D24; `ARCHITECTURE-SPINE.md` AD-2, AD-3

**Given** a `delivery-manager` session is registered and no `SendMessage` was recorded yet  
**When** the `PostToolUse` hook reports a delivered message to the display name `Neuvillette`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  session=$(python3 "$RUN_DIR/read-session.py" delivery-manager)
  python3 - "$RUN_DIR/evidence/tc-2901-input.json" "$session" <<PY
import json, sys
json.dump(
    {
        "session_id": sys.argv[2],
        "cwd": "/tmp/cfuat-29",
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {
            "to": "Neuvillette",
            "message": "Finding 3 asks for a new audit table; can we move it to a new Story?",
        },
    },
    open(sys.argv[1], "w"),
)
PY
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use \
    < "$RUN_DIR/evidence/tc-2901-input.json" \
    > "$RUN_DIR/evidence/tc-2901-hook.json" 2> "$RUN_DIR/evidence/tc-2901-hook.err"
  echo "exit=$?" > "$RUN_DIR/evidence/tc-2901-hook.exit"
  cp "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl" \
    "$RUN_DIR/evidence/tc-2901-dm.jsonl"
  SESSION_PID=$$ "$FACTORY_HOME/bin/celestia" records tail \
    --record channel --channel dm-delivery-manager-review-lead --n 1 \
    > "$RUN_DIR/evidence/tc-2901-tail.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2901-tail.json"
'  
**Then** the hook exits 0 and answers nothing — verify: `cat "$RUN_DIR/evidence/tc-2901-hook.exit"` prints `exit=0`, and `test -s "$RUN_DIR/evidence/tc-2901-hook.json"; echo $?` prints `1`  
**And** the file `channels/dm-delivery-manager-review-lead.jsonl` holds one `channel.message` — verify: `cat "$RUN_DIR/evidence/tc-2901-dm.jsonl"` prints one line with `"kind":"channel.message"`  
**And** the writer is `runner`, `from` is `delivery-manager` and `to` is `["review-lead"]` — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["agent"], r["from"], r["to"])' "$RUN_DIR/evidence/tc-2901-dm.jsonl"` prints `runner delivery-manager ['review-lead']`  
**And** the message carries `via` `send-message`, `status` `open`, the topic and the whole text — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["via"], r["status"], r["topic"] == r["text"])' "$RUN_DIR/evidence/tc-2901-dm.jsonl"` prints `send-message open True`  
**And** Story 2.3's read answers the same line — verify: `head -1 "$RUN_DIR/evidence/tc-2901-tail.json"` carries `"channel": "dm-delivery-manager-review-lead"` and exit 0  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl"
# The runner keeps its request-id index in memory: restart it before this case runs again in the same home.
```

## Observed (2026-11-01)

1. The hook exited 0 with no stdout and no stderr. The runner appends the record; `hook.message-sent` answers
   `recorded: 1`, which the hook does not print.
2. The DM file held one line: `agent` `runner`, `from` `delivery-manager`, `to` `["review-lead"]`, `channel`
   `dm-delivery-manager-review-lead`, `via` `send-message`, `status` `open`, and the report's text as both
   `topic` and `text`.
3. `records tail --record channel --channel dm-delivery-manager-review-lead --n 1` answered the same line, so a
   DM Channel is readable with Story 2.3's command and needs no new read path.
