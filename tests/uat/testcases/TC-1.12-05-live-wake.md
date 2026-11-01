# TC-1.12-05: A real idle Agent is woken and reads its inbox

Proves the whole wake path on a real Claude Code session: an idle Agent with an unacked item goes `busy`
after one wake, and the item ends up acked.

**Status**: Runnable on a live Factory. It needs a `control.start` with the User's GitHub App, keychain and
product repo, and it spends a real Claude Code turn on the woken Agent. The agent runs it with the User's
authorisation.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` at `$PRODUCT_ROOT`, its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, five live sessions in the Factory's private tmux server
`-L celestia`, and the `celestia` shim at `$FACTORY_HOME/bin/celestia`.

## Preconditions

- [ ] Factory running on the product repo (verify: `"$FACTORY_HOME/bin/celestia" status` prints `Running.`)
- [ ] The five shared Agents are registered and idle (verify: `python3 -c 'import json,sys; print([(s["agent_id"], s["status"]) for s in json.load(open(sys.argv[1]))["sessions"]])' "$FACTORY_HOME/registry/sessions.json"` prints five pairs, all `idle`)
- [ ] The PO tab shows its prompt (verify: `tmux -L celestia capture-pane -p -t "factory:Nahida" | tail -3`)
- [ ] The PO's inbox holds no unacked item (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" && echo empty` prints `empty`, or every `inbox.item` has an `inbox.acked`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-05: The PO Agent wakes and acks one item

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/wake.md`; `ARCHITECTURE-SPINE.md` AD-12

**Given** an idle Agent has an unacked item and its inbox held none before — verify: the block prints `0`  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
cat > "$RUN_DIR/evidence/tc-11205-post.json" <<'JSON'
{"request_id": "delivery-manager:uat:tc-1-12-05", "channel": "general", "to": ["po"], "topic": "wake",
 "text": "UAT TC-1.12-05: one item waits for the PO. Read your inbox."}
JSON
grep -c '"kind":"inbox.item"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" 2>/dev/null || echo 0
```
**And** the wake line count of the PO tab is recorded — verify: `tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'factory-wake'` prints the count before the wake  

**When** another Agent writes the item and rings it  
```bash
# In the Delivery Manager's own pane, so the caller is a bound session (AD-2); Claude Code's `!` bash mode
# runs the command as that session and spends no model turn.
tmux -L celestia send-keys -t "factory:Domain Keeper" "!sh /tmp/uat-post.sh $RUN_DIR/evidence/tc-11205-post.json"
sleep 1
tmux -L celestia send-keys -t "factory:Domain Keeper" Enter
```
`/tmp/uat-post.sh` is `cat "$1" | "$FACTORY_HOME/bin/celestia" channel post`.

**Then** exactly one wake line reached the PO tab — verify: `tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'factory-wake'` prints one more than the recorded count  
**And** the Agent ran `celestia inbox` — verify: `tmux -L celestia capture-pane -p -S -300 -t "factory:Nahida" | grep -c 'Bash(celestia inbox)'` prints at least `1`  
**And** the item is acked — verify: `grep -c '"kind":"inbox.acked"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"` prints `1`  
**And** the Agent went `busy` during the wake — verify: `python3 -c 'import json,sys; print([(s["agent_id"], s["status"]) for s in json.load(open(sys.argv[1]))["sessions"]])' "$FACTORY_HOME/registry/sessions.json"` shows `('po', 'busy')` while it works  
**And** the new wake id appears once on one rung — verify: the bell file is an append log, so read the new id from the pane and count its lines: `ID=$(grep -o 'factory-wake id=[^]]*' "$RUN_DIR/evidence/tc-11205-po-pane.txt" | tail -1); grep -c "$ID" "$FACTORY_HOME/registry/doorbell/po.bell" 2>/dev/null` prints `0` (the socket rung, no file bell) or `1`  

**Cleanup**:
- Let the Agent finish its turn; nothing to reset.

### TC-1.12-05b: A draft in the tab is never overwritten

**Priority**: High
**Design Ref**: `04-egress-api/tmux.md` Answer handling; `05-claude-code-integration/wake.md` gate 3

Not run in 2026-11-03: it needs a newer unacked item than the one TC-1.12-05 acks, and it would type into the
live Agent's prompt. It is runnable the same way when a run wants it.

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS. `celestia channel post` from the Delivery Manager's pane wrote the item and rang the PO:

- `{"status":"ok","code":"CF000","message":"Done","data":{"record_id":"01a19632-313b-…","delivered_to":["po"]}}`
- The PO's inbox gained one `inbox.item` (`item":"message"`, `ref":"01a19632-313b-…"`) and, 5 s later, one
  `inbox.acked`.
- The PO's pane shows the wake exactly once and the run that follows it:
  `[factory-wake id=w-1] New work is waiting. Run celestia inbox. Do not reply to this message.` then
  `⏺ Bash(celestia inbox)`.
- `registry/sessions.json` read `('po', 'busy')` while the Agent worked.
- No `registry/doorbell/po.bell` was written: the socket rung landed first, so no file bell was needed.

Three corrections to this case, from the run:

- The original seeded a `help` item with the runner stopped. Stopping the runner means a second full start, so the
  case now lets the product write the item (`celestia channel post`, Story 2.8) while the Factory runs. The item
  kind is `message` instead of `help`; the wake path, the rung ladder and the ack are the same.
- `tmux capture-pane -p | tail -3` does not show the wake line once the Agent's turn scrolls it away. The checks
  read the scrollback, `-S -300`.
- `claude agents --json` does not list Factory sessions on this machine (it listed only the User's own session), so
  the `busy` proof is `registry/sessions.json`, which the product's own tick writes from `claude agents`.

Evidence: `evidence/tc-11205-post.json`, `evidence/tc-11205-wake.txt`, `evidence/tc-11205-po-pane.txt`,
`evidence/sessions-before-stop.json`.

## Observed again (2026-11-03, `tests/uat/run/2026-11-03-02`, macOS 15 VM)

PASS. The Delivery Manager's pane ran `celestia channel post` and the PO gained one wake line (`1` → `2`),
ran `Bash(celestia inbox)` twice, and wrote one `inbox.acked`. The registry read `('po', 'busy')` while
it worked, and `po.bell` did not grow (`2` lines before and after): the socket rung landed first. The
bell file keeps one line per wake, so the old `sort -u` check counted every wake of the day; the check
now counts the new id only.
