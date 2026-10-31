# TC-2.1-02: The runner refuses a command outside the caller's Role with `CF201`

Proves Story 2.1 acceptance criterion 2 on a real runner: an Agent bound to a session is allowed to call
only the commands `agent-commands.md` lists for its Role. A Dev Agent calls `celestia contacts set`, which
belongs to the Delivery Manager alone, and the runner refuses it with `CF201`; the same caller's
`celestia inbox`, which every Role may call, still answers. So the refusal is the Role rule, not a broken
caller.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-08`).

**Host / environment**: a scratch Factory home served by the real `runner_app.py`, and the real
`celestia` CLI started from a shell whose pid the registry names as `lab-1-dev` (Role `dev`). Two
registered sessions: `lab-1-dev` and, for the neighbouring case, `po`. No GitHub, no keychain, no product
repo, no Claude Code turn.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The registry helper exists (verify: `test -f "$RUN_DIR/write-session.py"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)

---

### TC-2.1-02: A Dev Agent is refused `contacts set`, and its `inbox` still works

**Priority**: Critical
**Design Ref**: `03-ingress-api/agent-commands.md` "Commands per Role (D19)"; `03-ingress-api/README.md` "Identity and response shape" (Scope); `01-project-structure/error-codes.md` `CF201`; `ARCHITECTURE-SPINE.md` AD-2

**Given** no session named `lab-1-dev` is registered yet  
**When** a shell registers itself as `lab-1-dev` with Role `dev` and runs `celestia contacts set` from inside it  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2102-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  "$FACTORY_HOME/bin/celestia" contacts set --request-id "lab-1-dev:contacts:0001" --contacts "{}" \
    > "$RUN_DIR/evidence/tc-2102-cf201.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2102-cf201.json"
  "$FACTORY_HOME/bin/celestia" inbox > "$RUN_DIR/evidence/tc-2102-inbox.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2102-inbox.json"
'
```  
**Then** the call is refused `CF201` and the exit code is 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2102-cf201.json"` prints `{"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}` and `tail -1` prints `exit=3`  
**And** the caller is bound to the session, because its `inbox` answers — verify: `head -1 "$RUN_DIR/evidence/tc-2102-inbox.json"` prints `{"status": "ok", "code": "CF000", "message": "Nothing waiting", "data": {"items": []}}` and `tail -1` prints `exit=0`  
**And** the registered session is the one that ran the CLI — verify: `python3 -c 'import json,os,sys; s=json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"]; print([(e["agent_id"], e["role"], e["pid"]) for e in s])'` names `('lab-1-dev', 'dev', <the pid in tc-2102-agent-pid.txt>)`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-2102-agent-pid.txt"
```

## Observed (2026-11-01)

`celestia contacts set` from the bound `lab-1-dev` shell answered
`{"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}` and exited 3.
The same shell's `celestia inbox` answered `{"status": "ok", "code": "CF000", "message": "Nothing
waiting", "data": {"items": []}}` and exited 0, which proves the process tree bound to the registered
session and that only the Role rule refused the first call.
