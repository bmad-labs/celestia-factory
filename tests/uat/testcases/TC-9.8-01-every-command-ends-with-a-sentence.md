# TC-9.8-01: Every command ends with a sentence

Proves Story 9.8 (`epics.md:2403-2422`; CAP-8 `SPEC.md:120-125`; D10, D11, D12; FR-43, NFR-7; AD-1,
D26): `stop` prints a progress line at least every 5 s and ends `Stopped. No Agent runs.` with exit 0,
`status` answers `stopped` with exit 0 when no job is loaded, `open` opens the window because iTerm2 has
no window even when a stale tmux client exists, and a refused view answers `CF613` with one sentence and
no raw AppleScript.

**Status**: **NOT RUN** — drivable on `factory-lab` once this branch is deployed to the runtime, not
scheduled. No block below has run.

**Host / environment**: the VM `factory-lab`, its installed scratch product
`/Users/admin/uat/celestia-factory-test`, its Factory home and the `celestia` CLI shim. The host is not
the test bed.

**Harness gate**: Control PARTIAL — the agent drives `celestia`, `tmux` and `launchctl`; a refused macOS
automation prompt in scenario 4 needs the GUI (`tart-box vnc` or `tart-box gui` with `cua-vm`).
Observation FULL for scenarios 1–3 — the CLI's stdout, its exit code, `launchctl print`, the tmux client
list and the System Events window count are read back; the product's own summary is never the
observation.

**Priority**: Critical.

**Design ref**: `epics.md:2403-2422`; CAP-8 (`SPEC.md:120-125`); D10, D11, D12; FR-43, NFR-7; AD-1, D26;
`designs/04-egress-api/macos-host.md:22-31`; `designs/03-ingress-api/user-control.md:9,26`;
`designs/01-project-structure/shared-domain.md:141`; `designs/01-project-structure/error-codes.md:61`.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export PRODUCT="${PRODUCT:-/Users/admin/uat/celestia-factory-test}"
export CELESTIA="${CELESTIA:-$FACTORY_HOME/bin/celestia}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export HARNESS="$PROJECT_ROOT/tests/uat/harness"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The VM is up and its GUI session is logged in: `tart-box status` reports `factory-lab is on`  
- [ ] The deployed runtime is this branch:
  `grep -c "def window_open" "$FACTORY_HOME/runtime/$(jq -r .sha "$FACTORY_HOME/registry/runtime.json")/celestia/shared/api/impl/macos_iterm_api.py"`
  prints `1`  
- [ ] iTerm2 is installed at `/Applications/iTerm.app` and `System Events` allows `osascript` to read it  
- [ ] The first view command answers the System Events prompt: allow it, and write
  `allowed` to `"$RUN_DIR/evidence/tc-9801-grant.txt"` (a step, not a hidden tweak)  
- [ ] iTerm2 is 3.6 or later and its tmux pair is set, so a successful open says the exact sentence:
  quit iTerm2 if it runs, wait until `System Events` reports no `iTerm2` process, then
  `defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 2` and
  `defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool true`; `defaults read
  com.googlecode.iterm2 OpenTmuxWindowsIn` prints `2` and
  `defaults read com.googlecode.iterm2 AutoHideTmuxClientSession` prints `1` (iTerm2 can rewrite the
  domain on quit, so both writes and the read follow the quit)  
- [ ] The Factory runs one court with at least one live Agent: `"$CELESTIA" status` starts with `Running.`  
- [ ] `factory.toml` sets a budget line high enough for the day  

---

### Scenario 1: stop speaks every five seconds and ends with the stopped sentence

**Priority**: Critical
**Design Ref**: `epics.md:2408-2410`; D10; CAP-8

**Given** a running Factory whose Agents are saving their work  
```bash
export FACTORY_HOME CELESTIA RUN_DIR
"$CELESTIA" status > "$RUN_DIR/evidence/tc-9801-s1-status-before.txt" 2>&1
```  
**When** the User runs `celestia stop` and its stderr is kept with timestamps  
```bash
export CELESTIA RUN_DIR
( "$CELESTIA" stop > "$RUN_DIR/evidence/tc-9801-s1-stop.out" 2> "$RUN_DIR/evidence/tc-9801-s1-stop.err" ;
  echo "$?" > "$RUN_DIR/evidence/tc-9801-s1-stop.exit" ) &
STOP_PID=$!
started=$(date +%s)
while kill -0 "$STOP_PID" 2>/dev/null; do
  printf '%s %s\n' "$(($(date +%s) - started))" "$(tail -1 "$RUN_DIR/evidence/tc-9801-s1-stop.err" 2>/dev/null)"
  sleep 1
done > "$RUN_DIR/evidence/tc-9801-s1-lines.txt"
wait "$STOP_PID"
```  
**Then** at least one progress line appears in every five-second window after the first  
(verify: each line in `tc-9801-s1-lines.txt` names an Agent count or says the record is being read; gaps
between changed lines are at most 5 s, and the count of lines is at least the wait in seconds divided by 5)  

**And** the command ends with `Stopped. No Agent runs.` and exit 0  
(verify: `cat tc-9801-s1-stop.out` ends with `Stopped. No Agent runs.` and `cat tc-9801-s1-stop.exit`
prints `0`)  

---

### Scenario 2: status on a stopped Factory answers stopped, not a refusal

**Priority**: Critical
**Design Ref**: `epics.md:2412-2414`; D10

**Given** the previous scenario's `stop` booted the launchd job out  
```bash
export FACTORY_HOME RUN_DIR
launchctl print "gui/$(id -u)/dev.celestia.$(basename "$FACTORY_HOME").runner" \
  > "$RUN_DIR/evidence/tc-9801-s2-launchctl.txt" 2>&1
```  
**When** the User runs `celestia status` with no runner listening  
```bash
export CELESTIA RUN_DIR
"$CELESTIA" status --json > "$RUN_DIR/evidence/tc-9801-s2-status.json" 2>&1
echo "$?" > "$RUN_DIR/evidence/tc-9801-s2-status.exit"
```  
**Then** it answers `stopped` with exit 0, not `CF601`  
(verify: `jq -r '.data.state' tc-9801-s2-status.json` prints `stopped`,
`jq -r '.data.summary'` starts with `Stopped. No Agent runs.`, `jq -r '.code'` prints `CF000`, and
`cat tc-9801-s2-status.exit` prints `0`)  

---

### Scenario 3: open judges the iTerm2 window, not a stale tmux client

**Priority**: Critical
**Design Ref**: `epics.md:2416-2418`; D12; D26

**Given** a running Factory and iTerm2 quit with a tmux control client left behind  
```bash
export FACTORY_HOME PRODUCT CELESTIA RUN_DIR
export HARNESS="${HARNESS:?export HARNESS to tests/uat/harness}"
# Scenario 1 stopped the Factory; start it again before the view path.
"$CELESTIA" start "$PRODUCT" > "$RUN_DIR/evidence/tc-9801-s3-start.txt" 2>&1
"$HARNESS/wait_until.sh" 60 5 -- tmux -L celestia has-session -t factory
"$CELESTIA" open > "$RUN_DIR/evidence/tc-9801-s3-open-before.txt" 2>&1
osascript -e 'tell application "System Events" to if exists process "iTerm2" then return count of windows of process "iTerm2"
return 0' > "$RUN_DIR/evidence/tc-9801-s3-windows-before.txt" 2>&1
osascript -e 'tell application "iTerm2" to quit'
"$HARNESS/wait_until.sh" 30 1 -- sh -c \
  '! osascript -e '\''tell application "System Events" to exists process "iTerm2"'\'' | grep -q true'
# The list is taken after the quit: a client that dies with the app is not a stale client.
tmux -L celestia list-clients -F '#{client_name}' > "$RUN_DIR/evidence/tc-9801-s3-clients-before.txt" 2>&1
test -s "$RUN_DIR/evidence/tc-9801-s3-clients-before.txt" \
  && echo stale-client-present > "$RUN_DIR/evidence/tc-9801-s3-stale.txt" \
  || echo no-client > "$RUN_DIR/evidence/tc-9801-s3-stale.txt"
```  
**When** the User runs `celestia open` with iTerm2 closed and the client list unchanged  
```bash
export CELESTIA RUN_DIR
"$CELESTIA" open > "$RUN_DIR/evidence/tc-9801-s3-open.out" 2>&1
echo "$?" > "$RUN_DIR/evidence/tc-9801-s3-open.exit"
osascript -e 'tell application "System Events" to if exists process "iTerm2" then return count of windows of process "iTerm2"
return 0' > "$RUN_DIR/evidence/tc-9801-s3-windows-after.txt" 2>&1
```  
**Then** it opens one iTerm2 window and says so  
(verify: `cat tc-9801-s3-open.out` is `Opened the Factory view in iTerm2 (Factory and Labs tabs).`,
`cat tc-9801-s3-open.exit` prints `0`, and `cat tc-9801-s3-windows-after.txt` prints a number `1` or
more; `cat tc-9801-s3-stale.txt` read `stale-client-present`, so tmux alone would have answered "already
open")  

> When the post-quit client list is empty, this scenario is BLOCKED for the stale-client leg; the open
> still proves the window path, but not AC3's "even if a stale tmux client exists".

**And** no run of the command wrote the AppleScript tell block to its answer  
(verify: `grep -c 'tell application' tc-9801-s3-open.out` prints `0`)  

---

### Scenario 4: a refused view answers CF613 with one sentence

**Priority**: Critical
**Design Ref**: `epics.md:2420-2422`; D11; `error-codes.md:61`

**Given** macOS refuses the automation grant to iTerm2 (System Settings → Privacy & Security →  
Automation: turn `osascript` off for iTerm2, or reset it and answer Don't Allow)  
```bash
export FACTORY_HOME PRODUCT CELESTIA RUN_DIR
export HARNESS="${HARNESS:?export HARNESS to tests/uat/harness}"
# Scenario 3 can only fail its open leg; the Factory must still run for this one.
"$CELESTIA" start "$PRODUCT" > "$RUN_DIR/evidence/tc-9801-s4-start.txt" 2>&1
"$HARNESS/wait_until.sh" 60 5 -- tmux -L celestia has-session -t factory
# Close the scenario-3 view: an open window answers ALREADY_ATTACHED, never the refusal.
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
"$HARNESS/wait_until.sh" 30 1 -- sh -c \
  '! osascript -e '\''tell application "System Events" to exists process "iTerm2"'\'' | grep -q true'
# The grant is a GUI step: record it, do not fake it.
printf '%s\n' "automation denied for osascript -> iTerm2" \
  > "$RUN_DIR/evidence/tc-9801-s4-grant.txt"
```  
**When** the User runs `celestia open --json`  
```bash
export CELESTIA RUN_DIR
"$CELESTIA" open --json > "$RUN_DIR/evidence/tc-9801-s4-open.json" 2>&1
echo "$?" > "$RUN_DIR/evidence/tc-9801-s4-open.exit"
```  
**Then** the answer carries `CF613` and one sentence naming the manual command  
(verify: `jq -r '.code' tc-9801-s4-open.json` prints `CF613`, the message is one sentence that starts
`Open the Factory view with: tmux -L celestia -CC attach -d -t factory (` and ends `.`, and
`cat tc-9801-s4-open.exit` prints `1`)  

**And** no raw AppleScript error or script text reaches the answer  
(verify: `grep -c 'tell application\|syntax error\|-2740' tc-9801-s4-open.json` prints `0`)  

> Without a refused prompt this scenario is BLOCKED; restore the grant before Cleanup.

---

## Cleanup

- [ ] Restore the automation grant: System Settings → Privacy & Security → Automation → `osascript` →
      iTerm2 on  
- [ ] Leave the Factory stopped: `"$CELESTIA" stop` exits 0, or the launchd job is booted out  
- [ ] Keep the run's evidence folder.  
- [ ] Stop the VM with `tart-box stop`, then write the result after `tart-box status` says it is off.  
