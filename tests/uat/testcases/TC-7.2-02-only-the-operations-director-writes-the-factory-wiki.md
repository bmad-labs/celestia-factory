# TC-7.2-02: Only the Operations Director writes the Factory Wiki

Proves Story 7.2 acceptance criterion 1's last half (`epics.md:1825`, FR-22): any other Role that asks to
write the Factory Wiki is refused with `CF201` before any page, log line or index entry lands, while the
Operations Director's own call is served. The `celestia wiki decline` command is served to the Operations
Director and to no other Role.

**Status**: PENDING — written for the Story 7.2 VM run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. Three
long-lived shells are registered as sessions with different Roles and each calls the real `celestia`
command from inside its own shell. No real GitHub, keychain, product repo, Claude Code turn or User tmux
server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-7.2-02: `CF201` for every other Role, on the write and on the decline

**Priority**: Critical
**Design Ref**: `designs/03-ingress-api/rpc/agent.wiki.write.md` (CF201);
`designs/03-ingress-api/agent-commands.md` (Roles per command); `epics.md:1825`; AD-11; AD-2

**Given** a fresh harness home, one request file per call, and a DM, a Dev Agent and an Operations Director shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7202-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7202-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
cat > "$RUN_DIR/evidence/tc-7202-dm-write-request.json" <<'JSON'
{"request_id": "delivery-manager:wiki:factory-notes", "wiki": "factory", "page": "notes.md",
 "text": "# Notes\n\nThe DM tried this.", "log_line": "notes: dm write"}
JSON
cat > "$RUN_DIR/evidence/tc-7202-dev-write-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki:factory-notes", "wiki": "factory", "page": "notes.md",
 "text": "# Notes\n\nThe Dev Agent tried this.", "log_line": "notes: dev write"}
JSON
cat > "$RUN_DIR/evidence/tc-7202-dev-decline-request.json" <<'JSON'
{"request_id": "lab-1-dev:wiki-decline:x",
 "proposal_id": "0199a6f0-0600-7000-8000-000000000600",
 "reason": "a Dev Agent is not the Librarian"}
JSON
cat > "$RUN_DIR/evidence/tc-7202-od-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:factory-notes", "wiki": "factory", "page": "notes.md",
 "text": "# Notes\n\nThe Librarian wrote this.", "log_line": "notes: first factory page"}
JSON
# One long-lived subshell per Role: the runner binds the caller by its process tree, so a shared pid
# would let the last registered Role answer for all three (AD-2).
(
  while [ ! -e "$RUN_DIR/evidence/tc-7202-dm-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7202-dm-write-request.json" \
    > "$RUN_DIR/evidence/tc-7202-dm-write.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7202-dev-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7202-dev-write-request.json" \
    > "$RUN_DIR/evidence/tc-7202-dev-write.json" 2>&1
  celestia wiki decline < "$RUN_DIR/evidence/tc-7202-dev-decline-request.json" \
    > "$RUN_DIR/evidence/tc-7202-dev-decline.json" 2>&1
  sleep 3600
) & STANDIN_DEV=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-7202-od-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7202-od-write-request.json" \
    > "$RUN_DIR/evidence/tc-7202-od-write.json" 2>&1
  celestia wiki decline --help > "$RUN_DIR/evidence/tc-7202-decline-help.txt" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-7202-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_DEV python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 7-2 \
  > "$RUN_DIR/evidence/tc-7202-dev-session.txt" 2>&1
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7202-od-session.txt" 2>&1
printf '%s %s %s\n' "$STANDIN_DM" "$STANDIN_DEV" "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7202-standins.txt"
cat "$RUN_DIR/evidence/tc-7202-dm-session.txt" "$RUN_DIR/evidence/tc-7202-dev-session.txt" \
  "$RUN_DIR/evidence/tc-7202-od-session.txt"
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt"` prints `1`)  
**And** each Role is registered from its own shell (verify: `grep -c 'registered delivery-manager delivery-manager' "$RUN_DIR/evidence/tc-7202-dm-session.txt"` prints `1`, `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7202-dev-session.txt"` prints `1`, and `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7202-od-session.txt"` prints `1`)  
**And** the three stand-ins are live pids (verify: `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7202-standins.txt")"; echo $?` prints `0`)  

**When** the Delivery Manager asks to write the Factory Wiki  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7202-dm-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7202-dm-write.json" && break
  sleep 1
done
for path in wiki/notes.md wiki/log.md wiki/index.md; do
  test -e "$FACTORY/$path"; echo "$path=$?" >> "$RUN_DIR/evidence/tc-7202-dm-paths.txt"
done
cat "$RUN_DIR/evidence/tc-7202-dm-write.json" "$RUN_DIR/evidence/tc-7202-dm-paths.txt"
```  
**Then** the runner refused with `CF201` (verify: `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dm-write.json"` prints `1` and `grep -c '"status": "refused"' "$RUN_DIR/evidence/tc-7202-dm-write.json"` prints `1`)  
**And** the message names the Librarian (verify: `grep -c 'Librarian' "$RUN_DIR/evidence/tc-7202-dm-write.json"` prints `1`)  
**And** the refusal wrote no page, no log line and no index (verify: `grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` prints `1`, `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` prints `1`, and `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` prints `1`)  

**When** the Dev Agent asks the same and then asks to decline a proposal  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7202-dev-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7202-dev-decline.json" &&
    test -s "$RUN_DIR/evidence/tc-7202-dev-write.json" && break
  sleep 1
done
for path in wiki/notes.md wiki/log.md wiki/index.md; do
  test -e "$FACTORY/$path"; echo "$path=$?" >> "$RUN_DIR/evidence/tc-7202-dev-paths.txt"
done
cat "$RUN_DIR/evidence/tc-7202-dev-write.json" "$RUN_DIR/evidence/tc-7202-dev-decline.json" \
  "$RUN_DIR/evidence/tc-7202-dev-paths.txt"
```  
**Then** the Factory write is refused with `CF201` (verify: `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-write.json"` prints `1`)  
**And** the decline is refused with `CF201` before any proposal is read (verify: `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-decline.json"` prints `1`)  
**And** the two refusals wrote no page, no log line and no index (verify: `grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` prints `1`, `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` prints `1`, and `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` prints `1`)  

**When** the Operations Director asks for the same Factory page and reads the decline contract  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7202-od-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7202-od-write.json" &&
    test -s "$RUN_DIR/evidence/tc-7202-decline-help.txt" && break
  sleep 1
done
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-7202-od-page.txt" <<'PY'
import pathlib, sys
factory = pathlib.Path(sys.argv[1])
print("page", (factory / "wiki/notes.md").read_text().splitlines()[0])
print("log_lines", len((factory / "wiki/log.md").read_text().splitlines()))
print("listed", "- [notes.md](notes.md)" in (factory / "wiki/index.md").read_text())
PY
cat "$RUN_DIR/evidence/tc-7202-od-write.json" "$RUN_DIR/evidence/tc-7202-decline-help.txt" \
  "$RUN_DIR/evidence/tc-7202-od-page.txt"
```  
**Then** the Librarian's write answered `ok` with the page path (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7202-od-write.json"` prints `1` and `grep -c '"path": "wiki/notes.md"' "$RUN_DIR/evidence/tc-7202-od-write.json"` prints `1`)  
**And** the page holds the Librarian's text, one log line and one index entry (verify: `grep -c '^page # Notes$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` prints `1`, `grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` prints `1`, and `grep -c '^listed True$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` prints `1`)  
**And** the decline contract names its three fields and the errors it can answer (verify: `grep -c '^celestia wiki decline — agent.wiki.decline$' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` prints `1`, `python3 -c 'import sys; text = open(sys.argv[1]).read(); print(all(field in text for field in ("request_id", "proposal_id", "reason")))' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` prints `True`, and `grep -c 'CF201' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` prints `1`)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7202-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-7202-standins.txt")" \
  "$(awk '{print $3}' "$RUN_DIR/evidence/tc-7202-standins.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
