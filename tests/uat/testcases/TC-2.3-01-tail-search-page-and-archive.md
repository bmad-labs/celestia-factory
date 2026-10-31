# TC-2.3-01: `records tail` and `records search` answer one log, paged, across its archive

Proves Story 2.3 acceptance criteria 1 and 2 on a real runner: an Agent names a record of the canon
catalog, pages it with `n` or `limit`, and a log rolled into `archive/` is read as one whole log.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-09`).

**Host / environment**: a scratch Factory home at `/tmp/cfuat-23/home`, served by the real
`runner_app.py` (`--repo cfuat/uat23`), the real `celestia` CLI shim at `$FACTORY_HOME/bin/celestia`, and a
shell registered as `po` in `registry/sessions.json`, so the CLI's process tree binds to that session. The
`.factory/` tree is the one `seed-records.py` of the run wrote.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The registry helper exists (verify: `test -f "$RUN_DIR/write-session.py"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] Three `help.opened` records hold `seed user`: two in `help/requests.jsonl`, one in `archive/help/requests/`

---

### TC-2.3-01: A tail of two, a search that cuts, and a match that lives in the archive

**Priority**: Critical
**Design Ref**: `02-factory-records/README.md` (Index: `help.opened` → `help/requests.jsonl`); `03-ingress-api/rpc/agent.records.tail.md`, `agent.records.search.md`; `03-ingress-api/agent-commands.md` "Size"; `01-project-structure/modules.md` `reading`; `ARCHITECTURE-SPINE.md` AD-5

**Given** no session named `po` is registered yet  
**When** a shell registers itself as `po` and runs the three reads  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2301-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" records tail --record diary --n 2 \
    > "$RUN_DIR/evidence/tc-2301-tail.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2301-tail.json"
  "$FACTORY_HOME/bin/celestia" records search --record help --query "seed user" \
    > "$RUN_DIR/evidence/tc-2301-search-archive.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2301-search-archive.json"
  "$FACTORY_HOME/bin/celestia" records search --record help --query "seed user" --limit 1 \
    > "$RUN_DIR/evidence/tc-2301-search-limit.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2301-search-limit.json"
'
```  
**Then** the tail answers the newest two of the three `po` diary records, in time order — verify: `head -1 "$RUN_DIR/evidence/tc-2301-tail.json"` prints `{"status": "ok", "code": "CF000", "message": "Done", "data": {"records": [` and `head -1 … | python3 -c 'import json,sys; print([r["text"] for r in json.load(sys.stdin)["data"]["records"]])'` prints `['Story 1-2: planned the login form.', 'Story 1-3: planned the login form.']`  
**And** the unfiltered search answers all three matches, the archived one included — verify: the same command over `tc-2301-search-archive.json` prints `3` records and one `question` of `seed user from the archive`, with `tail -1` printing `exit=0`  
**And** the search answers newest first — verify: the same command prints the `question` list `['seed user question 2', 'seed user question 1', 'seed user from the archive']` in that order  
**And** `--limit 1` holds the rest back and says so — verify: `head -1 "$RUN_DIR/evidence/tc-2301-search-limit.json"` carries `"message": "1 of 3 matches, newest first; pass a larger limit for more"` and one record  
**And** every answer is one line of JSON — verify: `wc -l < "$RUN_DIR/evidence/tc-2301-tail.json"` prints `2` (the answer line and the exit line)  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2301-agent-pid.txt"
```
