# TC-2.8-05: A Channel post wakes its receiver on a real session

Proves the wake half of Story 2.8 AC 3 on a real Agent: a Channel post's `inbox.item` rings an idle
Factory-launched session, which runs `celestia inbox` and acks the item.

**Status**: Runnable on a live Factory. It needs a `control.start` with the User's GitHub App, keychain and
product repo, and it spends a real Claude Code turn on the woken Agent. The agent runs it with the User's
authorisation.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` at `$PRODUCT_ROOT`, its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, five live sessions in the Factory's private tmux server
`-L celestia`.

## Preconditions

- [ ] Factory running on the product repo (verify: `"$FACTORY_HOME/bin/celestia" status` prints `Running.`)
- [ ] The receiving Agent is registered and `idle` (verify: the `registry/sessions.json` block prints `('architect', 'idle')`)
- [ ] The `general` Channel exists with the receiver as a member (verify: `head -1 "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl"` names `architect` in `members`)
- [ ] The receiver's inbox is empty (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/agents/architect/inbox.jsonl" && echo empty` prints `empty`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-2.8-05: The post's item rings the receiver, and the receiver acks it

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/wake.md`; `02-factory-records/inbox.item.md`; `ARCHITECTURE-SPINE.md` AD-12

**Given** an idle Agent is a member of `general` and its inbox is empty — verify: the block prints `0`  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
python3 -c 'import json,sys; print([(s["agent_id"], s["status"]) for s in json.load(open(sys.argv[1]))["sessions"]])' \
  "$FACTORY_HOME/registry/sessions.json"
tmux -L celestia capture-pane -p -S -300 -t "factory:Zhongli" | grep -c 'factory-wake'
```
**When** another member posts to it  
```bash
cat > "$RUN_DIR/evidence/tc-2805-post.json" <<'JSON'
{"request_id": "delivery-manager:uat:tc-2-8-05", "channel": "general", "to": ["architect"], "topic": "wake",
 "text": "UAT TC-2.8-05: please read the new message in general."}
JSON
# In the Delivery Manager's own pane, so the caller is a bound session (AD-2).
tmux -L celestia send-keys -t "factory:Domain Keeper" "!sh /tmp/uat-post.sh $RUN_DIR/evidence/tc-2805-post.json"
sleep 1
tmux -L celestia send-keys -t "factory:Domain Keeper" Enter
cp /tmp/uat-out.json "$RUN_DIR/evidence/tc-2805-response.json"
```
`/tmp/uat-post.sh` is `cat "$1" | "$FACTORY_HOME/bin/celestia" channel post | tee /tmp/uat-out.json`.

**Then** the post answers `delivered_to` with the receiver — verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["delivered_to"])' "$RUN_DIR/evidence/tc-2805-response.json"` prints `['architect']`  
**And** one wake line reaches the receiver's tab — verify: `tmux -L celestia capture-pane -p -S -300 -t "factory:Zhongli" | grep -c 'factory-wake'` prints one more than before  
**And** the receiver runs `celestia inbox` and acks the item — verify: `grep -c '"kind":"inbox.acked"' "$FACTORY_HOME/gate/state/.factory/agents/architect/inbox.jsonl"` prints `1`  
**And** the item's `ref` is the message id and no text is copied — verify: `grep '"kind":"inbox.item"' "$FACTORY_HOME/gate/state/.factory/agents/architect/inbox.jsonl"` shows `"ref":"<message id>"` and a summary that is not the message text  

**Cleanup**:
- Let the Agent finish its turn; nothing to reset.

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on every assertion:

- The post answered `{"status":"ok","code":"CF000","message":"Done","data":{"record_id":"01a19633-3573-…","delivered_to":["architect"]}}`.
- The architect's inbox gained one `inbox.item` with `"ref":"01a19633-3573-…"` and a summary
  `New message in general from delivery-manager: wake`; one `inbox.acked` followed 4 s later.
- The Zhongli tab went from 0 to 1 `factory-wake` lines, and `registry/sessions.json` read
  `('architect', 'busy')` while it worked.

One correction to this case, from the run: the original left `<sender>`, `<receiver>` and `<display name>` as
placeholders and gave the post as a heredoc typed by hand. The case now names the real Agents and runs the post
inside the Delivery Manager's own pane, because `agent.channel.post` refuses a caller that is not a bound
session (`CF201`).

Evidence: `evidence/tc-2805-post.json`, `evidence/tc-2805-response.json`, `evidence/tc-2805-wake.txt`,
`evidence/tc-2805-architect-pane.txt`.
