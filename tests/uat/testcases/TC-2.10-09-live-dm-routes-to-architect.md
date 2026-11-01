# TC-2.10-09: A live Delivery Manager routes a `higher` request to the Architect

Proves Story 2.10 acceptance criterion 4 end to end: a real Delivery Manager session reads the `help` item
of a `higher` request, messages the Architect, and the Architect's `celestia help-request reply` closes the
request as `answered`.

**Status**: BLOCKED — needs Factory-launched Claude Code sessions (tokens and cost), the User's GitHub App,
keychain and product repo. The record side of the same path is TC-2.10-07, which proves the item, the
`higher` step, both answers and the bounce on a real runner.

**Host / environment**: a started Factory with live sessions.

## Preconditions

- [ ] `celestia start` ran on the User's product repo and the five shared Agents are live
- [ ] The Delivery Manager and the Architect are in each other's `may_message` lists

---

### TC-2.10-09: the DM routes and the Architect answers

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.help-request.open.md`; PRD FR-34

**Given** a Review Lead opened a request that reached step `higher`  
**When** the Delivery Manager reads the item, messages the Architect, and the Architect answers  
**Then** the Delivery Manager's tab shows `1` `help` item for the request  
**And** the Architect's reply answers `record_id` and the request reads `answered` in `celestia records tail --record help`  
**And** the Review Lead's inbox holds one `help-reply` item and its session wakes  

**Cleanup**:
```bash
true
```

## Observed
