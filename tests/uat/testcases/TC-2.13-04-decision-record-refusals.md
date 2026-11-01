# TC-2.13-04: `decision record` refuses what it cannot record

Proves the refusals of Story 2.13 acceptance criterion 2: a copy needs a place the User can see, a linked
Escalation must exist, and one request id may carry only one decision.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-17`)

**Host / environment**: the same scratch home as TC-2.13-01 and TC-2.13-03; the record of
`delivery-manager:decision:uat:62` is on disk from TC-2.13-03.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)
- [ ] TC-2.13-03 ran in this home (verify: `grep -c decision.recorded "$FACTORY_HOME/gate/state/.factory/decisions.jsonl"` prints 1 or more)

---

### TC-2.13-04: a Decision Record with no issue and no PR is `CF101`

**Priority**: High
**Design Ref**: `03-ingress-api/rpc/agent.decision.record.md` "Errors"; `02-factory-records/decision.recorded.md`
"Fields" (`copy_url` is required)

**Given** the PO Agent heard the User approve the Blueprint reading  
**When** it records the decision and names no issue or PR for the copy  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po "Sucrose" >/dev/null
celestia decision record <<'JSON' > "$RUN_DIR/evidence/tc-21304-no-copy.json"
{"request_id": "po:decision:uat:reading", "subject": "blueprint-reading", "question": "Did I read the Blueprint right?", "user_words": "yes", "where": "session 6f1c2d3e, turn 4"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21304-no-copy-exit.txt"
cat "$RUN_DIR/evidence/tc-21304-no-copy.json" "$RUN_DIR/evidence/tc-21304-no-copy-exit.txt"
grep -c '"issue", "comment"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21304-comments.txt"
echo "comments=$(cat "$RUN_DIR/evidence/tc-21304-comments.txt")"
```  
**Then** the answer is `invalid` with `CF101` naming `post_on` and the exit code is `2`  
**And** no `gh issue comment` ran  

### TC-2.13-04 (second part): an Escalation id no record holds is `CF102`

**Priority**: High

**Given** a Decision Record that links an Escalation  
**When** the id names no Escalation of this Factory  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia decision record <<'JSON' > "$RUN_DIR/evidence/tc-21304-unknown.json"
{"request_id": "delivery-manager:decision:uat:unknown", "subject": "escalation", "question": "Should it unlock?", "user_words": "yes", "where": "issue 60", "escalation_id": "0199a6f0-0200-7000-8000-0000000002ff"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21304-unknown-exit.txt"
cat "$RUN_DIR/evidence/tc-21304-unknown.json" "$RUN_DIR/evidence/tc-21304-unknown-exit.txt"
```  
**Then** the answer is `invalid` with `CF102` and the exit code is `2`  

### TC-2.13-04 (third part): the same request id with other words is `CF104`

**Priority**: High

**Given** the decision of TC-2.13-03  
**When** the same request id comes with other words  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
ESCALATION=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["escalation_id"])' \
  "$RUN_DIR/evidence/tc-21303-open.json")
echo "$ESCALATION" > "$RUN_DIR/evidence/tc-21304-escalation.txt"
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-21304-reused.json"
{"request_id": "delivery-manager:decision:uat:62", "subject": "escalation", "question": "Should a locked account unlock by itself after 15 minutes?", "user_words": "no, only an admin", "where": "issue 60", "escalation_id": "$ESCALATION"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21304-reused-exit.txt"
cat "$RUN_DIR/evidence/tc-21304-reused.json" "$RUN_DIR/evidence/tc-21304-reused-exit.txt"
```  
**Then** the answer is `invalid` with `CF104` and the exit code is `2`  

**Cleanup**:
```bash
true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-17/summary.md`.
