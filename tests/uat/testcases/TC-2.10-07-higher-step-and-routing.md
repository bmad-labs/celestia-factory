# TC-2.10-07: Step `higher` is the Delivery Manager's, which answers, routes, or sends it back

Proves Story 2.10 acceptance criterion 4 on a real runner: a request at step `higher` asks the Delivery
Manager, who may answer it or let a routing Agent answer (PO, Architect, Review Lead, Operations Director),
and a `higher` step that stays silent for five awake minutes opens the Delivery Manager's step again.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the scratch home of `tests/uat/run/2026-11-01-14`. `seed.py` wrote
`review-lead:help:seed-higher` nine minutes ago; with the three-minute sleep its step ran out, so the
`loop` moves it. One live routing exchange (the DM messaging the Architect in a real session) needs
Factory-launched sessions and is BLOCKED as TC-2.10-09.

## Preconditions

- [ ] The seeded `higher` request is in the log (verify: `grep -c "review-lead:help:seed-higher" "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl"` prints `1`)

---

### TC-2.10-07: the DM holds `higher`, a routing Agent may answer, and silence bounces it back

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.help-request.open.md`; `01-project-structure/modules.md` `help`; PRD FR-34

**Given** a Review Lead opens two requests, which open at step `higher`, and the seeded `higher` request  
**When** a Lab Agent tries to answer one, the Delivery Manager answers the other, and the Architect answers the second  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" review-lead review-lead
  "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2107-open.json" 2>&1 <<JSON
{"request_id": "review-lead:help:uat-07", "blocked": "Does this review comment mean blocking?", "tried": "Read the comment twice.", "looked": ["the PR thread"], "options": ["Ask the DM"], "recommendation": "Ask the DM."}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2107-open.json"
  "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2107-open-b.json" 2>&1 <<JSON
{"request_id": "review-lead:help:uat-07b", "blocked": "Is the shared fixture the design?", "tried": "Read the design.", "looked": ["design §4"], "options": ["Ask the Architect"], "recommendation": "Ask the Architect."}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2107-open-b.json"
'  
```bash
SHARED_ID=$(python3 -c 'import json,sys; print(next(r["id"] for r in map(json.loads, open(sys.argv[1])) if r.get("request_id") == "review-lead:help:uat-07"))' \
  "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl")
ROUTED_ID=$(python3 -c 'import json,sys; print(next(r["id"] for r in map(json.loads, open(sys.argv[1])) if r.get("request_id") == "review-lead:help:uat-07b"))' \
  "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl")
ROUTED_ID=$ROUTED_ID sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"lab-1-dev:help-reply:uat-07\", \"help_id\": os.environ[\"ROUTED_ID\"], \"reply\": \"answer\", \"text\": \"Not mine to answer.\"}))" \
    | "$FACTORY_HOME/bin/celestia" help-request reply > "$RUN_DIR/evidence/tc-2107-lab-answer.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2107-lab-answer.json"
'  
SHARED_ID=$SHARED_ID sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"delivery-manager:help-reply:uat-07\", \"help_id\": os.environ[\"SHARED_ID\"], \"reply\": \"answer\", \"text\": \"It means ask, not block.\"}))" \
    | "$FACTORY_HOME/bin/celestia" help-request reply > "$RUN_DIR/evidence/tc-2107-dm-answer.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2107-dm-answer.json"
'  
ROUTED_ID=$ROUTED_ID sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" architect architect
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"architect:help-reply:uat-07\", \"help_id\": os.environ[\"ROUTED_ID\"], \"reply\": \"answer\", \"text\": \"Yes, one shared fixture is the design.\"}))" \
    | "$FACTORY_HOME/bin/celestia" help-request reply > "$RUN_DIR/evidence/tc-2107-architect-answer.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2107-architect-answer.json"
'  
```bash
cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-2107-requests.jsonl"
```
**Then** the Review Lead's request opened at step `higher` with helper `delivery-manager` — verify: `grep -o '"step": "higher"' "$RUN_DIR/evidence/tc-2107-open.json"` prints it  
**And** the Delivery Manager's answer closed it — verify: `grep -o '"record_id": "[0-9a-f-]*"' "$RUN_DIR/evidence/tc-2107-dm-answer.json"` prints one and its last line prints `exit=0`  
**And** the Architect's answer on the other `higher` request is accepted — verify: `grep -o '"record_id": "[0-9a-f-]*"' "$RUN_DIR/evidence/tc-2107-architect-answer.json"` prints one and its last line prints `exit=0`  
**And** a Lab Agent may not answer a `higher` step — verify: `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-2107-lab-answer.json"` prints `1`  
**And** the silent seeded `higher` request closed as `moved-up` with reason `timeout` — verify: `python3 -c 'import json,sys; [print(r["reason"]) for r in map(json.loads, open(sys.argv[1])) if r["kind"] == "help.moved-up" and r["help_id"] == "0199a6f0-0202-7000-8000-000000000202"]' "$RUN_DIR/evidence/tc-2107-requests.jsonl"` prints `timeout`  
**And** a new request opened at `delivery-manager` with `parent_id` that `higher` request — verify: `python3 -c 'import json,sys; [print(r["step"], r["helpers"]) for r in map(json.loads, open(sys.argv[1])) if r.get("parent_id") == "0199a6f0-0202-7000-8000-000000000202"]' "$RUN_DIR/evidence/tc-2107-requests.jsonl"` prints `delivery-manager ['delivery-manager']`  

**Cleanup**:
```bash
# The records stay. The scratch home is removed at teardown.
true
```

## Observed

1. Both Review Lead calls exited 0 and answered `step` `higher` with helper `delivery-manager`.
2. The Lab Agent's answer on a `higher` request was `CF201` (`You are not a helper of step higher`), exit 3:
   a Lab Agent cannot answer a higher step.
3. The Delivery Manager answered its `higher` request, exit 0, `record_id` `01a194ab-c618-…`.
4. The Architect answered the second `higher` request, exit 0, `record_id` `01a194ab-c69a-…`: the DM can
   let a routing Agent answer the same step.
5. The seeded silent `higher` request closed as `moved-up` with reason `timeout` on the first `loop`, and a
   new request opened at `delivery-manager` with `parent_id` the `higher` request. That is the request coming
   back to the Delivery Manager.
