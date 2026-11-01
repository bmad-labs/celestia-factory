# TC-1.12-06: A paused Factory wakes only for a notice

Proves the pause gate on a real Agent: while the Factory is paused, a `help` item does not wake an idle
Agent, and a `notice` does.

**Status**: BLOCKED. A Factory-launched Claude Code session needs the User's GitHub App, Projects board,
Blueprint and tokens (AGENTS.md), so only the User can run this case. Story 2.8's `celestia channel post`
writes a `message` item; this case's `help` and `notice` items are seeded with the runner stopped and by
`celestia pause`.

**Host / environment**: the User's product repo, the Factory's own tmux server.

## Preconditions

- [ ] Factory running on the product repo (verify: `celestia status`)
- [ ] The PO Agent is `idle` (verify: `claude agents --json | python3 -c 'import json,sys; print([a.get("status") for a in json.load(sys.stdin) if a.get("name")])'`)
- [ ] The Factory is paused (verify: `python3 -c 'import json,os; print(json.load(open(os.path.expanduser("~/.celestia/<repo>/gate/state/.factory/control.json")))["paused"])'` prints `True`; Story 1.14 adds `celestia pause`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-06: Only the notice rings

**Priority**: Medium
**Design Ref**: `05-claude-code-integration/wake.md` Gates; `06-data-modeling/control.jsonc`

**Given** the Factory is paused and one `help` item waits for the idle PO Agent — verify: `grep -c '"item":"help"' "$HOME/.celestia/<repo>/gate/state/.factory/agents/po/inbox.jsonl"` prints `1`  

**When** the tick re-wakes every idle Agent  
```bash
sleep 6
```

**Then** no doorbell reaches the PO tab — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep -c 'factory-wake'` prints `0`  
**And** the bell file gains no line — verify: `tail -1 "$HOME/.celestia/<repo>/registry/doorbell/po.bell"` is unchanged  

**And** given a second item of kind `notice` waits — seed it with the runner stopped and start again as in TC-1.12-05  
**Then** the next tick rings the Agent — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep -c 'factory-wake'` prints `1`  

**Cleanup**:
- `celestia resume` once Story 1.14 lands; until then restore `"paused": false` in `control.json` by hand.
