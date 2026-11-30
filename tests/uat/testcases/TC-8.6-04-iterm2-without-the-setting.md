# TC-8.6-04: An iTerm2 without the tab rows

Proves Story 8.6 acceptance criterion 4 (`epics.md:2168-2169`, FR-45): with an iTerm2 version that has no
tmux tab rows, the command still opens the view, names the manual step, and never fails.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`; a guest Terminal runs the
commands. A real iTerm2 below 3.6 is not installed and not installable on the guest, and a rewrite of the
installed bundle's version is refused: run `2026-11-30-04` showed `plutil -replace` succeed, then macOS
answer `invalid Info.plist (plist or signature have been modified)` and every Apple event
`-1743 Not authorized to send Apple events to iTerm`. So the case puts a `plutil` shim first on `PATH` for
the CLI run: it answers `3.5.10` for `-extract CFBundleShortVersionString raw` and delegates every other
call to `/usr/bin/plutil`. The CLI's own read is the real code path, and the signed bundle is never
touched. No runner is started, so the run spends no Claude tokens.

**Harness gate**: Control YES — the real CLI runs, and its real `plutil` call resolves to the shim on
`PATH`. Observation YES — the shim logs each hit, the bundle's own version is read with the absolute
`/usr/bin/plutil` before and after, and the sentence, the exit code and the live control client come from
outside the CLI's report.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export SHIM_DIR="$RUN_DIR/shim"
export SHIM_LOG="$RUN_DIR/evidence/tc-8604-shim-hits.txt"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the guest Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py"; echo $?` prints `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The VM runs with its window up (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The store `plutil` is the system one before the shim exists (verify: `command -v plutil` prints `/usr/bin/plutil`)  
- [ ] The bundle reads `3.7.3` before the case (verify: `/usr/bin/plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist` prints `3.7.3`)  
- [ ] iTerm2 answers AppleScript (verify: `osascript -e 'tell application "iTerm2" to count windows'` prints a number, not an Apple events error)  

---

### TC-8.6-04: The version has no tab rows, so the CLI names the manual step

**Priority**: Critical
**Design Ref**: `epics.md:2168-2169` (Story 8.6, FR-45); `designs/README.md:237` (D26); `shared/domain/rules/tmux_tabs.py` `TMUX_TABS_SINCE`; `shared/transports/cli/iterm_view.py` `TABS_UNSUPPORTED`; `shared/api/impl/macos_iterm_api.py` `_version`

**Given** the CLI's own version read answers `3.5.10` while the bundle stays `3.7.3`  
```bash
export RUN_DIR PROJECT_ROOT SHIM_DIR SHIM_LOG
mkdir -p "$SHIM_DIR"
: > "$SHIM_LOG"
cat > "$SHIM_DIR/plutil" <<'SHIM'
#!/bin/sh
# Story 8.6 TC-8.6-04: answer an old iTerm2 version for the one key the CLI reads, then delegate.
if [ "$1" = "-extract" ] && [ "$2" = "CFBundleShortVersionString" ] && [ "$3" = "raw" ]; then
  printf '%s\n' 3.5.10
  printf '%s\n' 3.5.10 >> "$SHIM_LOG"
  exit 0
fi
exec /usr/bin/plutil "$@"
SHIM
chmod 755 "$SHIM_DIR/plutil"
PATH="$SHIM_DIR:$PATH" plutil -extract CFBundleShortVersionString raw -o - \
  /Applications/iTerm.app/Contents/Info.plist > "$RUN_DIR/evidence/tc-8604-shim-version.txt"
# The probe above is the case's own call; clear the log so the count measures the CLI alone.
: > "$SHIM_LOG"
wc -l < "$SHIM_LOG" > "$RUN_DIR/evidence/tc-8604-shim-log-reset.txt"
/usr/bin/plutil -extract CFBundleShortVersionString raw -o - \
  /Applications/iTerm.app/Contents/Info.plist > "$RUN_DIR/evidence/tc-8604-version-before.txt"
cat "$RUN_DIR/evidence/tc-8604-shim-version.txt" "$RUN_DIR/evidence/tc-8604-version-before.txt" \
  "$RUN_DIR/evidence/tc-8604-shim-log-reset.txt"
```  
**Then** the shim answers `3.5.10`, the installed bundle still reads `3.7.3`, and the hit log is empty before the CLI runs  
(verify: `cat "$RUN_DIR/evidence/tc-8604-shim-version.txt"` prints `3.5.10`, and
`cat "$RUN_DIR/evidence/tc-8604-version-before.txt"` prints `3.7.3`, and
`cat "$RUN_DIR/evidence/tc-8604-shim-log-reset.txt"` prints `0`)  

**And** iTerm2 carries the pair off, written with iTerm2 quit  
```bash
export RUN_DIR PROJECT_ROOT
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1
defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool false
open -a iTerm
defaults read com.googlecode.iterm2 OpenTmuxWindowsIn \
  > "$RUN_DIR/evidence/tc-8604-pref-open-tmux-windows-in.txt"
cat "$RUN_DIR/evidence/tc-8604-pref-open-tmux-windows-in.txt"
```  
**Then** the domain says `OpenTmuxWindowsIn` is `1`  
(verify: `cat "$RUN_DIR/evidence/tc-8604-pref-open-tmux-windows-in.txt"` prints `1`)  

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

**When** the User runs `open` from the checkout with the shim first on `PATH`  
```bash
export RUN_DIR PROJECT_ROOT SHIM_DIR SHIM_LOG
export PATH="$SHIM_DIR:$PATH"
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-8604.out" 2> "$RUN_DIR/evidence/tc-8604.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-8604.exit"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 60 1 -- sh -c \
  "tmux -L celestia list-clients -t factory -F '#{client_control_mode}' | grep -qx 1"
tmux -L celestia list-clients -t factory -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8604-clients.txt"
osascript -e 'tell application "iTerm2" to count windows' > "$RUN_DIR/evidence/tc-8604-windows.txt"
wc -l < "$SHIM_LOG" > "$RUN_DIR/evidence/tc-8604-shim-count.txt"
cat "$RUN_DIR/evidence/tc-8604.out" "$RUN_DIR/evidence/tc-8604.exit" \
  "$RUN_DIR/evidence/tc-8604-windows.txt" "$RUN_DIR/evidence/tc-8604-clients.txt" \
  "$RUN_DIR/evidence/tc-8604-shim-count.txt"
```  
**Then** it exits 0  
(verify: `cat "$RUN_DIR/evidence/tc-8604.exit"` prints `exit=0`)  
**And** the CLI read the version through the shim  
(verify: `cat "$RUN_DIR/evidence/tc-8604-shim-count.txt"` prints `1`)  
**And** the sentence names the version it read and the manual step  
(verify: `grep -c 'This iTerm2 is 3.5.10, older than 3.6' "$RUN_DIR/evidence/tc-8604.out"` prints `1`, and `grep -c 'Update iTerm2 to 3.6 or later' "$RUN_DIR/evidence/tc-8604.out"` prints `1`, and `grep -c 'move the Factory and Labs windows into one window by hand' "$RUN_DIR/evidence/tc-8604.out"` prints `1`)  
**And** it says the view opened, and ends with the step that applies the update  
(verify: `head -c 39 "$RUN_DIR/evidence/tc-8604.out"` prints `Opened the Factory view in iTerm2. This`, and `tail -c 80 "$RUN_DIR/evidence/tc-8604.out"` holds `Quit iTerm2 and open it again, then run: celestia open.`)  
**And** it does not print the `-d` attach command, which would detach the view just opened  
(verify: `grep -c 'tmux -L celestia -CC attach -d -t factory' "$RUN_DIR/evidence/tc-8604.out"` prints `0` and `grep` exits 1)  
**And** the view did open anyway, as a live control client on the session  
(verify: `cat "$RUN_DIR/evidence/tc-8604-clients.txt"` prints one `1`, and `cat "$RUN_DIR/evidence/tc-8604-windows.txt"` prints at least `1`)  

**Cleanup**:
```bash
export RUN_DIR PROJECT_ROOT SHIM_DIR
rm -rf "$SHIM_DIR"
/usr/bin/plutil -extract CFBundleShortVersionString raw -o - \
  /Applications/iTerm.app/Contents/Info.plist > "$RUN_DIR/evidence/tc-8604-version-after.txt"
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
tmux -L celestia set-option -g set-titles off 2>/dev/null || true
tmux -L celestia set-option -g set-titles-string '#S:#I:#W - "#T" #{session_alerts}' 2>/dev/null || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1
defaults delete com.googlecode.iterm2 AutoHideTmuxClientSession 2>/dev/null || true
```
The run summary says that the shim directory is gone, that the bundle version was never changed
(`tc-8604-version-after.txt` reads `3.7.3`, and `codesign --verify /Applications/iTerm.app` exits 0), and
that the pair and the two server options are back at the guest's measured state.
