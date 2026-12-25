# TC-2.5-03: The checkpoint arrives and `/compact` is typed at once

Proves Story 2.5 acceptance criterion 3 on a real runner: when the checkpoint exists and the session is idle,
the runner types `compaction.md`'s focus note through the gated `send-keys` in the next tick, sends nothing over
the messaging socket, and moves the state to `compact-sent` naming that checkpoint.

**Status**: PASS (2026-12-25, `tests/uat/run/2026-12-25-01`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01, plus one private tmux window whose
pane runs `stand-in-session.py`: it prints `❯ ` and appends every line it receives to `$RUN_DIR/evidence/typed.txt`.
The scripts are in `tests/uat/run/2026-11-01-18/`; copy them to `$RUN_DIR`. `socket-listener.py` is bound to the session's messaging socket, so a line sent the old way is observable too. No
human is attached to the private server, so the 5-minute key gate is open.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock`
- [ ] The `Nahida` window of the private server exists, recorded in `$RUN_DIR/evidence/tc-2503-window.txt`
- [ ] The socket listener runs (verify: `test -S /tmp/cfuat-25/msg.sock`)

---

### TC-2.5-03: One typed focus note and an empty socket

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" step 2; `04-egress-api/tmux.md` "Compact by keys"; `05-claude-code-integration/wake.md` "Gates before any step"

**Given** a `po` session registered `idle` with the listener's socket, a checkpoint note on disk, and a state at `checkpoint-requested`  
**When** the next ticks see the checkpoint  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/socket-listener.py" /tmp/cfuat-25/msg.sock "$RUN_DIR/evidence/tc-2503-socket-lines.txt" > /dev/null 2>&1 &
  sleep 1
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z /tmp/cfuat-25/msg.sock
  session=$(python3 "$RUN_DIR/session-id.py" po)
  "$FACTORY_HOME/../bin/celestia" handover write --request-id po:checkpoint:uat-4 --scope checkpoint --text "## Doing
- merging 1-2; waiting for the merge outcome" > "$RUN_DIR/evidence/tc-2503-checkpoint.json"
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 425000
  : > "$RUN_DIR/evidence/typed.txt"
  python3 "$RUN_DIR/seed-state.py" "$session" checkpoint-requested 0
  "$RUN_DIR/../../harness/wait_until.sh" 60 1 -- grep -q compact-sent "$FACTORY_HOME/meter/$session.state.json"
  cp "$RUN_DIR/evidence/typed.txt" "$RUN_DIR/evidence/tc-2503-typed.txt"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2503-state.json"
  tmux -L celestia capture-pane -p -t "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" -S -4 > "$RUN_DIR/evidence/tc-2503-pane.txt"
  cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-2503-health.json" 2>/dev/null || true
'  
```
**Then** the pane received the focus note within 60 s — verify: `cat "$RUN_DIR/evidence/tc-2503-typed.txt"` holds `/compact`, then `Keep the current task, open threads and decisions in progress.` and the record id of `tc-2503-checkpoint.json`  
**And** nothing went over the socket — verify: `test ! -s "$RUN_DIR/evidence/tc-2503-socket-lines.txt"; echo $?` prints `0`  
**And** the state names `compact-sent` and that checkpoint — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d['phase'], d['last_checkpoint_id'])" "$RUN_DIR/evidence/tc-2503-state.json"` prints `compact-sent <the record id>`  
**And** no `compaction:po` problem is open yet, because its 3 minutes have not passed — verify: `grep -c compaction:po "$RUN_DIR/evidence/tc-2503-health.json"` prints `0`, or the file is absent  

**Cleanup**:
```bash
pkill -f "socket-listener.py /tmp/cfuat-25/msg.sock"
rm -f /tmp/cfuat-25/msg.sock "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json"
```
