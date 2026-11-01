# TC-2.10-09: A live Delivery Manager routes a `higher` request to the Architect

Proves Story 2.10 acceptance criterion 4 end to end: a real Delivery Manager session reads the `help` item
of a `higher` request, messages the Architect, and the Architect's `celestia help-request reply` closes the
request as `answered`.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). The DM
read the `higher` item, messaged the Architect, and the Architect's `help-request reply` closed the
request with `reply: answer`.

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

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

PASS. The Review Lead's request `01a196f9-8384-772f-932d-9edc1a873b80` opened at `higher`, so the DM was
its helper. The DM's inbox held one `help` item for it. The DM first routed to Asmoday with a `wait` reply
(this run then told it to use the Architect), sent Zhongli a `SendMessage`, and the Architect ran
`celestia help-request reply` with `reply: answer` — record `01a196fb-af0b-7301-9994-9677812baa79`.

The requester's inbox gained one `help-reply` item per reply (`wait` then `answer`) and acked both, which
proves the wake. Two corrections: the DM may route to any of the four routing Agents, not only the
Architect; and a `wait` reply rings the requester too, so count the `answer` item, not every item.
