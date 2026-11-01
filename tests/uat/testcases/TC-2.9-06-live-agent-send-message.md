# TC-2.9-06: A real Agent's `SendMessage` reaches the DM file

Proves Story 2.9 acceptance criterion 1 at its true surface: a Claude Code session the Factory launched sends a
`SendMessage`, Claude Code runs the `PostToolUse` hook from the Role's `--settings`, and the message appears in
the DM file. The agent cannot run this case: it needs a `control.start` with the User's GitHub App, keychain and
product repo, and a real Claude Code turn at the User's provider cost.

**Status**: BLOCKED (the User runs it).

**Host / environment**: a Factory home the User's `celestia start` prepared; two Agent sessions alive in the
Factory's private tmux server `-L celestia`; the deployed runtime's `settings/<role>.json` holds the `PostToolUse`
entry this Story adds.

## Preconditions

- [ ] `celestia status` prints `Running.` and names the two Agents (verify: `celestia status | head -1`)
- [ ] The DM and the Review Lead are alive (verify: `tmux -L celestia list-windows -t factory -F '#{window_name}'`)
- [ ] The rendered settings of the DM hold the report hook (verify: `python3 -c 'import json,sys; print([h["hooks"][0]["command"] for h in json.load(open(sys.argv[1]))["hooks"]["PostToolUse"]])' "$FACTORY_HOME/settings/<dm-session-id>.json"` prints `['<FACTORY_HOME>/bin/celestia-hook post-tool-use']`)

---

### TC-2.9-06: The delivered message is in the `dm-` Channel

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/hooks.md` `PostToolUse`; `02-factory-records/channel.message.md` "SendMessage seen by the hook"; `05-claude-code-integration/settings/dev.settings.json`

**Given** the Delivery Manager's session runs from a Role `--settings` file that carries the `PostToolUse` hook  
**When** the User tells the Delivery Manager to `SendMessage` the Review Lead  
**Then** the Review Lead receives the message in its session — the DM's own words appear in the Review Lead's tab  
**And** one `channel.message` is in `channels/dm-delivery-manager-review-lead.jsonl` with `agent` `runner`, `from` `delivery-manager`, `to` `["review-lead"]` and `via` `send-message` — verify: `tail -1 "$FACTORY_HOME/gate/state/.factory/channels/dm-delivery-manager-review-lead.jsonl"`  
**And** the record's `request_id` names the DM's session, so two sends are two records — verify: the `request_id` starts with `runner:dm:<the DM's session id>:`  
**And** no new `guard.alert` names the message — verify: `celestia records tail --record alerts --n 5` shows no entry caused by the send  

**Cleanup**:
```bash
# The User's own run: the DM file belongs to the Factory state, so keep it.
```

## Why it is BLOCKED

The agent has no Factory-launched Claude Code session, no GitHub App, no keychain item and no product repo.
TC-2.9-01 runs the same hook process against the real runner from a registered shell, which proves the report,
the binding, the mapping and the record; it does not prove Claude Code itself calls the hook on a delivered
`SendMessage`. That last step is the User's run.
