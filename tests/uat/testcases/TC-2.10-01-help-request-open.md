# TC-2.10-01: A Lab Agent opens a Help Request with all five fields, and the helper is rung

Proves Story 2.10 acceptance criterion 1 on a real runner: `celestia help-request open` from a Lab Agent
writes one `help.opened` at step `lab` with `blocked`, `tried`, `looked`, `options` and `recommendation`,
gives the Lab's `general` Channel helper one `help` inbox item and a wake, and refuses a request that
looked nowhere with `CF101` and no record.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the scratch home of `tests/uat/run/2026-11-01-14`; Lab 1's `general` Channel names
`lab-1-dev` and `lab-1-validator` (`seed.py`). No live Claude Code session: the wake attempt is what the log
shows, as TC-2.8-03 does.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] `help/requests.jsonl` holds the three seeded requests (verify: `wc -l < "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl"` prints `3`)

---

### TC-2.10-01: the five fields open a request at the Lab; an empty `looked` is refused

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.help-request.open.md`; `02-factory-records/help.opened.md`; `README.md` D8; `ARCHITECTURE-SPINE.md` AD-12

**Given** the `lab-1-dev` session is registered and Lab 1's `general` Channel names `lab-1-validator`  
**When** the Agent opens a request with the five fields, then tries again with an empty `looked`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2101-open.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:help:uat-01", "story_id": "2-10", "blocked": "The e2e test for the lock message cannot log in.", "tried": "Seeded users from fixtures/users.json; all get 401.", "looked": ["architecture §5 test data: no seed user named", "Lab Wiki: no page on test users"], "options": ["Create a seed user in the test setup", "Use the validator\u0027s seed user"], "recommendation": "Use the validator\u0027s seed user, so both checks share one fixture."}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2101-open.json"
  cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-2101-requests.jsonl"
  "$FACTORY_HOME/bin/celestia" records tail --record help --n 1 \
    > "$RUN_DIR/evidence/tc-2101-tail.json" 2>&1
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2101-refused.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:help:uat-02", "blocked": "x", "tried": "y", "looked": [], "options": ["a"], "recommendation": "a"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2101-refused.json"
  wc -l < "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" \
    > "$RUN_DIR/evidence/tc-2101-count.txt"
'  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-validator validator
  "$FACTORY_HOME/bin/celestia" inbox > "$RUN_DIR/evidence/tc-2101-inbox.json" 2>&1 < /dev/null
'
```
**Then** the call answers `help_id`, `step` `lab` and `helpers` `["lab-1-validator"]` and exits 0 — verify: `grep -o '"step": "lab"' "$RUN_DIR/evidence/tc-2101-open.json"` prints it and `tail -1 "$RUN_DIR/evidence/tc-2101-open.json"` prints `exit=0`  
**And** the log holds one `help.opened` with the five fields — verify: `python3 -c 'import json,sys; [print(r["step"], len(r["looked"]), r["blocked"][:20]) for r in map(json.loads, open(sys.argv[1])) if "uat-01" in r["request_id"]]' "$RUN_DIR/evidence/tc-2101-requests.jsonl"` prints `lab 2 The e2e test for th`  
**And** the helper's inbox holds one `help` item that points at the request — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([(i["item"], i["ref"]) for i in d["data"]["items"]])' "$RUN_DIR/evidence/tc-2101-inbox.json"` prints the `help` item and the request id  
**And** the runner log shows the wake attempt to `lab-1-validator` — verify: `grep -c "lab-1-validator: no session to wake" "$RUN_DIR/evidence/runner.log"` prints at least `1`  
**And** the empty `looked` is refused with `CF101` naming `looked` and writes nothing — verify: `grep -q '"code": "CF101"' "$RUN_DIR/evidence/tc-2101-refused.json"` and `cat "$RUN_DIR/evidence/tc-2101-count.txt"` prints `6`  

**Cleanup**:
```bash
# The records stay: later cases read the same ladder. The scratch home is removed at teardown.
true
```

## Observed

1. The call exited 0 and answered `help_id` `01a194aa-675a-…`, `step` `lab` and `helpers`
   `["lab-1-validator"]`. The helper came from Lab 1's `general` Channel header that `seed.py` wrote.
2. The log held one `help.opened` with the five fields, `story_id` `2-10` and two `looked` places.
3. The validator's `celestia inbox` returned one `help` item whose `ref` is the request id and whose summary
   names the requester and what is blocked. `records tail --record help --n 1` returned the same line.
4. The runner log showed `lab-1-validator: no session to wake`: the item was written before the wake, and
   the wake ran against a registry with no live session for that Agent.
5. The empty `looked` was refused with `CF101`, message `looked: [] should be non-empty; fix the named field
   and call again`, exit 2. The log still held 6 lines (4 seeded requests, the seeded wait reply, the new
   request), so the refused call wrote nothing.
