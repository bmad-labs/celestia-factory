# TC-8.6-04: An iTerm2 without the tab rows

Proves Story 8.6 acceptance criterion 4 (`epics.md:2168-2169`, FR-45): with an iTerm2 version that has no
tmux tab rows, the command still opens the view, names the manual step, and never fails.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`; a guest Terminal runs the
commands. A real iTerm2 below 3.6 is not installed and not installable on the guest, so the case writes
the installed bundle's own `CFBundleShortVersionString` to `3.5.10`, runs the command, and restores
`3.7.3`. The guest owns `/Applications/iTerm.app`, so `plutil -replace` edits the plist; iTerm2 stays
running across the edit, so Gatekeeper never re-checks the bundle. No runner is started, so the run spends
no Claude tokens.

**Harness gate**: Control YES — the real CLI runs against the real bundle. Observation YES — the version
is read with `plutil` before and after, the sentence and the exit code come from the CLI, and the open
window from iTerm2's own AppleScript. The version string is the only thing edited on the live bundle.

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
- [ ] The bundle version reads `3.7.3` before the case (verify: `plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist` prints `3.7.3`)  
- [ ] The guest owns the bundle plist (verify: `test -w /Applications/iTerm.app/Contents/Info.plist; echo $?` prints `0`)  

---

### TC-8.6-04: The version has no tab rows, so the CLI names the manual step

**Priority**: Critical
**Design Ref**: `epics.md:2168-2169` (Story 8.6, FR-45); `designs/README.md:237` (D26); `shared/domain/rules/tmux_tabs.py` `TMUX_TABS_SINCE`; `shared/transports/cli/iterm_view.py` `TABS_UNSUPPORTED`

**Given** the version is below 3.6 and the pair is off, with iTerm2 quit when the prefs are written  
```bash
export RUN_DIR PROJECT_ROOT
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1
defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool false
open -a iTerm
plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist \
  > "$RUN_DIR/evidence/tc-8604-version-before.txt"
plutil -replace CFBundleShortVersionString -string 3.5.10 \
  /Applications/iTerm.app/Contents/Info.plist
plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist \
  > "$RUN_DIR/evidence/tc-8604-version-edited.txt"
cat "$RUN_DIR/evidence/tc-8604-version-before.txt" "$RUN_DIR/evidence/tc-8604-version-edited.txt"
```  
**Then** the bundle reads `3.7.3` before the edit and `3.5.10` after it  
(verify: `cat "$RUN_DIR/evidence/tc-8604-version-before.txt"` prints `3.7.3`, and
`cat "$RUN_DIR/evidence/tc-8604-version-edited.txt"` prints `3.5.10`)  

**And** the session holds its two windows and no view is attached  
```bash
export RUN_DIR PROJECT_ROOT
tmux -L celestia kill-session -t factory 2>/dev/null || true
tmux -L celestia new-session -d -s factory -n Factory
tmux -L celestia new-window -t factory -n Labs
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8604-clients-before.txt"
wc -l < "$RUN_DIR/evidence/tc-8604-clients-before.txt"
```  
**Then** no client is attached  
(verify: `wc -l < "$RUN_DIR/evidence/tc-8604-clients-before.txt"` prints `0`)  

**When** the User runs `open` from the checkout  
```bash
export RUN_DIR PROJECT_ROOT
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-8604.out" 2> "$RUN_DIR/evidence/tc-8604.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-8604.exit"
osascript -e 'tell application "iTerm2" to count windows' > "$RUN_DIR/evidence/tc-8604-windows.txt"
cat "$RUN_DIR/evidence/tc-8604.out" "$RUN_DIR/evidence/tc-8604.exit" \
  "$RUN_DIR/evidence/tc-8604-windows.txt"
```  
**Then** it exits 0  
(verify: `cat "$RUN_DIR/evidence/tc-8604.exit"` prints `exit=0`)  
**And** the sentence names the version it read and the manual step  
(verify: `grep -c 'This iTerm2 is 3.5.10, older than 3.6' "$RUN_DIR/evidence/tc-8604.out"` prints `1`, and `grep -c 'Update iTerm2 to 3.6 or later' "$RUN_DIR/evidence/tc-8604.out"` prints `1`, and `grep -c 'move the Factory and Labs windows into one window by hand' "$RUN_DIR/evidence/tc-8604.out"` prints `1`)  
**And** it says the view opened, and ends with the step that applies the update  
(verify: `head -c 39 "$RUN_DIR/evidence/tc-8604.out"` prints `Opened the Factory view in iTerm2. This`, and `tail -c 80 "$RUN_DIR/evidence/tc-8604.out"` holds `Quit iTerm2 and open it again, then run: celestia open.`)  
**And** it does not print the `-d` attach command, which would detach the view just opened  
(verify: `grep -c 'tmux -L celestia -CC attach -d -t factory' "$RUN_DIR/evidence/tc-8604.out"` prints `0` and `grep` exits 1)  
**And** the view did open anyway  
(verify: `cat "$RUN_DIR/evidence/tc-8604-windows.txt"` prints at least `1`)  

**Cleanup**:
```bash
export RUN_DIR PROJECT_ROOT
plutil -replace CFBundleShortVersionString -string 3.7.3 \
  /Applications/iTerm.app/Contents/Info.plist
plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist \
  > "$RUN_DIR/evidence/tc-8604-version-after.txt"
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1
defaults delete com.googlecode.iterm2 AutoHideTmuxClientSession 2>/dev/null || true
```
The run summary says that the bundle version is back to `3.7.3` (`tc-8604-version-after.txt`) and that
the pair went back to the guest's measured state (`1`, auto-hide unset).

## Observed

Not run yet.
