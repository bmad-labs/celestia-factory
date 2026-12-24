# TC-2.12-02: Only the three Roles ask the User, and only from inside a session

Proves Story 2.12 acceptance criterion 1 (last part): a Role that is not the Delivery Manager, the Review
Lead or the Operations Director is refused with `CF201`, and a process outside a Factory session with
`CF207`. Neither reaches GitHub.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-16`)

**Host / environment**: the same scratch home as TC-2.12-01. The stand-in `gh` logs every call.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)

---

### TC-2.12-02: a Dev Agent is refused, and writes nothing on GitHub

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.escalation.open.md` "Errors"; FR-16

**Given** a shell registered as a Dev Agent  
**When** it runs `celestia escalation open`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Sucrose" >/dev/null
grep -c '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21202-creates-before.txt"
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21202-dev.json"
{"request_id": "lab-1-dev:escalation:uat", "escalation_kind": "decision", "question": "?", "context": "x", "options": ["a", "b"], "recommendation": "a", "default": "a", "default_safe": true, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: a.", "The Factory goes on with: b."]}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21202-dev-exit.txt"
cat "$RUN_DIR/evidence/tc-21202-dev.json" "$RUN_DIR/evidence/tc-21202-dev-exit.txt"
grep -c '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21202-creates-after.txt"
diff "$RUN_DIR/evidence/tc-21202-creates-before.txt" "$RUN_DIR/evidence/tc-21202-creates-after.txt" \
  > "$RUN_DIR/evidence/tc-21202-creates.diff"
cat "$RUN_DIR/evidence/tc-21202-creates.diff"
```  
**Then** the answer is `refused` with `CF201` and the exit code is `3`  
**And** no `issue create` reached the stand-in `gh` — the `diff` printed nothing  

### TC-2.12-02 (second part): a shell outside every session is refused with CF207

**Priority**: Critical

**Given** a shell that is not registered in the registry  
**When** it runs `celestia escalation open`  
```bash
. "$RUN_DIR/env.sh"
python3 - "$FACTORY_HOME/registry/sessions.json" "$$" <<'PY'
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
print("registered-pids:", [entry["pid"] for entry in document["sessions"]])
print("this-pid:", int(sys.argv[2]), "bound:", any(entry["pid"] == int(sys.argv[2]) for entry in document["sessions"]))
PY
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21202-user.json"
{"request_id": "user:escalation:uat", "escalation_kind": "decision", "question": "?", "context": "x", "options": ["a", "b"], "recommendation": "a", "default": "a", "default_safe": true, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: a.", "The Factory goes on with: b."]}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21202-user-exit.txt"
cat "$RUN_DIR/evidence/tc-21202-user.json" "$RUN_DIR/evidence/tc-21202-user-exit.txt"
```  
**Then** the answer is `refused` with `CF207` and the exit code is `3`  
**And** no issue was opened for it — verify: `grep -c '"user:escalation:uat"' "$UAT_GH_LOG"` prints `0`  

**Cleanup**:
```bash
true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-16/summary.md`.
