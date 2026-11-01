# TC-2.9-04: `contacts set` replaces the file whole, and only the Delivery Manager may run it

Proves Story 2.9 acceptance criterion 2 on a real runner: the Delivery Manager's `celestia contacts set`
replaces `.factory/contacts.json` with the new `may_message` lists — an Agent the new lists leave out is gone —
and every other Role is refused with `CF201` and writes nothing.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-13`).

**Host / environment**: the scratch home of TC-2.9-01. An old `contacts.json` holding only `po` is in place, so
"never merges" is observable.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The old file holds `po` and nothing else (verify: `python3 -c 'import json,sys; print(sorted(json.load(open(sys.argv[1]))["may_message"]))' "$FACTORY_HOME/gate/state/.factory/contacts.json"` prints `['po']`)

---

### TC-2.9-04: The DM replaces the lists; the PO is refused

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.contacts.set.md`; `06-data-modeling/contacts.schema.json`; `README.md` D20; `ARCHITECTURE-SPINE.md` AD-3

**Given** the file holds an old `may_message` map with `po`, and the `delivery-manager` and `po` sessions are registered  
**When** the Delivery Manager sets two new lists, then the PO tries the same command  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  "$FACTORY_HOME/bin/celestia" contacts set > "$RUN_DIR/evidence/tc-2904-set.json" 2>&1 <<JSON
{"request_id": "delivery-manager:contacts:epic-2", "contacts": {"lab-1-dev": ["lab-1-validator", "delivery-manager"], "lab-1-validator": ["lab-1-dev", "delivery-manager"]}}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2904-set.json"
  cp "$FACTORY_HOME/gate/state/.factory/contacts.json" "$RUN_DIR/evidence/tc-2904-contacts.json"
  python3 -c "import json,sys; print(json.dumps(json.load(open(sys.argv[1]))[\"may_message\"], sort_keys=True))" \
    "$RUN_DIR/evidence/tc-2904-contacts.json" > "$RUN_DIR/evidence/tc-2904-lists.txt"
  old=$(shasum -a 256 "$RUN_DIR/evidence/tc-2904-contacts.json" | cut -d" " -f1)
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po
  "$FACTORY_HOME/bin/celestia" contacts set > "$RUN_DIR/evidence/tc-2904-po.json" 2>&1 <<JSON
{"request_id": "po:contacts:epic-2", "contacts": {"po": ["architect"]}}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2904-po.json"
  new=$(shasum -a 256 "$FACTORY_HOME/gate/state/.factory/contacts.json" | cut -d" " -f1)
  echo "same=$([ "$old" = "$new" ] && echo yes || echo no)" > "$RUN_DIR/evidence/tc-2904-unchanged.txt"
  ls "$FACTORY_HOME/gate/state/.factory/archive/contacts" 2>/dev/null \
    > "$RUN_DIR/evidence/tc-2904-archive.txt"
'  
**Then** the DM's call answers `path` `contacts.json` and exits 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2904-set.json"` carries `"path": "contacts.json"` and the exit line prints `exit=0`  
**And** the file carries the new lists alone — verify: `cat "$RUN_DIR/evidence/tc-2904-lists.txt"` prints the two Lab Agents and no `po`  
**And** `updated_by` is `delivery-manager` and `updated_at` is a date — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["updated_by"], d["updated_at"][-1])' "$RUN_DIR/evidence/tc-2904-contacts.json"` prints `delivery-manager Z`  
**And** the PO's call is refused with `CF201` and exits 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2904-po.json"` carries `"code": "CF201"` and the exit line prints `exit=3`  
**And** the refused call left the file alone — verify: `cat "$RUN_DIR/evidence/tc-2904-unchanged.txt"` prints `same=yes`  
**And** the replaced version is kept in `archive/contacts/` — verify: `wc -l < "$RUN_DIR/evidence/tc-2904-archive.txt"` prints `1`  

**Cleanup**:
```bash
rm -rf "$FACTORY_HOME/gate/state/.factory/contacts.json" "$FACTORY_HOME/gate/state/.factory/archive/contacts"
```

## Observed (2026-11-01)

1. The DM's call exited 0 and answered `{"path": "contacts.json"}`. The file held `updated_by`
   `delivery-manager`, an `updated_at` in UTC, and the two Lab Agents' lists only: the old `po` entry was gone,
   so the write replaced the file and did not merge.
2. The old version moved to `archive/contacts/<stamp>.json`: the snapshot store replaces the live file by temp
   file, `fsync` and rename, and keeps the previous version.
3. The PO's call exited 3 with `CF201` and the file's checksum did not change; the socket refuses a Role the
   command's list does not hold before the handler runs.
