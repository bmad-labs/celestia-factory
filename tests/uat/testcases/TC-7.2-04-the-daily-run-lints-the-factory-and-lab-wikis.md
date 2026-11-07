# TC-7.2-04: The daily run lints the Factory Wiki and every Lab Wiki

Proves Story 7.2 acceptance criterion 3 (`epics.md:1830-1831`, FR-22): the daily run lints the Factory Wiki
and every Lab Wiki — index, links, duplicate first heading — writes one `notice` per finding to the
Operations Director for the Factory Wiki and to the Delivery Manager for a Lab Wiki, at most ten per wiki,
keys each notice `runner:wiki-lint:<day>:<folder>:<12 hex>` (the hex is
`sha256("\x1f".join((page, kind, target)))[:12]`), and records the day so a second loop does not lint
again.

**Status**: PENDING — written for the Story 7.2 VM run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the real
`runner_app.py`, whose `loop` runs the lint. A Dev Agent shell and an Operations Director shell write the
two pages through the real command; the case then breaks both Wikis with plain files, journals those
paths and restarts, then moves `registry/wiki-lint.json` to yesterday so the next `loop` tick is the day's
lint. No real GitHub, keychain, product repo, Claude Code turn or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-7.2-04: one Factory notice, one Lab notice, the finding keys, the cap, and no second lint that day

**Priority**: Critical
**Design Ref**: `designs/01-project-structure/modules.md` (`LintWikisUseCase`, `loop`);
`shared/domain/rules/wiki_lint.py`; `shared/domain/repositories/wiki_lint_day_repository.py`;
`epics.md:1830-1831`; AD-2

**Given** a fresh harness home, a Dev Agent shell and an Operations Director shell, then two broken Wikis  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7204-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7204-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
cat > "$RUN_DIR/evidence/tc-7204-lab-write-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki:lab-seed", "wiki": "lab-1", "page": "testing/seed-user.md",
 "text": "# Seed user\n\nOne seed user serves every test.", "log_line": "testing/seed-user: first page"}
JSON
cat > "$RUN_DIR/evidence/tc-7204-factory-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:factory-page", "wiki": "factory",
 "page": "testing/test-users.md",
 "text": "# Test users\n\nOne seed user serves the e2e tests.", "log_line": "testing/test-users: first page"}
JSON
# One long-lived subshell per Role: the runner binds the caller by its process tree, so the Factory write
# must come from the Operations Director's own shell, not the Dev Agent's (AD-2).
(
  while [ ! -e "$RUN_DIR/evidence/tc-7204-dev-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7204-lab-write-request.json" \
    > "$RUN_DIR/evidence/tc-7204-lab-write.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7204-od-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7204-factory-write-request.json" \
    > "$RUN_DIR/evidence/tc-7204-factory-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7204-dev-session.txt" 2>&1
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7204-od-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DEV" "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7204-standins.txt"
: > "$RUN_DIR/evidence/tc-7204-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7204-lab-write.json" && break
  sleep 1
done
: > "$RUN_DIR/evidence/tc-7204-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7204-factory-write.json" && break
  sleep 1
done
python3 - "$FACTORY" <<'PY'
import pathlib, sys
factory = pathlib.Path(sys.argv[1])
# A crash between a page write and its index line leaves an index that names a page which is gone; the
# Lab page keeps a link to a page nobody wrote.
index = factory / "wiki/index.md"
index.write_text(index.read_text() + "- [gone.md](gone.md)\n", encoding="utf-8")
page = factory / "labs/lab-1/wiki/testing/seed-user.md"
page.write_text(page.read_text() + "\nSee [the notes](notes/gone.md).\n", encoding="utf-8")
PY
for path in wiki/index.md labs/lab-1/wiki/testing/seed-user.md; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The edited files and their journal lines are in place before this restart, so the state commit reads them
# as the runner's own writes and not as a stray change.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7204-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7204-harness-2.txt"
cat "$RUN_DIR/evidence/tc-7204-lab-write.json" "$RUN_DIR/evidence/tc-7204-factory-write.json"
```  
**Then** both wikis were written by the real command (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-lab-write.json"` prints `1` and `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-factory-write.json"` prints `1`)  
**And** each Role is registered from its own shell (verify: `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7204-dev-session.txt"` prints `1` and `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7204-od-session.txt"` prints `1`)  
**And** the runner restarted over the edited trees, and its warm-up printed all three exit lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7204-harness-2.txt"` prints `3`)  

**When** the lint day is moved to yesterday and the loop runs  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY_HOME" <<'PY'
import datetime, json, pathlib, sys
home = pathlib.Path(sys.argv[1])
yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
path = home / "registry/wiki-lint.json"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps({"day": yesterday}) + "\n", encoding="utf-8")
print("yesterday", yesterday)
PY
sleep 75
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7204-notices.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
def notices(agent):
    path = factory / "agents" / agent / "inbox.jsonl"
    if not path.exists():
        return []
    return [row for row in map(json.loads, path.read_text().splitlines())
            if row["kind"] == "inbox.item" and row["item"] == "notice"]
for agent in ("operations-director", "delivery-manager"):
    items = notices(agent)
    print("agent", agent, len(items))
    for item in items:
        print("ref", item["ref"])
        print("key", item["request_id"])
lint_keys = [item["request_id"] for agent in ("operations-director", "delivery-manager")
             for item in notices(agent) if item["request_id"].startswith("runner:wiki-lint:")]
print("lint_keys", len(lint_keys))
print("lengths_ok", len(lint_keys) == 2 and all(len(key) <= 128 for key in lint_keys))
PY
python3 -c 'import json,sys; print("day", json.load(open(sys.argv[1]))["day"])' \
  "$FACTORY_HOME/registry/wiki-lint.json" > "$RUN_DIR/evidence/tc-7204-day.txt"
cat "$RUN_DIR/evidence/tc-7204-notices.txt" "$RUN_DIR/evidence/tc-7204-day.txt"
```  
**Then** the Operations Director holds one Factory notice that names the missing index entry (verify: `grep -c '^agent operations-director 1$' "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1` and `grep -c '^ref wiki/gone.md$' "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1`)  
**And** its key is the exact `runner:wiki-lint:<day>:<folder>:<12 hex>` over `gone.md`, `index-extra`, `gone.md` (verify: `grep -c "^key runner:wiki-lint:$(date +%F):wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' gone.md index-extra gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1`)  
**And** the Delivery Manager holds one Lab notice that names the broken link, resolved inside its page's folder (verify: `grep -c '^agent delivery-manager 1$' "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1`, `grep -c '^ref labs/lab-1/wiki/testing/seed-user.md$' "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1`, and `grep -c "^key runner:wiki-lint:$(date +%F):labs/lab-1/wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' testing/seed-user.md link-missing testing/notes/gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1`)  
**And** both keys fit the record schema's 128-character limit (verify: `grep -c '^lint_keys 2$' "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1` and `grep -c '^lengths_ok True$' "$RUN_DIR/evidence/tc-7204-notices.txt"` prints `1`)  
**And** the lint recorded today (verify: `grep -c "^day $(date +%F)$" "$RUN_DIR/evidence/tc-7204-day.txt"` prints `1`)  

**When** the loop runs again on the same day  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sleep 75
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7204-notices-2.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
path = factory / "agents/operations-director/inbox.jsonl"
items = [row for row in map(json.loads, path.read_text().splitlines())
         if row["kind"] == "inbox.item" and row["item"] == "notice"]
print("notices", len(items))
PY
cat "$RUN_DIR/evidence/tc-7204-notices-2.txt"
```  
**Then** the second loop wrote no notice (verify: `grep -c '^notices 1$' "$RUN_DIR/evidence/tc-7204-notices-2.txt"` prints `1`)  

**When** the Factory index breaks under twelve entries and the lint day is moved to yesterday again  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY" "$FACTORY_HOME" <<'PY'
import datetime, json, pathlib, sys
factory, home = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
entries = "".join(f"- [gone-{n}.md](gone-{n}.md)\n" for n in range(12))
(factory / "wiki/index.md").write_text(
    "# Index\n\n- [testing/test-users.md](testing/test-users.md)\n" + entries, encoding="utf-8")
yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
(home / "registry/wiki-lint.json").write_text(json.dumps({"day": yesterday}) + "\n", encoding="utf-8")
PY
for path in wiki/index.md; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The runner keeps its journal in memory, so the edit is read as the runner's own only by a new process,
# the same restart block 1 makes after journaling its two edited files.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7204-harness-3.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7204-harness-3.txt"
sleep 75
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7204-capped.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
refs = [(row["ref"], row["request_id"]) for row in
        map(json.loads, (factory / "agents/operations-director/inbox.jsonl").read_text().splitlines())
        if row["kind"] == "inbox.item" and row["item"] == "notice"]
gone = [key for ref, key in refs if pathlib.PurePosixPath(ref).name.startswith("gone-")]
print("capped", len(gone))
print("distinct", len(set(gone)))
print("total", len(refs))
PY
cat "$RUN_DIR/evidence/tc-7204-capped.txt"
```  
**Then** the runner restarted over the journaled index (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7204-harness-3.txt"` prints `3`)  
**And** the cap held at ten notices for the twelve findings (verify: `grep -c '^capped 10$' "$RUN_DIR/evidence/tc-7204-capped.txt"` prints `1`)  
**And** each of the ten carries its own finding key (verify: `grep -c '^distinct 10$' "$RUN_DIR/evidence/tc-7204-capped.txt"` prints `1`)  
**And** the day's earlier Factory notice is still there (verify: `grep -c '^total 11$' "$RUN_DIR/evidence/tc-7204-capped.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7204-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7204-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
