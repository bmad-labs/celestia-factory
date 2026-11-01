# TC-2.10-04: A wait reply keeps the request open and names the minutes

Proves Story 2.10 acceptance criterion 2 on a real runner: a `wait` reply from the helper does not close the
request; it writes `wait_minutes` and leaves the step open, and a `wait` without minutes is refused with
`CF101` and writes nothing.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the scratch home of `tests/uat/run/2026-11-01-14`; the PO's request
`po:help:uat-02` of TC-2.10-02 is open at step `delivery-manager`, whose helper is the Delivery Manager.

## Preconditions

- [ ] The PO's request is open at `delivery-manager` (verify: `grep -c "po:help:uat-02" "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl"` prints `1`)

---

### TC-2.10-04: the wait reply leaves the request open, and a wait without minutes is refused

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.help-request.reply.md`; `02-factory-records/help.replied.md`; `README.md` D8

**Given** the open `po:help:uat-02` request and the registered `delivery-manager` session  
**When** the Delivery Manager asks for 10 more minutes, then sends a wait without minutes  
```bash
python3 -c 'import json,sys; print(next(r["id"] for r in map(json.loads, open(sys.argv[1])) if r.get("request_id") == "po:help:uat-02"))' \
  "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" > "$RUN_DIR/evidence/tc-2104-help-id.txt"
HELP_ID=$(cat "$RUN_DIR/evidence/tc-2104-help-id.txt") sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"delivery-manager:help-reply:uat-04\", \"help_id\": os.environ[\"HELP_ID\"], \"reply\": \"wait\", \"text\": \"Checking with the Architect which fixture is the standard.\", \"wait_minutes\": 10}))" \
    | "$FACTORY_HOME/bin/celestia" help-request reply > "$RUN_DIR/evidence/tc-2104-wait.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2104-wait.json"
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"delivery-manager:help-reply:uat-04b\", \"help_id\": os.environ[\"HELP_ID\"], \"reply\": \"wait\", \"text\": \"No minutes named.\"}))" \
    | "$FACTORY_HOME/bin/celestia" help-request reply > "$RUN_DIR/evidence/tc-2104-refused.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2104-refused.json"
'  
```bash
cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-2104-requests.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-2104-inbox.jsonl"
```
**Then** the wait reply answers a `record_id` and exits 0 — verify: `grep -o '"record_id": "[0-9a-f-]*"' "$RUN_DIR/evidence/tc-2104-wait.json"` prints one and its last line prints `exit=0`  
**And** the log holds a `wait` reply with `wait_minutes` `10` for that request — verify: `python3 -c 'import json,sys; h=open(sys.argv[1]).read().strip(); [print(r["reply"], r["wait_minutes"], r["help_id"] == h) for r in map(json.loads, open(sys.argv[2])) if r["kind"] == "help.replied" and r["request_id"].endswith("uat-04")]' "$RUN_DIR/evidence/tc-2104-help-id.txt" "$RUN_DIR/evidence/tc-2104-requests.jsonl"` prints `wait 10 True`  
**And** the request is still open: no answer and no move line names it — verify: `python3 -c 'import json,sys; h=open(sys.argv[1]).read().strip(); print([r["kind"] for r in map(json.loads, open(sys.argv[2])) if r.get("help_id") == h])' "$RUN_DIR/evidence/tc-2104-help-id.txt" "$RUN_DIR/evidence/tc-2104-requests.jsonl"` prints only `help.replied`  
**And** the requester's inbox holds one `help-reply` item whose summary names `10` minutes — verify: `python3 -c 'import json,sys; [print(r["item"], "10" in r["summary"]) for r in map(json.loads, open(sys.argv[1]))]' "$RUN_DIR/evidence/tc-2104-inbox.jsonl"` prints `help-reply True`  
**And** the wait without minutes is refused with `CF101` and writes nothing — verify: `grep -q '"code": "CF101"' "$RUN_DIR/evidence/tc-2104-refused.json"` and the last command's `exit=` line prints `exit=2`  

**Cleanup**:
```bash
# The wait stays: later cases read the same ladder. The scratch home is removed at teardown.
true
```

## Observed

1. The wait reply exited 0 and answered `record_id` `01a194ab-12cd-…`.
2. The log held one `help.replied` with `reply` `wait`, `wait_minutes` `10` and that request's `help_id`. No
   answer and no move line named it, so the step stayed open with a 10-minute clock.
3. The PO's inbox held one `help-reply` item whose summary read `delivery-manager needs 10 more minutes:
   Checking with the Architect which fixture is the standard.`
4. The wait without minutes was refused with `CF101`, message `'wait_minutes' is a required property`, exit
   2, and no second reply line was written.
