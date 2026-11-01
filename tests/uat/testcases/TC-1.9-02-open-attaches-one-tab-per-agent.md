# TC-1.9-02: `celestia open` attaches one iTerm2 window with one tab per Agent

Proves Story 1.9 acceptance criterion 2: with the `factory` session up, `celestia open` runs
`osascript` to open an iTerm2 window that attaches `tmux -L celestia -CC attach -d -t factory`, every
Agent window shows as a tab, and a second `celestia open` leaves exactly one attached view.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). One
iTerm2 window held six tabs against six tmux windows, and two `open` calls left exactly one control-mode
client. The macOS automation prompt for `sshd-keygen-wrapper` → `iTerm` was answered once; until it is,
every AppleEvent to iTerm2 hangs.

**Host / environment**: a Mac with iTerm2 installed; the Factory's private tmux server `-L celestia`
with session `factory` and its Agent windows. Run it from the console shell, or answer the automation
prompt for the shell that calls `osascript`.

## Preconditions

- [ ] iTerm2 is installed (verify: `test -d /Applications/iTerm.app; echo $?` prints `0`)
- [ ] The tmux session `factory` holds one window per Agent (verify: `tmux -L celestia list-windows -t factory -F '#{window_name}'` lists `runner-log` and the five display names)
- [ ] No control-mode client is attached yet (verify: `tmux -L celestia list-clients -F '#{client_control_mode}' | wc -l` prints `0`)
- [ ] macOS automation for iTerm2 is allowed for the terminal (verify: `osascript -e 'tell application "iTerm2" to version'` prints a version, not an Apple events error)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.9-02: One iTerm2 window, one tab per Agent, never a double attach

**Priority**: Critical
**Design Ref**: `04-egress-api/macos-host.md` "iTerm2 view" (Caller, Command, Result, Close); `shared/transports/cli/iterm_view.py` `open_view`, `ATTACH_COMMAND`, `OPENED`; `ARCHITECTURE-SPINE.md` AD-1 (D26)

**Given** the `factory` session runs with its Agent windows and no view is attached — verify: `tmux -L celestia list-clients | wc -l` prints `0`  
**And** iTerm2 answers AppleScript — verify: `osascript -e 'tell application "iTerm2" to count windows'` prints a number  

**When** the User runs `celestia open`  
```bash
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-0902.out" 2> "$RUN_DIR/evidence/tc-0902.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-0902.exit"
osascript -e 'tell application "iTerm2" to count tabs of window 1' >> "$RUN_DIR/evidence/tc-0902.out" 2>&1
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-0902-clients.txt"
```

**Then** the CLI exits 0 and says the view opened — verify: `cat "$RUN_DIR/evidence/tc-0902.exit"` prints `exit=0`, and `head -1 "$RUN_DIR/evidence/tc-0902.out"` prints `Opened the Factory view in iTerm2 (one tab per Agent).`  
**And** the new iTerm2 window has one tab per tmux window, the Agents included — verify: `[ "$(sed -n 2p "$RUN_DIR/evidence/tc-0902.out")" = "$(tmux -L celestia list-windows -t factory -F '#{window_id}' | wc -l | tr -d ' ')" ] && echo tabs-match` prints `tabs-match`, and `tmux -L celestia list-windows -t factory -F '#{window_id}' | wc -l | tr -d ' '` prints `6`  
**And** exactly one control-mode client is attached, so the view is the `-CC attach` one — verify: `wc -l < "$RUN_DIR/evidence/tc-0902-clients.txt"` prints `1`, and `cat "$RUN_DIR/evidence/tc-0902-clients.txt"` prints `1`  

**When** the User runs `celestia open` a second time  
```bash
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-0902b.out" 2>&1
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-0902b-clients.txt"
```

**Then** the older view is detached, so one attach remains — verify: `wc -l < "$RUN_DIR/evidence/tc-0902b-clients.txt"` prints `1`  
**And** the Agents kept running through the second attach — verify: `tmux -L celestia list-windows -t factory -F '#{window_name}' | wc -l | tr -d ' '` prints `6`  

**Cleanup**:
```bash
# Closing the second iTerm2 window detaches the view; the Agents keep running (macos-host.md "Close").
osascript -e 'tell application "iTerm2" to close window 1' 2>/dev/null || true
rm -f "$RUN_DIR/evidence/tc-0902.out" "$RUN_DIR/evidence/tc-0902.err" "$RUN_DIR/evidence/tc-0902.exit" \
      "$RUN_DIR/evidence/tc-0902-clients.txt" "$RUN_DIR/evidence/tc-0902b.out" \
      "$RUN_DIR/evidence/tc-0902b-clients.txt"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

PASS. `celestia open` exited `0` and printed `Opened the Factory view in iTerm2 (one tab per Agent).`
`count tabs of window 1` printed `6` against `6` tmux windows, and `tmux list-clients` printed `1`
control-mode client. The second `open` left one client, six tabs and the six tmux windows.

Two conditions matter, and both cost time here:

- iTerm2 must run before `celestia open`. With iTerm2 closed, `create window` answers
  `-2740: A class name can't go after this identifier` and the CLI prints the fallback sentence.
- A stale iTerm2 state folder spreads the tabs over several windows (`5` tabs + `1` + `1`). Removing
  `~/Library/Saved Application State/com.googlecode.iterm2.savedState` and restarting iTerm2 gives the
  one-window, six-tab layout.
