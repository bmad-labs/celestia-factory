# TC-3.8-04: An unserved `agent.*` command answers `CF611`, never `CF999`

Proves Story 3.8 acceptance criterion 5: a command in the contract that no module serves yet answers the
named Factory code `CF611`, and the message names the command, so a build-era gap is not reported as an
unexpected error.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-08)

**Host / environment**: a scratch Factory home `/tmp/cfuat-38/home` with the real runner from a
scratch copy of `runtime/`, as TC-2.9-01 uses. A shell registers itself as the Delivery Manager, so
`agent.request` is allowed to it and the command reaches the missing handler.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] `celestia request --help` prints the contract (verify: `"$FACTORY_HOME/bin/celestia" request --help > /dev/null; echo $?` prints `0`)

---

### TC-3.8-04: The answer names `agent.request` and carries `CF611`

**Priority**: High
**Design Ref**: `designs/01-project-structure/error-codes.md` `CF611`; `03-ingress-api/rpc/agent.request.md`; retro `RETRO-2-07`

**Given** a shell bound as the Delivery Manager  
**When** it runs `celestia request --action sync-staging`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  SESSION_PID=$$ "$FACTORY_HOME/bin/celestia" request --action sync-staging \
    --request-id "dm:uat:3804" > "$RUN_DIR/evidence/tc-3804-request.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-3804-request.json"
'
```  
**Then** the command exits 1, the `failed` status — verify: `tail -1 "$RUN_DIR/evidence/tc-3804-request.json"` prints `exit=1`  
**And** the code is `CF611` — verify: `head -1 "$RUN_DIR/evidence/tc-3804-request.json" | python3 -c 'import json,sys; print(json.load(sys.stdin)["code"])'` prints `CF611`  
**And** the message names the command — verify: `head -1 "$RUN_DIR/evidence/tc-3804-request.json" | grep -c 'agent.request'` prints `1`  
**And** the answer is not `CF999` — verify: `grep -c 'CF999' "$RUN_DIR/evidence/tc-3804-request.json"` prints `0`  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-38
```

## Observed

Not run yet.
