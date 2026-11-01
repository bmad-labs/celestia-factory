# TC-2.4-03: `records show --record handover --id` answers a note in full

Proves Story 2.4 acceptance criterion 3 on a real runner, over a note this Story wrote: an Agent that has the
record id gets the whole note back, from its own folder or from another Agent's Lab folder, and an id in no
file is refused with `CF102`. The read is Story 2.3's; this case shows the note it writes is readable by it.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-11`).

**Host / environment**: the scratch home of TC-2.4-01, whose `po` note and `lab-1-dev` note already exist, and
the same real runner. The shell registering itself as `po` is the reader.

## Preconditions

- [ ] `po`'s note exists (verify: `test -f "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl"`)
- [ ] the Lab note exists (verify: `test -f "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/handover/notes.jsonl"`)
- [ ] the record ids are known (verify: `cat "$RUN_DIR/evidence/tc-2401-epic.json" "$RUN_DIR/evidence/tc-2402-checkpoint.json"`)

---

### TC-2.4-03: The checkpoint id of a doorbell is the id this read serves

**Priority**: Critical
**Design Ref**: `02-factory-records/handover.written.md` "Read by"; `05-claude-code-integration/compaction.md` "The focus note is fixed text plus the checkpoint id"; `03-ingress-api/rpc/agent.records.show.md`

**Given** a `po` note and a `lab-1-dev` checkpoint, each with its `record_id` from the write answer  
**When** a shell registered as `po` shows both by id, and one id that no file holds  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  C="$FACTORY_HOME/bin/celestia"
  PO_ID=$(sed -n "s/.*\"record_id\": \"\([^\"]*\)\".*/\1/p" "$RUN_DIR/evidence/tc-2401-epic.json")
  LAB_ID=$(sed -n "s/.*\"record_id\": \"\([^\"]*\)\".*/\1/p" "$RUN_DIR/evidence/tc-2402-checkpoint.json")
  echo "$PO_ID $LAB_ID" > "$RUN_DIR/evidence/tc-2403-ids.txt"
  "$C" records show --record handover --id "$PO_ID" > "$RUN_DIR/evidence/tc-2403-po.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2403-po.json"
  "$C" records show --record handover --id "$LAB_ID" > "$RUN_DIR/evidence/tc-2403-lab.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2403-lab.json"
  "$C" records show --record handover --id 0199a6f0-0999-7000-8000-000000000999 \
    > "$RUN_DIR/evidence/tc-2403-missing.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2403-missing.json"
'  
**Then** the `po` note comes back whole — verify: `head -1 "$RUN_DIR/evidence/tc-2403-po.json"` carries `"data": {"record": {` with `"kind": "handover.written"`, `"scope": "epic"`, `"work_unit": "epic-2"` and the full `text`, and `tail -1` prints `exit=0`  
**And** the Lab checkpoint comes back by id too, though another Agent wrote it — verify: `head -1 "$RUN_DIR/evidence/tc-2403-lab.json"` carries `"agent": "lab-1-dev"` and `"scope": "checkpoint"`, `tail -1` prints `exit=0`  
**And** an id no file holds answers `CF102` and exits 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2403-missing.json"` carries `"code": "CF102"` with a message ending `not found in handover`, `tail -1` prints `exit=2`

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2403-ids.txt"
```

## Observed (2026-11-01)

1. `records show --record handover --id 01a19465-7deb-751e-85cb-e4f6cff04a3c` answered one `record` object:
   `agent` `po`, `kind` `handover.written`, `scope` `epic`, `work_unit` `epic-2` and the text the write was
   given, exit 0.
2. The same call with `lab-1-dev`'s checkpoint id `01a19465-a5ab-7615-bb5e-998749af454b` answered the whole
   checkpoint, from its Lab folder, exit 0.
3. An id in no file answered `CF102` with the message
   `0199a6f0-0999-7000-8000-000000000999: not found in handover`, exit 2.
