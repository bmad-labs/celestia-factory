# TC-2.8-05: A Channel post wakes its receiver on a real session

Proves the wake half of Story 2.8 AC 3 on a real Agent: a Channel post's `inbox.item` rings an idle
Factory-launched session, which runs `celestia inbox` and acks the item.

**Status**: BLOCKED. A Factory-launched Claude Code session needs the User's GitHub App, keychain, Blueprint
and tokens, which no agent may spend. This case is the live half of TC-1.12-05, now that Story 2.8 writes the
item; TC-1.12-05 and TC-1.12-06 stay BLOCKED for the same reason.

What the run could observe without a real session (evidence in `tests/uat/run/2026-11-01-12`):

- The real runner logged the post's wake after the item was committed:
  `lab-1-validator: no session to wake` (TC-2.8-03), which proves the `WakeAgentCommand` ran.
- With a stand-in session in `registry/sessions.json` and the product's real `WakeAgentHandler`, the config
  and `claude agents --json` faked, the handler sent rung 2 and wrote the exact doorbell line:
  `[factory-wake id=w-1] New work is waiting. Run \`celestia inbox\`. Do not reply to this message.`
  (`evidence/wake-standin.py`, run output in `evidence/tc-2803-wake-rung.txt` and `evidence/tc-2803-bell.txt`).

Neither observation proves that a real Claude session goes `busy` or acks the item; only a live session can.

**Host / environment**: the User's product repo and Factory home, with the Factory's own tmux server.

## Preconditions

- [ ] Factory running on the product repo (verify: `celestia status`)
- [ ] The receiving Agent is registered and `idle` (verify: `claude agents --json` lists it with `"status":"idle"`)
- [ ] A Channel with the receiving Agent as a member exists (verify: `celestia records tail --record channel --channel <name> --n 1`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-2.8-05: The post's item rings the receiver, and the receiver acks it

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/wake.md`; `02-factory-records/inbox.item.md`; `ARCHITECTURE-SPINE.md` AD-12

**Given** an idle Agent is a member of a Channel and its inbox is empty  
**When** another member posts to it  
```bash
celestia channel post <<'JSON'
{"request_id": "<sender>:post:<unique>", "channel": "<name>", "to": ["<receiver>"], "topic": "wake", "text": "Please read the new message."}
JSON
```  
**Then** the post answers `delivered_to` with the receiver — verify: the response object's `data.delivered_to` holds the receiver  
**And** within 10 s one doorbell reaches the receiver's tab — verify: `tmux -L celestia capture-pane -p -t factory:'<display name>' | grep -c 'factory-wake'` prints `1`  
**And** the receiver runs `celestia inbox` and acks the item — verify: `grep -c '"kind":"inbox.acked"' "$FACTORY_HOME/gate/state/.factory/<agent-dir>/inbox.jsonl"` prints `1`  
**And** the item's `ref` is the message id and no text is copied — verify: `grep '"kind":"inbox.item"' "$FACTORY_HOME/gate/state/.factory/<agent-dir>/inbox.jsonl"` shows the message id in `ref`  

**Cleanup**:
- Let the Agent finish its turn; nothing to reset.

## Observed (2026-11-01)

Not run: no live Factory-launched session. The wake attempt and the doorbell line were observed with the
stand-in described above; the ack by a real Agent was not.
