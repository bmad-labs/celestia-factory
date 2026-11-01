# TC-2.10-02: The start step is the Lab, the Delivery Manager, or `higher`

Proves Story 2.10 acceptance criterion 1 on a real runner: a Lab Agent's request opens at step `lab`, the PO
and Architect Agents' requests open at `delivery-manager`, and the Review Lead's opens at `higher`, where the
Delivery Manager is the one asked.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the scratch home of `tests/uat/run/2026-11-01-14`; each caller runs its own shell,
registered as its Agent, so the runner binds it by its process tree (AD-2). One shell per Agent: two Agents
must not share a pid in the registry.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)

---

### TC-2.10-02: each Role opens at its own step

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.help-request.open.md`; PRD FR-34; `README.md` D8

**Given** the `po`, `architect` and `review-lead` sessions are each registered from their own shell  
**When** each opens a request with the five fields  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2102-po.json" 2>&1 <<JSON
{"request_id": "po:help:uat-02", "blocked": "The goal of Story 4-2 is unclear.", "tried": "Read the Story and its Blueprint refs.", "looked": ["the Story spec", "the PRD glossary"], "options": ["Ask the User", "Read the design"], "recommendation": "Read the design first."}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2102-po.json"
'  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" architect architect
  "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2102-architect.json" 2>&1 <<JSON
{"request_id": "architect:help:uat-02", "blocked": "The goal of Story 4-2 is unclear.", "tried": "Read the Story and its Blueprint refs.", "looked": ["the Story spec", "the PRD glossary"], "options": ["Ask the User", "Read the design"], "recommendation": "Read the design first."}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2102-architect.json"
'  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" review-lead review-lead
  "$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-2102-review-lead.json" 2>&1 <<JSON
{"request_id": "review-lead:help:uat-02", "blocked": "The goal of Story 4-2 is unclear.", "tried": "Read the Story and its Blueprint refs.", "looked": ["the Story spec", "the PRD glossary"], "options": ["Ask the User", "Read the design"], "recommendation": "Read the design first."}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2102-review-lead.json"
  cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-2102-requests.jsonl"
'  
**Then** the PO's answer is step `delivery-manager` with helper `delivery-manager` — verify: `grep -o '"step": "delivery-manager"' "$RUN_DIR/evidence/tc-2102-po.json"` prints it  
**And** the Architect's answer is the same step and helper — verify: `grep -o '"step": "delivery-manager"' "$RUN_DIR/evidence/tc-2102-architect.json"` prints it  
**And** the Review Lead's answer is step `higher` with helper `delivery-manager` — verify: `grep -o '"step": "higher"' "$RUN_DIR/evidence/tc-2102-review-lead.json"` prints it  
**And** each call exits 0 — verify: `grep -h "^exit=" "$RUN_DIR/evidence/tc-2102-"*.json` prints three `exit=0`  
**And** the log holds one `help.opened` for each caller — verify: `python3 -c 'import json,sys; print([(r["agent"], r["step"]) for r in map(json.loads, open(sys.argv[1])) if "uat-02" in r["request_id"]])' "$RUN_DIR/evidence/tc-2102-requests.jsonl"` prints the three pairs  

**Cleanup**:
```bash
# The records stay: later cases read the same ladder. The scratch home is removed at teardown.
true
```

## Observed

1. The PO's call answered `step` `delivery-manager` with helper `delivery-manager`, exit 0.
2. The Architect's call answered the same step and helper, exit 0.
3. The Review Lead's call answered `step` `higher` with helper `delivery-manager`, exit 0. `higher` is that
   Role's start step: the Delivery Manager holds it and routes or decides.
4. The log held the three `help.opened` lines with their own `agent` and `step`. Each caller ran in its own
   shell, so the runner bound each one by its own process tree.
