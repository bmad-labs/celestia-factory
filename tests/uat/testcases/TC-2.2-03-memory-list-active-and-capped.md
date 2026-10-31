# TC-2.2-03: `memory list` answers the active Memory, newest first, under the 25,000-token cap

Proves the boot read of Story 2.2 acceptance criterion 4: the command the Role skill names answers the
notes the Agent still holds (added minus retired), newest first, and a long Memory cannot flood the boot
read.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-10`).

**Host / environment**: the scratch Factory home of TC-2.2-01 at `/tmp/cfuat-22/home`, served by the real
`runner_app.py`. TC-2.2-02 left two notes in `po`'s Memory, one of them retired; `seed-long-memory.py` then
wrote 200 notes of about 3,000 characters into the Operations Director's Memory, the way `memory add`
writes one.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] `po`'s Memory holds two added notes and two retirements (verify: `wc -l < "$FACTORY_HOME/gate/state/.factory/agents/po/memory/entries.jsonl"` prints `4`)
- [ ] The seed script exists (verify: `test -f "$RUN_DIR/seed-long-memory.py"`)

---

### TC-2.2-03: One active note, then a cut page of 200

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.memory.list.md`; `03-ingress-api/_api.json` `agent.memory.list`; `ARCHITECTURE-SPINE.md` AD-1 Boot; `03-ingress-api/agent-commands.md` "Size"

**Given** `po` still holds one note, its second, and one retirement  
**When** a shell registers itself as `po` and lists its Memory, then the long Memory is seeded and the Operations Director lists its own  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" memory list > "$RUN_DIR/evidence/tc-2203-list-po.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2203-list-po.json"
'
python3 "$RUN_DIR/seed-long-memory.py"
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" operations-director operations-director
  "$FACTORY_HOME/bin/celestia" memory list > "$RUN_DIR/evidence/tc-2203-list-cap.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2203-list-cap.json"
'
```  
**Then** `po` is answered the one note a later retirement did not name — verify: `head -1 "$RUN_DIR/evidence/tc-2203-list-po.json"` holds exactly one entry, topic `boot order`, and `tail -1` prints `exit=0`  
**And** an entry carries `id`, `topic`, `text` and `time` and nothing else — verify: the entry's keys are `["id", "topic", "text", "time"]`  
**And** the long Memory stops at the cap and says so — verify: `head -1 "$RUN_DIR/evidence/tc-2203-list-cap.json"` carries `"message": "Stopped at the 25,000-token cap: returned the newest 23 of 200 notes"` and `tail -1` prints `exit=0`  
**And** the answered page is newest first and under the cap — verify: the same file parsed as JSON prints `23` entries, the first topic `long note 200`, the last `long note 178`, and the answer line is 71,945 characters, about 23,982 tokens by the documented three-characters-per-token estimate  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/agents/operations-director/memory/entries.jsonl"
rmdir "$FACTORY_HOME/gate/state/.factory/agents/operations-director/memory" 2>/dev/null
```
