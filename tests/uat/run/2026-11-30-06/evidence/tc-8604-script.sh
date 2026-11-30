#!/bin/bash
# TC-8.6-04 orchestration, run 2026-11-30-06. Blocks are extracted verbatim from the committed case file.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/2026-11-30-06"
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export SHIM_DIR="$RUN_DIR/shim"
export SHIM_LOG="$RUN_DIR/evidence/tc-8604-shim-hits.txt"
mkdir -p "$RUN_DIR/evidence"
LOG="$RUN_DIR/evidence/tc-8604-console.txt"
exec > >(tee -a "$LOG") 2>&1
echo "=== case start $(date) ==="
echo "--- preconditions ---"
echo "project root file: $(test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" && echo yes || echo no)"
echo "plutil now: $(command -v plutil)"
echo "bundle now: $(/usr/bin/plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist)"
echo "iterm windows now: $(osascript -e 'tell application "iTerm2" to count windows' 2>&1)"
echo "tmux: $(command -v tmux)"
echo "uv: $(command -v uv)"
# --- block ---
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export SHIM_DIR="$RUN_DIR/shim"
export SHIM_LOG="$RUN_DIR/evidence/tc-8604-shim-hits.txt"
mkdir -p "$RUN_DIR/evidence"
# --- block ---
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
# --- block ---
export RUN_DIR PROJECT_ROOT
osascript -e 'tell application "iTerm2" to quit' 2>/dev/null || true
defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1
defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool false
open -a iTerm
defaults read com.googlecode.iterm2 OpenTmuxWindowsIn \
  > "$RUN_DIR/evidence/tc-8604-pref-open-tmux-windows-in.txt"
cat "$RUN_DIR/evidence/tc-8604-pref-open-tmux-windows-in.txt"
# --- block ---
export RUN_DIR PROJECT_ROOT
tmux -L celestia kill-session -t factory 2>/dev/null || true
tmux -L celestia new-session -d -s factory -n Factory
tmux -L celestia new-window -t factory -n Labs
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-8604-clients-before.txt"
wc -l < "$RUN_DIR/evidence/tc-8604-clients-before.txt"
# --- block ---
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
# --- block ---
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
echo "=== blocks done $(date) ==="
/usr/bin/plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist \
  > "$RUN_DIR/evidence/tc-8604-version-after.txt"
codesign --verify /Applications/iTerm.app
echo "codesign exit=$?" > "$RUN_DIR/evidence/tc-8604-codesign.txt"
cat "$RUN_DIR/evidence/tc-8604-codesign.txt"
if [ -d "$SHIM_DIR" ]; then echo "shim dir present" > "$RUN_DIR/evidence/tc-8604-shim-after.txt"; else echo "shim dir gone" > "$RUN_DIR/evidence/tc-8604-shim-after.txt"; fi
cat "$RUN_DIR/evidence/tc-8604-shim-after.txt"
defaults read com.googlecode.iterm2 OpenTmuxWindowsIn > "$RUN_DIR/evidence/tc-8604-pref-after-open-tmux.txt" 2>&1
defaults read com.googlecode.iterm2 AutoHideTmuxClientSession > "$RUN_DIR/evidence/tc-8604-pref-after-autohide.txt" 2>&1
echo "plutil after: $(command -v plutil)" > "$RUN_DIR/evidence/tc-8604-plutil-after.txt"
cat "$RUN_DIR/evidence/tc-8604-pref-after-open-tmux.txt" "$RUN_DIR/evidence/tc-8604-pref-after-autohide.txt" "$RUN_DIR/evidence/tc-8604-plutil-after.txt"
echo "=== case end $(date) ==="
echo "done $(date)" > "$RUN_DIR/evidence/DONE"
