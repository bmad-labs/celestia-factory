# TC-8.6-03: A second open opens nothing

Proves Story 8.6 acceptance criterion 3 (`epics.md:2165-2166`, FR-45): when a view is already attached,
nothing new opens, and the command says the view is already there.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`; a guest Terminal runs the
commands. The case makes its own view, so it can run alone: it writes the pair D26 needs, opens the view
once, and opens it a second time. Measured on the guest (run `2026-11-30-04`): AppleScript cannot launch a
cold iTerm2 here (`-2740`, then `-1728`), so the case starts iTerm2 with `open -a iTerm` and closes the
plain window it opens before the CLI runs, which still leaves the CLI's window as the only one. No runner
is started, so the run spends no Claude tokens.

**Harness gate**: Control YES — the real CLI runs twice against the real iTerm2. Observation YES — the
window count comes from iTerm2's own AppleScript and the attached-client count from `tmux list-clients`;
the CLI's sentence is read beside them, not as their substitute.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the guest Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py"; echo $?` prints `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The VM runs with its window up (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The checkout carries this Story (verify: `grep -c "ALREADY_ATTACHED" "$PROJECT_ROOT/runtime/celestia/shared/transports/cli/iterm_view.py"` prints `2`)  

---

### TC-8.6-03: A view is attached, so the second open says so and adds nothing

**Priority**: Critical
**Design Ref**: `epics.md:2165-2166` (Story 8.6, FR-45); `designs/README.md:237` (D26); `shared/transports/cli/iterm_view.py` `ALREADY_ATTACHED`; `shared/api/impl/tmux_cli_api.py` `view_attached`

**Given** the session holds its two windows, the pair is on, and one view is attached  
```bash
export RUN_DIR PROJECT_ROOT
tmux -L celestia kill-session -t factory 2>/dev/null || true
tmux -L celestia new-session -d -s factory -n Factory
tmux -L celestia new-window -t factory -n Labs
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 2
defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool true
open -a iTerm
osascript -e 'tell application "iTerm2" to close every window' 2>/dev/null || true
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-8603-first.out" 2>&1
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 60 1 -- sh -c \
  "tmux -L celestia list-clients -F '#{client_control_mode}' | grep -qx 1"
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8603-clients.txt"
osascript -e 'tell application "iTerm2" to count windows' > "$RUN_DIR/evidence/tc-8603-windows-before.txt"
cat "$RUN_DIR/evidence/tc-8603-first.out" "$RUN_DIR/evidence/tc-8603-clients.txt" \
  "$RUN_DIR/evidence/tc-8603-windows-before.txt"
```  
**Then** the first `open` attached the view, so exactly one control-mode client is attached and iTerm2 holds its windows  
(verify: `cat "$RUN_DIR/evidence/tc-8603-clients.txt"` prints one `1`, and
`cat "$RUN_DIR/evidence/tc-8603-windows-before.txt"` prints `1`)  

**When** the User runs `open` again from the checkout  
```bash
export RUN_DIR PROJECT_ROOT
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-8603.out" 2> "$RUN_DIR/evidence/tc-8603.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-8603.exit"
osascript -e 'tell application "iTerm2" to count windows' > "$RUN_DIR/evidence/tc-8603-windows.txt"
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8603-clients.txt"
cat "$RUN_DIR/evidence/tc-8603.out" "$RUN_DIR/evidence/tc-8603.exit" \
  "$RUN_DIR/evidence/tc-8603-windows.txt" "$RUN_DIR/evidence/tc-8603-clients.txt"
```  
**Then** it exits 0 and says the view is already there, and nothing else  
(verify: `cat "$RUN_DIR/evidence/tc-8603.exit"` prints `exit=0`, and `cat "$RUN_DIR/evidence/tc-8603.out"` prints `The Factory view is already open in iTerm2, so nothing new was opened.` exactly once, with no second line, because the pair is on)  
**And** it neither claims a new view nor names an action  
(verify: `grep -c 'Opened the Factory view' "$RUN_DIR/evidence/tc-8603.out"` prints `0` and `grep` exits 1)  
**And** no new window opened  
(verify: `cat "$RUN_DIR/evidence/tc-8603-windows.txt"` prints `1`, equal to `tc-8603-windows-before.txt`)  
**And** the same single client is still attached  
(verify: `cat "$RUN_DIR/evidence/tc-8603-clients.txt"` prints one `1`)  

**Cleanup**:
```bash
export RUN_DIR PROJECT_ROOT
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
tmux -L celestia set-option -g set-titles off 2>/dev/null || true
tmux -L celestia set-option -g set-titles-string '#S:#I:#W - "#T" #{session_alerts}' 2>/dev/null || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1
defaults delete com.googlecode.iterm2 AutoHideTmuxClientSession 2>/dev/null || true
```
The run summary says that the pair went back to the guest's measured state (`1`, auto-hide unset) and
that the two server options are back at their defaults.

## Observed

Not run yet.
