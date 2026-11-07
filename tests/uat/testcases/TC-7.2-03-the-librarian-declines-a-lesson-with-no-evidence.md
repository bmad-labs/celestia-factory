# TC-7.2-03: The Librarian declines a lesson with no evidence

Proves Story 7.2 acceptance criterion 2 (`epics.md:1827-1828`, FR-22): a proposal whose lesson stands on
nothing is declined with a reason, the proposer can read that reason, and the proposal closes once — a
retry with the same reason answers the first close, a retry with another reason is refused `CF104`, and a
fold of the declined proposal is refused `CF101` before any page, log line or index is written.

**Status**: PENDING — written for the Story 7.2 VM run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The proposal is
seeded as a record and its file, because `celestia wiki propose` already refuses a lesson with no
evidence; the decline and the proposer's read are the real commands, each from its own registered shell.
No real GitHub, keychain, product repo, Claude Code turn or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-7.2-03: one declined close, its reason, the idempotent retry and `CF104` on another reason

**Priority**: Critical
**Design Ref**: `designs/03-ingress-api/rpc/agent.wiki.decline.md`;
`designs/02-factory-records/P_WIKI_CLOSED.schema.json`; `epics.md:1827-1828`; AD-2

**Given** a fresh harness home with one seeded proposal, and a Dev Agent shell plus an Operations Director shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7203-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7203-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PROPOSAL=0199a6f0-0720-7000-8000-000000000720
python3 - "$FACTORY" "$PROPOSAL" <<'PY'
import json, pathlib, sys
factory, proposal = pathlib.Path(sys.argv[1]), sys.argv[2]
(factory / "wiki-proposals").mkdir(parents=True, exist_ok=True)
(factory / "wiki-proposals/team-speed.md").write_text(
    "# Team speed\n\n## Lesson\n\nSmaller Stories merge faster.\n", encoding="utf-8")
record = {
    "id": proposal, "time": "2026-11-07T09:00:00Z", "agent": "lab-1-dev",
    "kind": "wiki.proposed", "request_id": "lab-1-dev:wiki-propose:team-speed",
    "proposal_path": "wiki-proposals/team-speed.md", "topic": "team speed",
}
(factory / "wiki-proposals/index.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
PY
echo "$PROPOSAL" > "$RUN_DIR/evidence/tc-7203-proposal-id.txt"
for path in wiki-proposals/index.jsonl wiki-proposals/team-speed.md; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
# The two seeded files and their journal lines are written before this restart, so the state commit does
# not read them as a stray change made behind the runner's back.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-7203-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7203-harness-2.txt"
cat > "$RUN_DIR/evidence/tc-7203-decline-request.json" <<JSON
{"request_id": "operations-director:wiki-decline:team-speed",
 "proposal_id": "$PROPOSAL",
 "reason": "The lesson links no Decision Record, issue or merged PR, so it stands on nothing"}
JSON
cat > "$RUN_DIR/evidence/tc-7203-decline-again-request.json" <<JSON
{"request_id": "operations-director:wiki-decline:team-speed:2",
 "proposal_id": "$PROPOSAL",
 "reason": "Declined twice by mistake"}
JSON
cat > "$RUN_DIR/evidence/tc-7203-fold-request.json" <<JSON
{"request_id": "operations-director:wiki:testing-refused", "wiki": "factory",
 "page": "testing/refused.md", "text": "# Refused\n\nThis fold must not land.",
 "log_line": "testing/refused: a declined proposal cannot fold", "closes": ["$PROPOSAL"]}
JSON
# One long-lived subshell per Role: the runner binds the caller by its process tree, so a shared pid
# would let the last registered Role answer both calls (AD-2).
(
  while [ ! -e "$RUN_DIR/evidence/tc-7203-od-go" ]; do sleep 1; done
  celestia wiki decline < "$RUN_DIR/evidence/tc-7203-decline-request.json" \
    > "$RUN_DIR/evidence/tc-7203-decline.json" 2>&1
  while [ ! -e "$RUN_DIR/evidence/tc-7203-retry-go" ]; do sleep 1; done
  celestia wiki decline < "$RUN_DIR/evidence/tc-7203-decline-request.json" \
    > "$RUN_DIR/evidence/tc-7203-decline-retry.json" 2>&1
  celestia wiki decline < "$RUN_DIR/evidence/tc-7203-decline-again-request.json" \
    > "$RUN_DIR/evidence/tc-7203-decline-again.json" 2>&1
  celestia wiki write < "$RUN_DIR/evidence/tc-7203-fold-request.json" \
    > "$RUN_DIR/evidence/tc-7203-fold.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7203-dev-go" ]; do sleep 1; done
  celestia records tail --record wiki-proposals --n 200 \
    > "$RUN_DIR/evidence/tc-7203-tail.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7203-od-session.txt" 2>&1
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7203-dev-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_OD" "$STANDIN_DEV" > "$RUN_DIR/evidence/tc-7203-standins.txt"
cat "$RUN_DIR/evidence/tc-7203-od-session.txt" "$RUN_DIR/evidence/tc-7203-dev-session.txt"
```  
**Then** the runner restarted over the seeded home, and its warm-up printed all three exit lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7203-harness-2.txt"` prints `3`)  
**And** the proposal record and its file are in place (verify: `test -s "$FACTORY/wiki-proposals/team-speed.md"; echo $?` prints `0`)  
**And** each Role is registered from its own shell (verify: `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7203-od-session.txt"` prints `1` and `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7203-dev-session.txt"` prints `1`)  
**And** both stand-ins are live pids (verify: `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7203-standins.txt")"; echo $?` prints `0`)  

**When** the Operations Director declines it with a reason  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PROPOSAL=$(cat "$RUN_DIR/evidence/tc-7203-proposal-id.txt")
: > "$RUN_DIR/evidence/tc-7203-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7203-decline.json" && break
  sleep 1
done
python3 - "$FACTORY" "$PROPOSAL" > "$RUN_DIR/evidence/tc-7203-closed.txt" <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in (pathlib.Path(sys.argv[1]) / "wiki-proposals/index.jsonl").read_text().splitlines()]
closes = [row for row in rows if row["kind"] == "wiki.proposal-closed"]
print("closes", len(closes))
if closes:
    row = closes[0]
    print("result", row["result"])
    print("reason", row["reason"])
    print("key", row["request_id"] == f"operations-director:wiki-close:{sys.argv[2]}")
PY
cat "$RUN_DIR/evidence/tc-7203-decline.json" "$RUN_DIR/evidence/tc-7203-closed.txt"
```  
**Then** the decline answered `ok` with its record id (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline.json"` prints `1` and `grep -c '"record_id"' "$RUN_DIR/evidence/tc-7203-decline.json"` prints `1`)  
**And** one `wiki.proposal-closed` names it, `declined`, with the reason (verify: `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-closed.txt"` prints `1`, `grep -c '^result declined$' "$RUN_DIR/evidence/tc-7203-closed.txt"` prints `1`, and `grep -c '^reason The lesson links no Decision Record, issue or merged PR, so it stands on nothing$' "$RUN_DIR/evidence/tc-7203-closed.txt"` prints `1`)  
**And** its key is the derived `<agent>:wiki-close:<proposal id>` (verify: `grep -c '^key True$' "$RUN_DIR/evidence/tc-7203-closed.txt"` prints `1`)  

**When** the proposer reads the log and the Librarian retries the same decline, then changes its reason  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PROPOSAL=$(cat "$RUN_DIR/evidence/tc-7203-proposal-id.txt")
: > "$RUN_DIR/evidence/tc-7203-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7203-tail.json" && break
  sleep 1
done
python3 - "$RUN_DIR/evidence/tc-7203-tail.json" "$PROPOSAL" > "$RUN_DIR/evidence/tc-7203-read.txt" <<'PY'
import json, sys
rows = json.load(open(sys.argv[1]))["data"]["records"]
closed = [row for row in rows if row["kind"] == "wiki.proposal-closed" and row["proposal_id"] == sys.argv[2]]
print("closed", len(closed))
print("proposer_reads_reason", "stands on nothing" in closed[0]["reason"] if closed else False)
PY
: > "$RUN_DIR/evidence/tc-7203-retry-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7203-decline-retry.json" &&
    test -s "$RUN_DIR/evidence/tc-7203-decline-again.json" &&
    test -s "$RUN_DIR/evidence/tc-7203-fold.json" && break
  sleep 1
done
for path in wiki/testing/refused.md wiki/log.md wiki/index.md; do
  test -e "$FACTORY/$path"; echo "$path=$?" >> "$RUN_DIR/evidence/tc-7203-fold-paths.txt"
done
python3 - "$RUN_DIR/evidence/tc-7203-decline.json" "$RUN_DIR/evidence/tc-7203-decline-retry.json" \
  "$FACTORY" > "$RUN_DIR/evidence/tc-7203-retry.txt" <<'PY'
import json, pathlib, sys
first, retry = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
rows = [json.loads(line) for line in (pathlib.Path(sys.argv[3]) / "wiki-proposals/index.jsonl").read_text().splitlines()]
print("same", first["data"]["record_id"] == retry["data"]["record_id"])
print("closes", len([row for row in rows if row["kind"] == "wiki.proposal-closed"]))
PY
cat "$RUN_DIR/evidence/tc-7203-read.txt" "$RUN_DIR/evidence/tc-7203-decline-retry.json" \
  "$RUN_DIR/evidence/tc-7203-decline-again.json" "$RUN_DIR/evidence/tc-7203-fold.json" \
  "$RUN_DIR/evidence/tc-7203-fold-paths.txt" "$RUN_DIR/evidence/tc-7203-retry.txt"
```  
**Then** the proposer's read shows the one close and its reason (verify: `grep -c '^closed 1$' "$RUN_DIR/evidence/tc-7203-read.txt"` prints `1` and `grep -c '^proposer_reads_reason True$' "$RUN_DIR/evidence/tc-7203-read.txt"` prints `1`)  
**And** the retry with the same reason answered `ok` with the first record (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline-retry.json"` prints `1` and `grep -c '^same True$' "$RUN_DIR/evidence/tc-7203-retry.txt"` prints `1`)  
**And** the retry with another reason is refused `CF104` (verify: `grep -c '"code": "CF104"' "$RUN_DIR/evidence/tc-7203-decline-again.json"` prints `1` and `grep -c 'another reason' "$RUN_DIR/evidence/tc-7203-decline-again.json"` prints `1`)  
**And** a fold of the declined proposal is refused `CF101` before any write (verify: `grep -c '"code": "CF101"' "$RUN_DIR/evidence/tc-7203-fold.json"` prints `1` and `grep -c 'closed as declined' "$RUN_DIR/evidence/tc-7203-fold.json"` prints `1`)  
**And** the refused fold wrote no page, no log line and no index (verify: `grep -c '^wiki/testing/refused.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` prints `1`, `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` prints `1`, and `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` prints `1`)  
**And** the log still holds one close record (verify: `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-retry.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7203-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7203-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
