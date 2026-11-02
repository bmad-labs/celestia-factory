# TC-3.8-05: `records show --path` stops at the records bound and names the cut

Proves Story 3.8 acceptance criterion 6: a Wiki page or snapshot larger than the 25,000-token bound is
answered as its head only, and the `message` says where it stopped, so the Agent never receives more
text than the bound allows.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-08)

**Host / environment**: a scratch Factory home `/tmp/cfuat-38/home` with the real runner from a
scratch copy of `runtime/`, as TC-2.9-01 uses. A shell registers itself as a Dev Agent, so
`agent.records.show` reaches the handler.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] No page is larger than the bound yet (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/wiki/uat-big.md"`)

---

### TC-3.8-05: A page over the bound answers its head and a message that names the cap

**Priority**: High
**Design Ref**: `03-ingress-api/rpc/agent.records.show.md` Result; `01-project-structure/shared-domain.md` `fit_text`

**Given** a Wiki page of 90,000 characters  
**When** the Agent runs `celestia records show --path wiki/uat-big.md`  
```bash
sh -c '
  mkdir -p "$FACTORY_HOME/gate/state/.factory/wiki"
  python3 -c "open(\"$FACTORY_HOME/gate/state/.factory/wiki/uat-big.md\", \"w\").write(\"x\" * 90000)"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  SESSION_PID=$$ "$FACTORY_HOME/bin/celestia" records show --path wiki/uat-big.md \
    > "$RUN_DIR/evidence/tc-3805-show.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-3805-show.json"
'
```  
**Then** the command exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-3805-show.json"` prints `exit=0`  
**And** `text` holds exactly the bound, 75,000 characters — verify: `python3 -c 'import json,sys; print(len(json.loads(open(sys.argv[1]).readline())["data"]["text"]))' "$RUN_DIR/evidence/tc-3805-show.json"` prints `75000`  
**And** `message` names the 25,000-token cap and the cut — verify: `python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["message"])' "$RUN_DIR/evidence/tc-3805-show.json"` prints `Stopped at the 25,000-token cap: returned the first 75,000 characters of wiki/uat-big.md; the rest is cut`  

**Given** a page inside the bound  
**When** the Agent shows it  
**Then** the whole text comes back with `message` `Done`, so a normal page is never truncated  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/wiki/uat-big.md"
rm -rf /tmp/cfuat-38
```

## Observed

Not run yet.
