# TC-2.10-06: `move-up` closes the step, opens the next, and refuses the wrong callers

Proves Story 2.10 acceptance criterion 3 on a real runner: the requester's `celestia help-request move-up`
closes its step as `moved-up` and opens the next step with `parent_id`; another Agent's move is `CF303`, a
closed request is `CF302`, and an unknown id is `CF102`, each with no record written.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the scratch home of `tests/uat/run/2026-11-01-14`; each caller runs its own shell,
registered as its Agent.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)

---

### TC-2.10-06: the requester moves up; other callers are refused

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.help-request.move-up.md`; `02-factory-records/help.moved-up.md`; `README.md` D8

**Given** a Lab Agent with an open request, and a second Agent that is not its requester  
**When** the Agent opens a request, moves it up, then a second move and two bad moves follow  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  python3 -c "import json; print(json.dumps({\"request_id\": \"lab-1-dev:help:uat-06\", \"blocked\": \"Which branch does the validator build?\", \"tried\": \"Read the architecture.\", \"looked\": [\"architecture §3\"], \"options\": [\"Ask the DM\"], \"recommendation\": \"Ask the DM.\"}))" \
    | "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2106-open.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2106-open.json"
  python3 -c "import json,sys; print(next(r[\"id\"] for r in map(json.loads, open(sys.argv[1])) if r.get(\"request_id\") == \"lab-1-dev:help:uat-06\"))" \
    "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" > "$RUN_DIR/evidence/tc-2106-help-id.txt"
  HELP_ID=$(cat "$RUN_DIR/evidence/tc-2106-help-id.txt")
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"lab-1-dev:help-move:uat-06\", \"help_id\": os.environ[\"HELP_ID\"]}))" \
    | "$FACTORY_HOME/bin/celestia" help-request move-up > "$RUN_DIR/evidence/tc-2106-move.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2106-move.json"
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"lab-1-dev:help-move:uat-06b\", \"help_id\": os.environ[\"HELP_ID\"]}))" \
    | "$FACTORY_HOME/bin/celestia" help-request move-up > "$RUN_DIR/evidence/tc-2106-closed.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2106-closed.json"
  python3 -c "import json; print(json.dumps({\"request_id\": \"lab-1-dev:help-move:uat-06c\", \"help_id\": \"0199a6f0-0999-7000-8000-000000000999\"}))" \
    | "$FACTORY_HOME/bin/celestia" help-request move-up > "$RUN_DIR/evidence/tc-2106-unknown.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2106-unknown.json"
'  
```bash
HELP_ID=$(cat "$RUN_DIR/evidence/tc-2106-help-id.txt")
NEXT_ID=$(python3 -c 'import json,sys; print(next(r["id"] for r in map(json.loads, open(sys.argv[1])) if r.get("parent_id") == sys.argv[2]))' \
  "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$HELP_ID")
NEXT_ID=$NEXT_ID sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-validator validator
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"lab-1-validator:help-move:uat-06\", \"help_id\": os.environ[\"NEXT_ID\"]}))" \
    | "$FACTORY_HOME/bin/celestia" help-request move-up > "$RUN_DIR/evidence/tc-2106-not-owner.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2106-not-owner.json"
'  
```bash
cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-2106-requests.jsonl"
```
**Then** the move answers `moved_to` `delivery-manager` and a `next_help_id`, and exits 0 — verify: `grep -o '"moved_to": "[a-z-]*"' "$RUN_DIR/evidence/tc-2106-move.json"` prints it and the last line prints `exit=0`  
**And** the first request closed as `moved-up` with reason `cannot-help` — verify: `python3 -c 'import json,sys; h=open(sys.argv[1]).read().strip(); [print(r["reason"]) for r in map(json.loads, open(sys.argv[2])) if r["kind"] == "help.moved-up" and r["help_id"] == h]' "$RUN_DIR/evidence/tc-2106-help-id.txt" "$RUN_DIR/evidence/tc-2106-requests.jsonl"` prints `cannot-help`  
**And** the next request opened at `delivery-manager` with `parent_id` the first one — verify: `python3 -c 'import json,sys; h=open(sys.argv[1]).read().strip(); [print(r["step"], r["parent_id"] == h, r["agent"]) for r in map(json.loads, open(sys.argv[2])) if r.get("parent_id") == h]' "$RUN_DIR/evidence/tc-2106-help-id.txt" "$RUN_DIR/evidence/tc-2106-requests.jsonl"` prints `delivery-manager True runner`  
**And** the DM got a `help` item — verify: `grep -c '"item":"help"' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl"` prints at least `1` (the record store writes the compact JSON)  
**And** the second move of the closed request is `CF302` — verify: `grep -q '"code": "CF302"' "$RUN_DIR/evidence/tc-2106-closed.json"`  
**And** the unknown id is `CF102` — verify: `grep -q '"code": "CF102"' "$RUN_DIR/evidence/tc-2106-unknown.json"`  
**And** another Agent's move is `CF303` — verify: `grep -q '"code": "CF303"' "$RUN_DIR/evidence/tc-2106-not-owner.json"`  

**Cleanup**:
```bash
# The records stay: later cases read the same ladder. The scratch home is removed at teardown.
true
```

## Observed

1. The move exited 0 and answered `moved_to` `delivery-manager` and `next_help_id`
   `01a194ab-63e0-…`.
2. The first request closed as `moved-up` with reason `cannot-help`. The new request opened at
   `delivery-manager`, agent `runner`, `parent_id` the first request: the ladder's first request, as D8 says.
3. The Delivery Manager's inbox gained a `help` item that points at the new request.
4. The second move of the closed request was `CF302` (`is moved-up; it cannot move up`), exit 3.
5. The unknown id was `CF102` (`No Help Request 0199a6f0-0999-…`), exit 2.
6. The validator's move of the lab-1-dev request was `CF303` (`is not yours to move up`), exit 3.
7. A first attempt of this case fed no JSON on stdin, so the CLI answered `CF101` for the missing
   `request_id`; the rerun used a heredoc. No record was written by the failed attempt.
