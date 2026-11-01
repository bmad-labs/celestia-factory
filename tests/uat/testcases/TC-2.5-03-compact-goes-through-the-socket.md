# TC-2.5-03: The checkpoint arrives and `/compact` goes through the messaging socket

Proves Story 2.5 acceptance criterion 3, first half, on a real runner: when the checkpoint exists and the
session is idle, the runner sends `compaction.md`'s focus note as one user turn on the session's
`$CLAUDE_CODE_MESSAGING_SOCKET`, and the state moves to `compact-sent` naming that checkpoint.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01, plus `socket-listener.py`
bound to `/tmp/cfuat-25/msg.sock`, which records every line a socket receives. The registry entry of `po`
carries that path as its `messaging_socket`, so the runner's first rung is the socket. The checkpoint is
written by the real `celestia handover write --scope checkpoint`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock`
- [ ] The socket listener runs (verify: `test -S /tmp/cfuat-25/msg.sock`)
- [ ] The session's state is not already at `compact-sent` (verify: the seed below writes it)

---

### TC-2.5-03: One socket line with the focus note

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" step 2 and "The focus note is fixed text plus the checkpoint id"; `05-claude-code-integration/wake.md` "The `/compact` line itself also goes through steps 1 and 3"; `04-egress-api/tmux.md` "Compact by keys"

**Given** a `po` session registered `idle` with the listener's socket, a checkpoint note on disk, and a state at `checkpoint-requested`  
**When** the next tick sees the checkpoint  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/socket-listener.py" /tmp/cfuat-25/msg.sock "$RUN_DIR/evidence/tc-2503-socket-lines.txt" &
  sleep 1
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z /tmp/cfuat-25/msg.sock
  session=$(python3 "$RUN_DIR/session-id.py" po)
  "$FACTORY_HOME/bin/celestia" handover write --request-id po:checkpoint:uat-4 --scope checkpoint --text "## Doing
- merging 1-2; waiting for the merge outcome" > "$RUN_DIR/evidence/tc-2503-checkpoint.json"
  checkpoint=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))[\"data\"][\"record_id\"])" "$RUN_DIR/evidence/tc-2503-checkpoint.json")
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 425000
  python3 "$RUN_DIR/seed-state.py" "$session" checkpoint-requested 0
  wc -c < "$RUN_DIR/evidence/typed.txt" > "$RUN_DIR/evidence/tc-2503-typed-before.txt"
  sleep 14
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2503-state.json"
  wc -c < "$RUN_DIR/evidence/typed.txt" > "$RUN_DIR/evidence/tc-2503-typed-after.txt"
'  
**Then** the listener recorded one user turn whose content is the focus note for that checkpoint — verify: `python3 -c "import json,sys; line=json.loads(open(sys.argv[1]).readline()); print(line['message']['content'])" "$RUN_DIR/evidence/tc-2503-socket-lines.txt"` starts with `/compact Keep the current task, open threads and decisions in progress.` and names the record id twice  
**And** the message is one user turn of the socket protocol — verify: the same line prints `user` for `type` and `message.role`  
**And** the state names `compact-sent` and that checkpoint — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d['phase'], d['last_checkpoint_id'])" "$RUN_DIR/evidence/tc-2503-state.json"` prints `compact-sent <the record id>`  
**And** nothing was typed, because the socket took the line — verify: `cmp -s "$RUN_DIR/evidence/tc-2503-typed-before.txt" "$RUN_DIR/evidence/tc-2503-typed-after.txt"; echo $?` prints `0`  

**Cleanup**:
```bash
pkill -f "socket-listener.py /tmp/cfuat-25/msg.sock"
rm -f /tmp/cfuat-25/msg.sock "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json" \
      "$FACTORY_HOME/registry/doorbell/po.bell"
```

## Observed (2026-11-01)

1. The listener recorded `{"type": "user", "message": {"role": "user", "content": "/compact Keep the
   current task, open threads and decisions in progress. The full state is in checkpoint
   01a1953f-e0cf-7179-80be-737ad3e66545 (celestia records show --record handover --id
   01a1953f-e0cf-7179-80be-737ad3e66545)."}}`.
2. The state held `phase: compact-sent` and that record id as `last_checkpoint_id`.
3. The typed file kept its size, so the socket rung was the one that landed.
