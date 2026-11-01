# TC-2.6-02: Only the Lab's Agents and the Delivery Manager write a Lab Wiki; the Factory Wiki is refused

Proves Story 2.6 acceptance criterion 2 on a real runner: another Lab's Dev is refused `CF201`, a shared
Role outside the catalog is refused `CF201`, the Delivery Manager's write of the Factory Wiki is refused
`CF201` until the Librarian exists, an absolute or dotted page is `CF101`, and `closes` on a Lab Wiki is
`CF101`. Nothing is written by a refused call.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-19`).

**Host / environment**: the scratch home and runner of TC-2.6-01. The case writes its own page first, so
it depends on no earlier case.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)

---

### TC-2.6-02: Two Role refusals, the Factory Wiki, and three page refusals

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.wiki.write.md` "Errors" (CF101 before CF201); `README.md` D17, D19

**Given** shells registered as `lab-1-dev`, `lab-2-dev`, `po` and `delivery-manager`  
**When** Lab 1's Dev writes its page, then each of the others sends one write the design refuses  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab One Dev"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-own.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:refusal-baseline", "wiki": "lab-1", "page": "testing/baseline.md", "text": "# Baseline\n\nA page the refused writes leave alone.\n", "log_line": "testing/baseline: the baseline page"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-own.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-2-dev dev "Lab Two Dev"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-other-lab.json" 2>&1 <<JSON
{"request_id": "lab-2-dev:wiki:baseline", "wiki": "lab-1", "page": "testing/baseline.md", "text": "# Baseline\n", "log_line": "testing/baseline: other lab"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-other-lab.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po "Nahida"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-po.json" 2>&1 <<JSON
{"request_id": "po:wiki:lab-1", "wiki": "lab-1", "page": "x.md", "text": "# X\n", "log_line": "x"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-po.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-factory.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:factory-x", "wiki": "factory", "page": "testing/x.md", "text": "# X\n", "log_line": "testing/x: new"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-factory.json"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-absolute.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:absolute", "wiki": "lab-1", "page": "/etc/hosts.md", "text": "# X\n", "log_line": "absolute"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-absolute.json"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-dotted.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:dotted", "wiki": "lab-1", "page": "../outside.md", "text": "# X\n", "log_line": "dotted"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-dotted.json"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-closes.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:closes", "wiki": "lab-1", "page": "closed.md", "text": "# X\n", "log_line": "closes", "closes": ["01a19000-0000-7000-8000-000000000042"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-closes.json"
'
```
**Then** Lab 1's own write answers `ok`, exit 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2602-own.json"` carries `"code": "CF000"`  
**And** `lab-2-dev` writing Lab 1 is refused `CF201` naming the Lab, exit 3, and the page keeps its text — verify: `head -1 "$RUN_DIR/evidence/tc-2602-other-lab.json"` and `head -1 "$FACTORY_STATE/labs/lab-1/wiki/testing/baseline.md"`  
**And** `po` is refused `CF201` by the Role allow-list, exit 3 — verify: `head -1 "$RUN_DIR/evidence/tc-2602-po.json"` carries `"code": "CF201"`  
**And** the Delivery Manager's Factory Wiki write is refused `CF201` naming the Librarian, exit 3, and `$FACTORY_STATE/wiki/` does not exist — verify: `head -1 "$RUN_DIR/evidence/tc-2602-factory.json"` and `test ! -e "$FACTORY_STATE/wiki"`  
**And** the absolute page and the dotted page are refused `CF101` naming `page`, exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2602-absolute.json"` and `head -1 "$RUN_DIR/evidence/tc-2602-dotted.json"`  
**And** `closes` on a Lab Wiki is refused `CF101` naming `closes`, exit 2, and no `closed.md` exists — verify: `head -1 "$RUN_DIR/evidence/tc-2602-closes.json"` and `test ! -e "$FACTORY_STATE/labs/lab-1/wiki/closed.md"`  

**Cleanup**:
```bash
rm -f "$FACTORY_STATE/labs/lab-1/wiki/x.md" "$FACTORY_STATE/labs/lab-1/wiki/closed.md" "$FACTORY_STATE/labs/lab-1/wiki/testing/baseline.md"
```

## Observed (2026-11-01)

1. Lab 1's Dev wrote `labs/lab-1/wiki/testing/baseline.md`, exit 0.
2. `lab-2-dev` answered `CF201` "lab-1 is not your Lab's Wiki; a Lab Wiki takes that Lab's Agents and the
   Delivery Manager", exit 3; `testing/baseline.md` still opened with `# Baseline`.
3. `po` answered `CF201` "Your Role cannot use this command", exit 3, from the runner's allow-list.
3. The Delivery Manager's `wiki: factory` answered `CF201` "The Factory Wiki is the Librarian's; send a
   Wiki Proposal with `celestia wiki propose`", exit 3; no `wiki/` folder exists.
4. `/etc/hosts.md` and `../outside.md` answered `CF101` "page: … does not match
   `^[a-z0-9][a-z0-9/_-]*\.md$`", exit 2.
5. `closes` answered `CF101` "closes: only the Factory Wiki closes Wiki Proposals; name none on a Lab
   Wiki", exit 2; no `closed.md` was written.
