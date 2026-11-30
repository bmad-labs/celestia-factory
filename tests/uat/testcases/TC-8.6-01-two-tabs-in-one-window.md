# TC-8.6-01: Two tabs in one window

Proves Story 8.6 acceptance criterion 1 (`epics.md:2158-2160`, FR-45): with iTerm2 3.7.x and the tmux
integration on, `celestia open` shows the session's two windows as two tabs of one window, named
`Factory` and `Labs`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`, because a visible screen needs the
GUI. A guest Terminal runs the commands. No runner is started, so the run spends no Claude tokens: the
case makes the session's two windows itself, with `tmux -L celestia`, which is the shape `open` reads.
The CLI runs from the guest Factory checkout, so the branch under test is the one that runs. Measured on
the guest (run `2026-11-30-04`): iTerm2 labels a `-CC` tab from tmux `set-titles-string` when `set-titles`
is on, and from the attaching shell's `user@host:path` when it is off, so this case asserts the tmux
options and iTerm2's tab title, not the shell's title. AppleScript cannot launch a cold iTerm2 on this
guest (`-2740`, then `-1728`), so the case starts iTerm2 with `open -a iTerm` and closes the plain window
it opens before the CLI runs. The iTerm2 domain holds binary keys, so the pair is read with `defaults
read`, not with a JSON conversion.

**Harness gate**: Control YES — the real CLI opens the real iTerm2 window. Observation YES — the two tab
counts come from iTerm2's own AppleScript, the names from `tmux list-windows`, and the screenshot from
`cua-vm` is read against them. The CLI's own sentence is not the pass condition for the screen.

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
- [ ] iTerm2 answers AppleScript (verify: `osascript -e 'tell application "iTerm2" to count windows'` prints a number, not an Apple events error)  

---

### TC-8.6-01: The pair is set, so the two windows land as two tabs

**Priority**: Critical
**Design Ref**: `epics.md:2158-2160` (Story 8.6, FR-45); `designs/README.md:237` (D26); `shared/transports/cli/iterm_view.py` `open_view`, `OPENED`; `shared/domain/rules/tmux_tabs.py` `tmux_tabs_state`

**Given** the session holds its two windows, no view is attached, and no tab title is published yet  
```bash
export RUN_DIR PROJECT_ROOT
tmux -L celestia kill-session -t factory 2>/dev/null || true
tmux -L celestia new-session -d -s factory -n Factory
tmux -L celestia new-window -t factory -n Labs
tmux -L celestia list-windows -t factory -F '#{window_name}' | tee "$RUN_DIR/evidence/tc-8601-names.txt"
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8601-clients-before.txt"
tmux -L celestia show-options -g set-titles > "$RUN_DIR/evidence/tc-8601-set-titles-before.txt"
cat "$RUN_DIR/evidence/tc-8601-set-titles-before.txt"
```  
**Then** the session holds the two windows `Factory` and `Labs`, no client is attached, and the server does not publish a tab title  
(verify: `cat "$RUN_DIR/evidence/tc-8601-names.txt"` prints `Factory` then `Labs`, and `wc -l < "$RUN_DIR/evidence/tc-8601-clients-before.txt"` prints `0`, and `cat "$RUN_DIR/evidence/tc-8601-set-titles-before.txt"` prints `set-titles off`)  

**And** iTerm2 carries the pair D26 needs, with iTerm2 quit when the prefs are written  
```bash
export RUN_DIR PROJECT_ROOT
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 2
defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool true
open -a iTerm
osascript -e 'tell application "iTerm2" to close every window' 2>/dev/null || true
osascript -e 'tell application "iTerm2" to count windows' \
  > "$RUN_DIR/evidence/tc-8601-windows-before-cli.txt"
defaults read com.googlecode.iterm2 OpenTmuxWindowsIn \
  > "$RUN_DIR/evidence/tc-8601-pref-open-tmux-windows-in.txt"
defaults read com.googlecode.iterm2 AutoHideTmuxClientSession \
  > "$RUN_DIR/evidence/tc-8601-pref-auto-hide.txt"
cat "$RUN_DIR/evidence/tc-8601-windows-before-cli.txt" \
  "$RUN_DIR/evidence/tc-8601-pref-open-tmux-windows-in.txt" \
  "$RUN_DIR/evidence/tc-8601-pref-auto-hide.txt"
```  
**Then** iTerm2 holds no window, and the domain says `OpenTmuxWindowsIn` is `2` and the auto-hide is on  
(verify: `cat "$RUN_DIR/evidence/tc-8601-windows-before-cli.txt"` prints `0`, and
`cat "$RUN_DIR/evidence/tc-8601-pref-open-tmux-windows-in.txt"` prints `2`, and
`cat "$RUN_DIR/evidence/tc-8601-pref-auto-hide.txt"` prints `1`)  

**When** the User runs `open` from the checkout  
```bash
export RUN_DIR PROJECT_ROOT
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-8601.out" 2> "$RUN_DIR/evidence/tc-8601.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-8601.exit"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 60 1 -- sh -c \
  "tmux -L celestia list-clients -t factory -F '#{client_control_mode}' | grep -qx 1"
tmux -L celestia list-clients -t factory -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8601-clients.txt"
osascript -e 'tell application "iTerm2" to count windows' > "$RUN_DIR/evidence/tc-8601-windows.txt"
osascript -e 'tell application "iTerm2" to count tabs of window 1' > "$RUN_DIR/evidence/tc-8601-tabs.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-8601-names.txt"
tmux -L celestia show-options -g set-titles > "$RUN_DIR/evidence/tc-8601-set-titles.txt"
tmux -L celestia show-options -g set-titles-string \
  > "$RUN_DIR/evidence/tc-8601-set-titles-string.txt"
cat "$RUN_DIR/evidence/tc-8601.out" "$RUN_DIR/evidence/tc-8601.exit" \
  "$RUN_DIR/evidence/tc-8601-windows.txt" "$RUN_DIR/evidence/tc-8601-tabs.txt" \
  "$RUN_DIR/evidence/tc-8601-names.txt" "$RUN_DIR/evidence/tc-8601-set-titles.txt" \
  "$RUN_DIR/evidence/tc-8601-set-titles-string.txt"
```  
**Then** it exits 0 and prints `OPENED`  
(verify: `cat "$RUN_DIR/evidence/tc-8601.exit"` prints `exit=0`, and `cat "$RUN_DIR/evidence/tc-8601.out"` prints `Opened the Factory view in iTerm2 (Factory and Labs tabs).` exactly once)  
**And** iTerm2 holds one window with two tabs  
(verify: `cat "$RUN_DIR/evidence/tc-8601-windows.txt"` prints `1`, and `cat "$RUN_DIR/evidence/tc-8601-tabs.txt"` prints `2`)  
**And** the two tabs are labelled from the session's two window names  
(verify: `cat "$RUN_DIR/evidence/tc-8601-names.txt"` prints `Factory` then `Labs`, and
`cat "$RUN_DIR/evidence/tc-8601-set-titles.txt"` prints `set-titles on`, and
`cat "$RUN_DIR/evidence/tc-8601-set-titles-string.txt"` prints `set-titles-string "#{window_name}"`)  
**And** the screen shows the one window with the two tabs, labelled `Factory` and `Labs`  
(verify: a `cua-vm` screenshot saved as `$RUN_DIR/evidence/tc-8601-window.png` shows one iTerm2 window
whose tab bar holds `Factory` and `Labs`; one line in the run summary states what the screenshot shows and
matches it to `tc-8601-windows.txt`, `tc-8601-tabs.txt` and `tc-8601-set-titles-string.txt`)  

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
that the two server options are back at their defaults (`set-titles off`, the stock string).

## Observed

Not run yet.
