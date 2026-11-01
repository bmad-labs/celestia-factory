# TC-2.10-03: A helper's answer closes the request as `answered` and rings the requester

Proves Story 2.10 acceptance criterion 2 on a real runner: `celestia help-request reply` from the helper
writes one `help.replied` that closes the request as `answered`, and the requester gets one `help-reply`
inbox item and a wake.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the scratch home of `tests/uat/run/2026-11-01-14`; the request
`lab-1-dev:help:uat-01` of TC-2.10-01 is open at step `lab` with helper `lab-1-validator`.

## Preconditions

- [ ] `help/requests.jsonl` holds an open request whose `request_id` is `lab-1-dev:help:uat-01` (verify: `grep -c "lab-1-dev:help:uat-01" "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl"` prints `1`)

---

### TC-2.10-03: the answer closes the step and wakes the requester

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.help-request.reply.md`; `02-factory-records/help.replied.md`; `README.md` D8

**Given** the open `lab-1-dev:help:uat-01` request and the registered `lab-1-validator` session  
**When** the helper answers it  
```bash
python3 -c 'import json,sys; print(next(r["id"] for r in map(json.loads, open(sys.argv[1])) if r.get("request_id") == "lab-1-dev:help:uat-01"))' \
  "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" > "$RUN_DIR/evidence/tc-2103-help-id.txt"
HELP_ID=$(cat "$RUN_DIR/evidence/tc-2103-help-id.txt") sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-validator validator
  python3 -c "import json,os; print(json.dumps({\"request_id\": \"lab-1-validator:help-reply:uat-03\", \"help_id\": os.environ[\"HELP_ID\"], \"reply\": \"answer\", \"text\": \"Use the validator seed user; I asked the PO for a fixture Story.\"}))" \
    | "$FACTORY_HOME/bin/celestia" help-request reply > "$RUN_DIR/evidence/tc-2103-reply.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2103-reply.json"
  "$FACTORY_HOME/bin/celestia" records tail --record help --n 1 \
    > "$RUN_DIR/evidence/tc-2103-tail.json" 2>&1
'  
```bash
cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-2103-requests.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/inbox.jsonl" \
   "$RUN_DIR/evidence/tc-2103-inbox.jsonl"
```
**Then** the call answers the new `record_id` and exits 0 — verify: `grep -o '"record_id": "[0-9a-f-]*"' "$RUN_DIR/evidence/tc-2103-reply.json"` prints one and its last line prints `exit=0`  
**And** the log holds one `help.replied` with `reply` `answer` for that request — verify: `python3 -c 'import json,sys; h=open(sys.argv[1]).read().strip(); [print(r["reply"], r["help_id"] == h) for r in map(json.loads, open(sys.argv[2])) if r["kind"] == "help.replied" and r["request_id"].endswith("uat-03")]' "$RUN_DIR/evidence/tc-2103-help-id.txt" "$RUN_DIR/evidence/tc-2103-requests.jsonl"` prints `answer True`  
**And** the request is closed as `answered`, with no move line for it — verify: `python3 -c 'import json,sys; h=open(sys.argv[1]).read().strip(); print([r["kind"] for r in map(json.loads, open(sys.argv[2])) if r.get("help_id") == h])' "$RUN_DIR/evidence/tc-2103-help-id.txt" "$RUN_DIR/evidence/tc-2103-requests.jsonl"` prints `['help.replied']`  
**And** the requester's inbox holds one `help-reply` item that points at the request — verify: `python3 -c 'import json,sys; h=open(sys.argv[2]).read().strip(); [print(r["item"], r["ref"] == h) for r in map(json.loads, open(sys.argv[1]))]' "$RUN_DIR/evidence/tc-2103-inbox.jsonl" "$RUN_DIR/evidence/tc-2103-help-id.txt"` prints `help-reply True`  
**And** the runner log shows the wake attempt after the reply — verify: `grep -c "no wake without the Claude Code pin" "$RUN_DIR/evidence/runner.log"` prints at least `1` (the scratch home has no config, so the wake stops at the pin; the attempt is what the log proves)  

**Cleanup**:
```bash
# The answer stays: later cases read the same ladder. The scratch home is removed at teardown.
true
```

## Observed

1. The helper's call exited 0 and answered `record_id` `01a194aa-e166-…`.
2. The log held one `help.replied` with `reply` `answer` and that request's `help_id`. The request had no
   `help.moved-up` line, so its status reads `answered`.
3. The requester's inbox held one `help-reply` item whose `ref` is the request id and whose summary names the
   helper and its words. The item was written after the reply.
4. The runner log showed a wake attempt after the reply. The scratch home has no `factory.toml`, so the wake
   stopped at the Claude Code pin (`no wake without the Claude Code pin`); the attempt is what the log proves,
   and a live session is TC-2.10-09.
