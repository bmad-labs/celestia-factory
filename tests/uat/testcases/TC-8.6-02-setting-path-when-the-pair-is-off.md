# TC-8.6-02: The setting path when the pair is off

Proves Story 8.6 acceptance criterion 2 (`epics.md:2162-2163`, FR-45): when iTerm2 cannot be told to show
the two windows as two tabs, the CLI prints the exact setting path, still opens the view, and exits 0.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run. The guest's measured state today
(`OpenTmuxWindowsIn = 1`, `AutoHideTmuxClientSession` unset) is this criterion's failing state.

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`; a guest Terminal runs the
commands. No runner is started, so the run spends no Claude tokens: the case makes the session's two
windows with `tmux -L celestia`, the shape `open` reads. The CLI runs from the guest Factory checkout.

**Harness gate**: Control YES — the real CLI opens the real iTerm2 window. Observation YES — the sentence
is read from the CLI's output, the exit code from the shell, and the open window from iTerm2's own
AppleScript. The rows themselves are not clicked, so the menu wording is proven by the sentence only.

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
- [ ] The checkout carries this Story (verify: `grep -c "TABS_NOT_SET" "$PROJECT_ROOT/runtime/celestia/shared/transports/cli/iterm_view.py"` prints `2`)  

---

### TC-8.6-02: The pair is off, so the CLI names the path and still opens

**Priority**: Critical
**Design Ref**: `epics.md:2162-2163` (Story 8.6, FR-45); `designs/README.md:237` (D26); `04-egress-api/macos-host.md` "iTerm2 setting"; `shared/transports/cli/iterm_view.py` `TABS_NOT_SET`

**Given** the session holds its two windows and no view is attached  
```bash
export RUN_DIR PROJECT_ROOT
tmux -L celestia kill-session -t factory 2>/dev/null || true
tmux -L celestia new-session -d -s factory -n Factory
tmux -L celestia new-window -t factory -n Labs
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8602-clients-before.txt"
```  
**Then** the session holds two windows and no client is attached  
(verify: `tmux -L celestia list-windows -t factory -F '#{window_name}' | wc -l | tr -d ' '` prints `2`, and `wc -l < "$RUN_DIR/evidence/tc-8602-clients-before.txt"` prints `0`)  

**And** iTerm2 carries the pair off, written with iTerm2 quit  
```bash
export RUN_DIR PROJECT_ROOT
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1
defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool false
open -a iTerm
defaults read com.googlecode.iterm2 OpenTmuxWindowsIn \
  > "$RUN_DIR/evidence/tc-8602-pref-open-tmux-windows-in.txt"
defaults read com.googlecode.iterm2 AutoHideTmuxClientSession \
  > "$RUN_DIR/evidence/tc-8602-pref-auto-hide.txt"
cat "$RUN_DIR/evidence/tc-8602-pref-open-tmux-windows-in.txt" \
  "$RUN_DIR/evidence/tc-8602-pref-auto-hide.txt"
```  
**Then** the domain says `OpenTmuxWindowsIn` is `1` and the auto-hide is off  
(verify: `cat "$RUN_DIR/evidence/tc-8602-pref-open-tmux-windows-in.txt"` prints `1`, and
`cat "$RUN_DIR/evidence/tc-8602-pref-auto-hide.txt"` prints `0`)  

**When** the User runs `open` from the checkout  
```bash
export RUN_DIR PROJECT_ROOT
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-8602.out" 2> "$RUN_DIR/evidence/tc-8602.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-8602.exit"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 60 1 -- sh -c \
  "tmux -L celestia list-clients -t factory -F '#{client_control_mode}' | grep -qx 1"
tmux -L celestia list-clients -t factory -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8602-clients.txt"
osascript -e 'tell application "iTerm2" to count windows' > "$RUN_DIR/evidence/tc-8602-windows.txt"
cat "$RUN_DIR/evidence/tc-8602.out" "$RUN_DIR/evidence/tc-8602.exit" \
  "$RUN_DIR/evidence/tc-8602-windows.txt" "$RUN_DIR/evidence/tc-8602-clients.txt"
```  
**Then** it exits 0  
(verify: `cat "$RUN_DIR/evidence/tc-8602.exit"` prints `exit=0`)  
**And** the sentence names the exact setting path  
(verify: `grep -c 'iTerm2 → Settings → General → tmux' "$RUN_DIR/evidence/tc-8602.out"` prints `1`)  
**And** the sentence names both row labels, and the 3.6.10 label  
(verify: `grep -c "Open tmux windows as tabs in the attaching window" "$RUN_DIR/evidence/tc-8602.out"` prints `1`; `grep -c "Automatically bury the tmux client session after connecting" "$RUN_DIR/evidence/tc-8602.out"` prints `1`; `grep -c "When attaching, restore windows as: Tabs in the attaching window" "$RUN_DIR/evidence/tc-8602.out"` prints `1`)  
**And** the sentence ends with the step that makes iTerm2 apply the pair  
(verify: `tail -c 80 "$RUN_DIR/evidence/tc-8602.out"` holds `Quit iTerm2 and open it again, then run: celestia open.`)  
**And** it does not print the `-d` attach command, which would detach the view just opened  
(verify: `grep -c 'tmux -L celestia -CC attach -d -t factory' "$RUN_DIR/evidence/tc-8602.out"` prints `0` and `grep` exits 1)  
**And** the view did open anyway, as a live control client on the session  
(verify: `cat "$RUN_DIR/evidence/tc-8602-clients.txt"` prints one `1`, and `cat "$RUN_DIR/evidence/tc-8602-windows.txt"` prints at least `1`)  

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
