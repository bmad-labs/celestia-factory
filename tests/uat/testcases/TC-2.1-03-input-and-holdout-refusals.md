# TC-2.1-03: Input is refused with `CF101` naming the field, and a holdout ref with `CF103`

Proves Story 2.1 acceptance criterion 3 on a real runner: the input of an Agent command is one JSON
object or its flags, and the runner answers a schema mismatch with `CF101` naming the field. With any
flag, stdin is not read; with no flag, stdin is read only when input is ready at once
(`03-ingress-api/agent-commands.md:12`, CAP-2). It also proves that a path or text ref under the holdout
folder is refused with `CF103`.

**Status**: NOT RUN since the CAP-2 rule change (last PASS 2026-11-01,
`tests/uat/run/2026-11-01-08`, under the old stdin-wins rule).

**Host / environment**: the scratch Factory home of TC-2.1-02, and the real `celestia` CLI started from a
shell whose pid the registry names as `po` (every Role may call the three commands used here).

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The registry helper exists (verify: `test -f "$RUN_DIR/write-session.py"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)

---

### TC-2.1-03: A bad enum, a stdin object ignored under flags, a bad flag, and a holdout ref

**Priority**: Critical
**Design Ref**: `03-ingress-api/agent-commands.md` "How an Agent calls a command" (Input, Holdouts); `03-ingress-api/README.md` (Scope: `CF201`); `01-project-structure/error-codes.md` `CF101`, `CF103`; `ARCHITECTURE-SPINE.md` AD-10

**Given** no session named `po` is registered yet  
**When** a shell registers itself as `po` and runs four Agent commands  
```bash
sh -c '
  echo $$ > "$RUN_DIR/evidence/tc-2103-agent-pid.txt"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" records tail --record nope \
    > "$RUN_DIR/evidence/tc-2103-cf101-enum.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2103-cf101-enum.json"
  printf %s "{\"record\": \"nope\", \"n\": 1}" | "$FACTORY_HOME/bin/celestia" records tail --record diary \
    > "$RUN_DIR/evidence/tc-2103-stdin-ignored.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2103-stdin-ignored.json"
  "$FACTORY_HOME/bin/celestia" records tail --n five \
    > "$RUN_DIR/evidence/tc-2103-cf101-flag.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2103-cf101-flag.json"
  "$FACTORY_HOME/bin/celestia" channel post --request-id "po:channel:0001" --channel general \
    --to "[\"architect\"]" --topic "Holdout" \
    --text "Read .ai-aftifacts/planning-artifacts/holdouts/HS-07.md" \
    > "$RUN_DIR/evidence/tc-2103-cf103.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2103-cf103.json"
'
```  
**Then** the bad enum is refused `CF101`, names the field, and exits 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2103-cf101-enum.json"` starts `{"status": "invalid", "code": "CF101", "message": "record: 'nope' is not one of` and `tail -1` prints `exit=2`  
**And** the stdin object is ignored under the flags, because `--record diary` answers the flagged command and exits 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2103-stdin-ignored.json"` starts `{"status": "ok", "code": "CF000"` and holds no `CF101`, and `tail -1` prints `exit=0`. A read of that stdin object would have refused it `CF101` naming `record: 'nope'`  
**And** a number flag that holds no number is refused `CF101` naming the flag — verify: `head -1 "$RUN_DIR/evidence/tc-2103-cf101-flag.json"` prints `{"status": "invalid", "code": "CF101", "message": "--n must be a whole number, not 'five'"}` and `tail -1` prints `exit=2`  
**And** the holdout ref is refused `CF103` and exits 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2103-cf103.json"` prints `{"status": "refused", "code": "CF103", "message": "Holdout files are not served by Factory commands"}` and `tail -1` prints `exit=3`  
**And** no Channel message was written for the refused post — verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl"` succeeds  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-2103-agent-pid.txt"
```

## Observed (2026-11-01, under the old stdin-wins rule)

| Command | Answer | Exit |
| --- | --- | --- |
| `records tail --record nope` | `CF101`, `record: 'nope' is not one of [...]` | 2 |
| `records tail --record diary` with `{"record": "nope"}` on stdin | `CF101`, `record: 'nope' is not one of [...]` | 2 |
| `records tail --n five` | `CF101`, `--n must be a whole number, not 'five'` | 2 |
| `channel post` with a holdout path in `--text` | `CF103`, `Holdout files are not served by Factory commands` | 3 |

The stdin object won over the flag, and no `general` Channel file exists after the refused post.

Under CAP-2 the second row changes: the same call must answer `CF000` and exit 0, because the flags win
and stdin is not read. The case is NOT RUN for that rule; the table above is the old rule's run.
