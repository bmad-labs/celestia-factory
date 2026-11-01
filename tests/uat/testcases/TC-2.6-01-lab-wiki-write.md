# TC-2.6-01: `wiki write` replaces the page, archives the old one, logs it, and lists every page

Proves Story 2.6 acceptance criterion 1 on a real runner: a Lab Agent writes a page of its own Lab Wiki,
a first write creates the folders, a second write of the same page keeps the old text in that wiki's
`archive/`, every write appends one line to `log.md`, and `index.md` lists every page.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-19`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-26/home`, served by the real `runner_app.py`
(`--repo acme/uat26`) from a scratch copy of `runtime/` whose `config/` loads and whose
`AppTokenOnFirstUse` answers a stand-in token. Each shell registers itself in `registry/sessions.json`
with `write-session.py`, so the runner binds the caller by its process tree (AD-2). No GitHub, no
keychain, no product repo.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] No Lab 1 Wiki exists (verify: `test ! -e "$FACTORY_STATE/labs/lab-1/wiki"`)

---

### TC-2.6-01: Three writes, two pages, one archived version

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.wiki.write.md`; `README.md` D24; `06-data-modeling/README.md` "Layout of `.factory/`"

**Given** a shell is registered as `lab-1-dev`  
**When** it writes `testing/seed-user.md`, then `notes.md`, then replaces `testing/seed-user.md`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab One Dev"
  C="$FACTORY_HOME/bin/celestia"; E="$RUN_DIR/evidence"
  "$C" wiki write > "$E/tc-2601-first.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:seed-user", "wiki": "lab-1", "page": "testing/seed-user.md", "text": "# Seed user\n\nOne seed user serves every test.\n", "log_line": "testing/seed-user: why tests share one seed user"}
JSON
  echo "exit=$?" >> "$E/tc-2601-first.json"
  "$C" wiki write > "$E/tc-2601-second.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:notes", "wiki": "lab-1", "page": "notes.md", "text": "# Notes\n\nSecond page.\n", "log_line": "notes: a second page"}
JSON
  echo "exit=$?" >> "$E/tc-2601-second.json"
  "$C" wiki write > "$E/tc-2601-replace.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:seed-user-2", "wiki": "lab-1", "page": "testing/seed-user.md", "text": "# Seed user\n\nOne seed user serves every test and every e2e run.\n", "log_line": "testing/seed-user: the e2e run shares it too"}
JSON
  echo "exit=$?" >> "$E/tc-2601-replace.json"
'
```
**Then** each write answers `ok` with the page path under the Lab's wiki folder and exits 0 — verify: `head -1` of each `tc-2601-*.json` carries `"code": "CF000"` and `"path": "labs/lab-1/wiki/…"`, `tail -1` prints `exit=0`  
**And** the page holds the new text and the version it replaced is in the wiki's `archive/` — verify: `cat "$FACTORY_STATE/labs/lab-1/wiki/testing/seed-user.md"` and `ls "$FACTORY_STATE/labs/lab-1/wiki/archive/testing/"`  
**And** `log.md` holds exactly one line per write, in order, each stamped with its time — verify: `cat "$FACTORY_STATE/labs/lab-1/wiki/log.md"`  
**And** `index.md` lists both pages, sorted, one link each — verify: `cat "$FACTORY_STATE/labs/lab-1/wiki/index.md"`  

**Cleanup**:
```bash
rm -rf "$FACTORY_STATE/labs/lab-1/wiki"
```

## Observed (2026-11-01)

1. The three writes answered `labs/lab-1/wiki/testing/seed-user.md`, `labs/lab-1/wiki/notes.md` and
   `labs/lab-1/wiki/testing/seed-user.md`, each exit 0; the first created `wiki/`, `wiki/testing/`,
   `log.md` and `index.md`.
2. After the third write, `testing/seed-user.md` held "One seed user serves every test and every e2e run.",
   and `archive/testing/seed-user.20261101T043759874082Z.md` held "One seed user serves every test."
3. `log.md` held three lines:
   `- 2026-11-01T04:45:01Z testing/seed-user: why tests share one seed user`,
   `- 2026-11-01T04:45:01Z notes: a second page`,
   `- 2026-11-01T04:45:01Z testing/seed-user: the e2e run shares it too`.
4. `index.md` read `# Index`, a blank line, `- [notes.md](notes.md)`, `- [testing/seed-user.md](testing/seed-user.md)`.
