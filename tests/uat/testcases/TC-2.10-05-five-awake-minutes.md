# TC-2.10-05: Five awake minutes move a step up; a sleep and a wait do not

Proves Story 2.10 acceptance criterion 3 on a real runner: the `loop` timer closes a step as `moved-up`
after five awake minutes with no reply and opens the next step with `parent_id`; a request whose span is
mostly a logged `runner.sleep`, and a request with a 30-minute wait reply, stay open.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the scratch home of `tests/uat/run/2026-11-01-14`. `seed.py` wrote three old
requests and one wait reply, and one `runner.sleep` interval covering the last three minutes:
`lab-1-dev:help:seed-clock` (9 minutes old, 6 minutes awake), `lab-1-validator:help:seed-sleep`
(5 minutes old, 2 awake), `lab-1-dev:help:seed-wait` (9 minutes old, a 30-minute wait one minute later),
and `review-lead:help:seed-higher` (9 minutes old). The real `loop` runs every 60 seconds.

## Preconditions

- [ ] The four seeded requests are in the log (verify: `wc -l < "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl"` prints at least `5`)
- [ ] The seeded sleep is in the log (verify: `grep -c "runner.sleep" "$FACTORY_HOME/gate/state/.factory/runner/sleeps.jsonl"` prints `1`)

---

### TC-2.10-05: the clock moves the expired step, in awake time

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md` `AdvanceHelpClocksUseCase`; `02-factory-records/help.moved-up.md`; `ARCHITECTURE-SPINE.md` AD-12; `README.md` D8

**Given** the seeded requests and the real `loop` timer, which started before the seeds were read  
**When** one loop passes (wait 70 seconds)  
```bash
sleep 70
cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-2105-requests.jsonl"
```
**Then** `lab-1-dev:help:seed-clock` closed as `moved-up` with reason `timeout` — verify: `python3 -c 'import json,sys; [print(r["reason"]) for r in map(json.loads, open(sys.argv[1])) if r["kind"] == "help.moved-up" and r["help_id"] == "0199a6f0-0200-7000-8000-000000000200"]' "$RUN_DIR/evidence/tc-2105-requests.jsonl"` prints `timeout`  
**And** a new request opened at `delivery-manager` whose `parent_id` is that request — verify: `python3 -c 'import json,sys; [print(r["step"], r["parent_id"]) for r in map(json.loads, open(sys.argv[1])) if r["kind"] == "help.opened" and r.get("parent_id") == "0199a6f0-0200-7000-8000-000000000200"]' "$RUN_DIR/evidence/tc-2105-requests.jsonl"` prints `delivery-manager 0199a6f0-0200-7000-8000-000000000200`  
**And** the new request carries the five fields again and a `runner` writer — verify: `python3 -c 'import json,sys; [print(r["agent"], len(r["looked"]), r["blocked"][:15]) for r in map(json.loads, open(sys.argv[1])) if r["kind"] == "help.opened" and r.get("parent_id") == "0199a6f0-0200-7000-8000-000000000200"]' "$RUN_DIR/evidence/tc-2105-requests.jsonl"` prints `runner 1 A seed request`  
**And** the `moved-up` line comes before the new request in the file — verify: `python3 -c 'import json,sys; rows=[json.loads(line) for line in open(sys.argv[1])]; moved=[n for n,r in enumerate(rows) if r["kind"] == "help.moved-up" and r["help_id"] == "0199a6f0-0200-7000-8000-000000000200"][0]; opened=[n for n,r in enumerate(rows) if r.get("parent_id") == "0199a6f0-0200-7000-8000-000000000200"][0]; print(moved < opened)' "$RUN_DIR/evidence/tc-2105-requests.jsonl"` prints `True`  
**And** the sleep-covered request is still open — verify: `python3 -c 'import json,sys; print([r["kind"] for r in map(json.loads, open(sys.argv[1])) if r.get("help_id") == "0199a6f0-0201-7000-8000-000000000201"])' "$RUN_DIR/evidence/tc-2105-requests.jsonl"` prints `[]`  
**And** the request with the 30-minute wait is still open — verify: `python3 -c 'import json,sys; print([r["kind"] for r in map(json.loads, open(sys.argv[1])) if r.get("help_id") == "0199a6f0-0204-7000-8000-000000000204"])' "$RUN_DIR/evidence/tc-2105-requests.jsonl"` prints `['help.replied']`  

**Cleanup**:
```bash
# The moved request stays: TC-2.10-06 reads the same ladder. The scratch home is removed at teardown.
true
```

## Observed

1. The `loop` fired 75 seconds after the runner opened its socket (log time 08:13:27). It closed
   `lab-1-dev:help:seed-clock` as `moved-up` with reason `timeout` and opened
   `runner:help-step:0199a6f0-0200-…` at `delivery-manager`, agent `runner`, `parent_id` the seeded request,
   with the five fields again.
2. The `help.moved-up` line sat before the new request in the file (line 11 before line 12).
3. The sleep-covered `lab-1-validator:help:seed-sleep` stayed open: its five-minute span minus the logged
   three-minute sleep is two awake minutes. No line named it.
4. The `lab-1-dev:help:seed-wait` request stayed open too: its 30-minute wait reply set the clock, and only
   five awake minutes had passed since it.
5. The Delivery Manager's inbox gained one `help` item per move.
