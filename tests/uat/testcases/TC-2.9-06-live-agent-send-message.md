# TC-2.9-06: A real Agent's `SendMessage` reaches the DM file

Proves Story 2.9 acceptance criterion 1 at its true surface: a Claude Code session the Factory launched sends a
`SendMessage`, Claude Code runs the `PostToolUse` hook from the Role's `--settings`, and the message appears in
the DM file.

**Status**: Runnable on a live Factory. It needs a `control.start` with the User's GitHub App, keychain and
product repo, and it spends a real Claude Code turn on the Delivery Manager and on the receiver. The agent runs
it with the User's authorisation.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` at `$PRODUCT_ROOT`, its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, two Agent sessions alive in the Factory's private tmux server
`-L celestia`, and the rendered settings at `$FACTORY_HOME/settings/<role>.json`.

## Preconditions

- [ ] `celestia status` prints `Running.` and names the five Agents (verify: `"$FACTORY_HOME/bin/celestia" status | head -1`)
- [ ] The DM and the Review Lead are alive (verify: `tmux -L celestia list-windows -t factory -F '#{window_name}'` names `Domain Keeper` and `Neuvillette`)
- [ ] The rendered settings of the DM hold the report hook (verify: the block prints `['$FACTORY_HOME/bin/celestia-hook post-tool-use']`)
```bash
python3 -c 'import json,sys; print([h["hooks"][0]["command"] for h in json.load(open(sys.argv[1]))["hooks"]["PostToolUse"]])' \
  "$FACTORY_HOME/settings/delivery-manager.json"
```
- [ ] The DM tab is idle at its prompt (verify: `tmux -L celestia capture-pane -p -t "factory:Domain Keeper" | grep -c 'esc to interrupt'` prints `0`)

---

### TC-2.9-06: The delivered message is in the `dm-` Channel

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/hooks.md` `PostToolUse`; `02-factory-records/channel.message.md` "SendMessage seen by the hook"; `05-claude-code-integration/settings/dev.settings.json`

**Given** the Delivery Manager's session runs from a Role `--settings` file that carries the `PostToolUse` hook  
**When** the User tells the Delivery Manager to `SendMessage` the Review Lead  
```bash
tmux -L celestia send-keys -t "factory:Domain Keeper" -l \
  'UAT TC-2.9-06: Use the SendMessage tool now to send this exact message to Neuvillette (the Review Lead): "UAT TC-2.9-06: the delivery report reached you." Do nothing else after it.'
sleep 1
tmux -L celestia send-keys -t "factory:Domain Keeper" Enter
```
**Then** the Review Lead receives the message in its session — verify: `tmux -L celestia capture-pane -p -S -120 -t "factory:Neuvillette" | grep 'UAT TC-2.9-06'` prints the DM's words  
**And** one `channel.message` is in `channels/dm-delivery-manager-review-lead.jsonl` with `agent` `runner`, `from` `delivery-manager`, `to` `["review-lead"]` and `via` `send-message` — verify: `tail -1 "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl"`  
**And** the record's `request_id` names the DM's session, so two sends are two records — verify: the `request_id` starts with `runner:dm:<the DM's session id>:`  
**And** the send wrote no `guard.alert` — verify: `grep -c '"kind":"guard.alert"' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl" 2>/dev/null || echo 0` prints `0`  

**Cleanup**:
```bash
# The User's own run: the DM file belongs to the Factory state, so keep it.
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on every assertion:

- The Review Lead's tab showed `› Message from @Domain-Keeper: UAT TC-2.9-06: the delivery report reached you.`
- `channels/dm-delivery-manager-review-lead.jsonl` held exactly one line:
  `{"agent":"runner","kind":"channel.message","request_id":"runner:dm:2ad3d509-8397-4be1-bf7b-a8ef1562bd44:1a80c909…","channel":"dm-delivery-manager-review-lead","from":"delivery-manager","to":["review-lead"],"via":"send-message", …}`
- No `alerts.jsonl` exists, so no `guard.alert` came from the send.

Corrections to this case, from the run:

- The rendered settings are one file per Role, `settings/delivery-manager.json`, not one per session id.
- The case now says how the message is triggered (the User's line typed into the DM's tab) and how long to wait.

Finding for the Story, not a case failure: after the Review Lead answered, `celestia status` reported
`review-lead messaged "uds:/tmp/cc-socks/59140.sock", but no Agent has that display name; the message is not
recorded`. The `PostToolUse` report maps a display name; a reply addressed to the peer's socket path is not
mapped and opens a health problem. The DM's own send to `Neuvillette` mapped correctly. Worth a separate Story.

Evidence: `evidence/tc-2906-settings.txt`, `evidence/tc-2906-dm.txt`,
`evidence/tc-2906-review-lead-pane.txt`, `evidence/tc-stop2.json`.
