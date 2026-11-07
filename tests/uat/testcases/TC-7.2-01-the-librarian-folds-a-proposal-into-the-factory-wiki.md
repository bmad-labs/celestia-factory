# TC-7.2-01: The Librarian folds a proposal into the Factory Wiki

Proves Story 7.2 acceptance criterion 1 and its second half (`epics.md:1820-1825`, FR-22, D24): the
Operations Director reads an open Wiki Proposal, writes the Factory Wiki page with `celestia wiki write`,
and the runner closes the proposal with one `wiki.proposal-closed {result: merged, page}` keyed by the
proposal, so a retry writes no second close, no second log line and no archive copy.

**Status**: PENDING — written for the Story 7.2 VM run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the
real `runner_app.py`. The case registers two long-lived shells as sessions and calls the real
`celestia wiki propose` and `celestia wiki write` from inside them. No real GitHub, keychain, product
repo, Claude Code turn or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-7.2-01: one folded proposal, one merged close, no second close or log line on a retry

**Priority**: Critical
**Design Ref**: `designs/03-ingress-api/rpc/agent.wiki.write.md`;
`designs/02-factory-records/wiki.proposal-closed.md`; `epics.md:1820-1825`; D24; AD-2

**Given** a fresh harness home, a Dev Agent shell, an Operations Director shell, and one request file for each  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7201-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7201-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
cat > "$RUN_DIR/evidence/tc-7201-proposal-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki-propose:test-users", "slug": "test-users", "topic": "test users",
 "text": "Use one seed user for the App Validator and the e2e tests."}
JSON
# Each call runs inside the long-lived subshell whose pid `write-session.py` registers: the runner binds
# the caller by its process tree, so one shell per Role (AD-2). A shared pid would let the last
# registered Role answer every call.
(
  while [ ! -e "$RUN_DIR/evidence/tc-7201-dev-go" ]; do sleep 1; done
  celestia wiki propose < "$RUN_DIR/evidence/tc-7201-proposal-request.json" \
    > "$RUN_DIR/evidence/tc-7201-proposal.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7201-od-go" ]; do sleep 1; done
  celestia records tail --record wiki-proposals --n 200 \
    > "$RUN_DIR/evidence/tc-7201-proposals-tail.json" 2>&1
  PROPOSAL=$(awk '$1 == "proposal" {print $2}' "$RUN_DIR/evidence/tc-7201-proposal-id.txt")
  celestia wiki write < "$RUN_DIR/evidence/tc-7201-write-request.json" \
    > "$RUN_DIR/evidence/tc-7201-write.json" 2>&1
  while [ ! -e "$RUN_DIR/evidence/tc-7201-retry-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7201-write-request.json" \
    > "$RUN_DIR/evidence/tc-7201-write-2.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7201-dev-session.txt" 2>&1
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7201-od-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DEV" "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7201-standins.txt"
: > "$RUN_DIR/evidence/tc-7201-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7201-proposal.json" && break
  sleep 1
done
python3 - "$RUN_DIR/evidence/tc-7201-proposal.json" > "$RUN_DIR/evidence/tc-7201-proposal-id.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1]))
print("proposal", answer["data"]["record_id"])
print("path", answer["data"]["proposal_path"])
PY
cat "$RUN_DIR/evidence/tc-7201-proposal-id.txt"
PROPOSAL=$(awk '$1 == "proposal" {print $2}' "$RUN_DIR/evidence/tc-7201-proposal-id.txt")
cat > "$RUN_DIR/evidence/tc-7201-write-request.json" <<JSON
{"request_id": "operations-director:wiki:testing-test-users", "wiki": "factory",
 "page": "testing/test-users.md",
 "text": "# Test users\n\nUse one seed user for the App Validator and the e2e tests.",
 "log_line": "testing/test-users: new page from proposal test-users",
 "closes": ["$PROPOSAL"]}
JSON
: > "$RUN_DIR/evidence/tc-7201-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7201-write.json" && break
  sleep 1
done
python3 - "$RUN_DIR/evidence/tc-7201-proposals-tail.json" > "$RUN_DIR/evidence/tc-7201-open.txt" <<'PY'
import json, sys
records = json.load(open(sys.argv[1]))["data"]["records"]
closed = {row.get("proposal_id") for row in records if row["kind"] == "wiki.proposal-closed"}
open_ones = [row for row in records if row["kind"] == "wiki.proposed" and row["id"] not in closed]
print("open", len(open_ones))
PY
python3 - "$FACTORY" "$PROPOSAL" > "$RUN_DIR/evidence/tc-7201-wiki.txt" <<'PY'
import json, pathlib, sys
factory, proposal = pathlib.Path(sys.argv[1]), sys.argv[2]
page = (factory / "wiki/testing/test-users.md").read_text()
index = (factory / "wiki/index.md").read_text()
log = (factory / "wiki/log.md").read_text()
rows = [json.loads(line) for line in (factory / "wiki-proposals/index.jsonl").read_text().splitlines()]
closes = [row for row in rows if row["kind"] == "wiki.proposal-closed"]
print("page", page.splitlines()[0])
print("listed", "- [testing/test-users.md](testing/test-users.md)" in index)
print("log_lines", len(log.splitlines()))
print("closes", len(closes))
if closes:
    row = closes[0]
    print("result", row["result"], row["page"])
    print("key", row["request_id"] == f"operations-director:wiki-close:{proposal}")
PY
cat "$RUN_DIR/evidence/tc-7201-open.txt" "$RUN_DIR/evidence/tc-7201-wiki.txt"
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7201-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7201-harness.txt"` prints `1`)  
**And** each Role is registered from its own shell (verify: `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7201-dev-session.txt"` prints `1` and `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7201-od-session.txt"` prints `1`)  
**And** both stand-ins are live pids (verify: `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7201-standins.txt")"; echo $?` prints `0`)  
**And** the Dev Agent's proposal landed `ok` with its record id and its file (verify: `grep -c '^proposal ' "$RUN_DIR/evidence/tc-7201-proposal-id.txt"` prints `1` and `grep -c '^path wiki-proposals/test-users.md$' "$RUN_DIR/evidence/tc-7201-proposal-id.txt"` prints `1`)  
**And** the proposal log holds one open proposal before the fold (verify: `grep -c '^open 1$' "$RUN_DIR/evidence/tc-7201-open.txt"` prints `1`)  
**And** the fold answered `ok` with the page path (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7201-write.json"` prints `1` and `grep -c '"path": "wiki/testing/test-users.md"' "$RUN_DIR/evidence/tc-7201-write.json"` prints `1`)  
**And** the page holds the learned text, `index.md` lists it, and `log.md` gained one line (verify: `grep -c '^page # Test users$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` prints `1`, `grep -c '^listed True$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` prints `1`, and `grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` prints `1`)  
**And** one `wiki.proposal-closed` names the proposal with `merged` and the page, keyed by the Operations Director and the proposal (verify: `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` prints `1`, `grep -c '^result merged testing/test-users.md$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` prints `1`, and `grep -c '^key True$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` prints `1`)  

**When** the same write is retried with the same request id  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7201-retry-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7201-write-2.json" && break
  sleep 1
done
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7201-retry.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in (factory / "wiki-proposals/index.jsonl").read_text().splitlines()]
print("closes", len([row for row in rows if row["kind"] == "wiki.proposal-closed"]))
print("log_lines", len((factory / "wiki/log.md").read_text().splitlines()))
print("archive", (factory / "wiki/archive").exists())
PY
cat "$RUN_DIR/evidence/tc-7201-write-2.json" "$RUN_DIR/evidence/tc-7201-retry.txt"
```  
**Then** the retry still answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7201-write-2.json"` prints `1`)  
**And** the proposal still has exactly one close record (verify: `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7201-retry.txt"` prints `1`)  
**And** the retry added no log line and no archive copy (verify: `grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7201-retry.txt"` prints `1` and `grep -c '^archive False$' "$RUN_DIR/evidence/tc-7201-retry.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7201-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7201-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
