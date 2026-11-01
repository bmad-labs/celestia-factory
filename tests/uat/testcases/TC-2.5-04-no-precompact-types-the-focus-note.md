# TC-2.5-04: With no `PreCompact` report in 30 s the focus note is typed through the gates

Proves Story 2.5 acceptance criterion 3, second half, on a real runner: a socket line that starts no
compaction falls back to the gated `send-keys` 30 s later, and the four gates of the wake path (no human
key press in 5 min, no pane mode, no draft, no hold) decide whether the line is typed.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01, plus one private tmux
window whose pane runs `stand-in-session.py`: it prints `❯ ` and appends every line it receives to
`$RUN_DIR/evidence/typed.txt`, so `capture-pane` reads as an empty prompt and a typed line is observable.
The session has no `messaging_socket`, so the socket rung cannot land. No human is attached to the private
server, so the 5-minute key gate is open.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock`
- [ ] The `Nahida` window of the private server exists, recorded in `$RUN_DIR/evidence/tc-2503-window.txt` (verify: `tmux -L celestia list-windows -t factory -F '#{window_id}'` lists it)
- [ ] The typed file starts empty for this case (verify: `: > "$RUN_DIR/evidence/typed.txt"`)

---

### TC-2.5-04: One typed focus note after the socket stayed silent

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` "Flow" step 2 (`with no PreCompact report (trigger manual) in 30 s → gated send-keys`); `04-egress-api/tmux.md` "Compact by keys"; `05-claude-code-integration/wake.md` "Gates before any step"

**Given** a `po` session registered `idle`, no messaging socket, a checkpoint note on disk and a state at `checkpoint-requested`  
**When** the tick sends `/compact` and the next 30 s pass with no `PreCompact` report  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z
  session=$(python3 "$RUN_DIR/session-id.py" po)
  "$FACTORY_HOME/bin/celestia" handover write --request-id po:checkpoint:uat-5 --scope checkpoint --text "## Doing
- merging 1-2; waiting for the merge outcome" > "$RUN_DIR/evidence/tc-2504-checkpoint.json"
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 425000
  python3 "$RUN_DIR/seed-state.py" "$session" checkpoint-requested 0
  : > "$RUN_DIR/evidence/typed.txt"
  sleep 12
  wc -c < "$RUN_DIR/evidence/typed.txt" > "$RUN_DIR/evidence/tc-2504-typed-12s.txt"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2504-state-12s.json"
  sleep 33
  cp "$RUN_DIR/evidence/typed.txt" "$RUN_DIR/evidence/tc-2504-typed.txt"
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2504-state-45s.json"
  tmux -L celestia capture-pane -p -e -t "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" -S -4 > "$RUN_DIR/evidence/tc-2504-pane.txt"
'  
**Then** nothing was typed inside the 30 s window — verify: `cat "$RUN_DIR/evidence/tc-2504-typed-12s.txt"` prints `0`  
**And** the pane holds the focus note after the window — verify: `head -3 "$RUN_DIR/evidence/tc-2504-typed.txt"` carries `/compact Keep the current task` and the checkpoint id  
**And** the step stays `compact-sent` with that checkpoint — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d['phase'])" "$RUN_DIR/evidence/tc-2504-state-45s.json"` prints `compact-sent`  
**And** no `compaction:po` problem is open yet, because the typed line's own 30 s have not passed — verify: the health file lists no `compaction:po` key at 45 s  

**Cleanup**:
```bash
: > "$RUN_DIR/evidence/typed.txt"
rm -f "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json"
```

## Observed (2026-11-01)

1. At 12 s nothing had been typed (`0` bytes) and the state was already `compact-sent`.
2. At 45 s `typed.txt` held the focus note with the checkpoint id, and the captured pane showed the same
   line after `❯ `, wrapped by the terminal: the gated `send-keys` carried it.
3. The health file held only the run's `timer:*` problems at 45 s: the typed line's 30 s had not passed.
