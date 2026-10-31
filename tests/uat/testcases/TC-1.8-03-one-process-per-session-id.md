# TC-1.8-03: One process per session id, and the pane pid is that process

Proves Story 1.8's one-process-per-session rule on real processes: `factory-exec` replaces itself with
the launched command under the session's lock, so the tmux pane pid is that command's pid, the launch
environment file is gone, and a second process for the same session id is refused with `CF602` and exit
code 3.

**Host / environment**: scratch Factory home under `$RUN_DIR/home`; the Factory's private tmux server
`-L celestia`. A real `sleep` stands in for `claude`, so no Claude Code login is needed.

## Preconditions

- [ ] The private tmux server runs with session `factory` (verify: `tmux -L celestia has-session -t factory; echo $?` prints `0`)
- [ ] `uv` finds Python 3.14 (verify: `uv run --no-project python -c 'import sys; print(sys.version_info[:2])'` prints `(3, 14)`)
- [ ] `$FACTORY_HOME` is set for this run (verify: `test -n "$FACTORY_HOME"; echo $?` prints `0`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.8-03: A second `factory-exec` for the same session id exits 3 with `CF602`

**Priority**: High
**Design Ref**: `04-egress-api/claude-cli.md` "Launch and resume" (`factory_exec.py` lock and `CF602`); `04-egress-api/tmux.md` "New Agent window" (pane pid = the launched process); `apps/factory_exec.py` `main`

**Given** this run uses a fresh session id with no lock — the block below makes one:  
```bash
PYTHON="$(uv run --no-project python -c 'import sys; print(sys.executable)')"
SESSION_ID="$(uuidgen | tr 'A-Z' 'a-z')"
echo "$SESSION_ID" > "$RUN_DIR/evidence/tc-0803-session.txt"
printf '{"FACTORY_HOME": "%s"}' "$FACTORY_HOME" > "$RUN_DIR/evidence/tc-0803-env-a.json"
cp "$RUN_DIR/evidence/tc-0803-env-a.json" "$RUN_DIR/evidence/tc-0803-env-b.json"
test -e "$FACTORY_HOME/registry/locks/$SESSION_ID.lock"; echo $?
```
**And** no process holds that id, so the block above printed `1` — verify: `test -e "$FACTORY_HOME/registry/locks/$(cat "$RUN_DIR/evidence/tc-0803-session.txt").lock"; echo $?` prints `1`  
**And** the two launch environment files hold `FACTORY_HOME`, as `FileSessionEnvRepository` writes them — verify: `cat "$RUN_DIR/evidence/tc-0803-env-a.json"` prints `{"FACTORY_HOME": "$FACTORY_HOME"}`  

**When** tmux opens a window with the launch argv, exactly as `LaunchSessionCommand` builds it, and a second `factory-exec` then asks for the same session id  
```bash
PYTHON="${PYTHON:-$(uv run --no-project python -c 'import sys; print(sys.executable)')}"
SESSION_ID="$(cat "$RUN_DIR/evidence/tc-0803-session.txt")"
tmux -L celestia new-window -d -P -F '#{window_id} #{pane_pid}' -t factory: -n uat-exec -c "$RUN_DIR" \
  "$PYTHON" "$PROJECT_ROOT/runtime/celestia/apps/factory_exec.py" \
  "$SESSION_ID" "$RUN_DIR/evidence/tc-0803-env-a.json" -- /bin/sleep 60 \
  > "$RUN_DIR/evidence/tc-0803-window.txt"
sleep 2
"$PYTHON" "$PROJECT_ROOT/runtime/celestia/apps/factory_exec.py" \
  "$SESSION_ID" "$RUN_DIR/evidence/tc-0803-env-b.json" -- /bin/sleep 60 \
  > "$RUN_DIR/evidence/tc-0803-second.out" 2> "$RUN_DIR/evidence/tc-0803-second.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-0803-second.exit"
```

**Then** the pane pid is the launched `sleep`, not a wrapper — verify: `read WINDOW_ID PANE_PID < "$RUN_DIR/evidence/tc-0803-window.txt"; ps -o command= -p "$PANE_PID" | grep -cE '^(/bin/)?sleep 60$'` prints `1`  
**And** tmux reports that same pid for the window it printed — verify: `read WINDOW_ID PANE_PID < "$RUN_DIR/evidence/tc-0803-window.txt"; [ "$(tmux -L celestia list-panes -t "$WINDOW_ID" -F '#{pane_pid}')" = "$PANE_PID" ] && echo match` prints `match`  
**And** the launch environment file was read and deleted — verify: `test -e "$RUN_DIR/evidence/tc-0803-env-a.json"; echo $?` prints `1`  
**And** the session lock is held — verify: `test -e "$FACTORY_HOME/registry/locks/$(cat "$RUN_DIR/evidence/tc-0803-session.txt").lock"; echo $?` prints `0`  
**And** the second process is refused with `CF602` and exit 3 — verify: `cat "$RUN_DIR/evidence/tc-0803-second.exit"` prints `exit=3`, and `cat "$RUN_DIR/evidence/tc-0803-second.err"` prints `CF602 a live process already holds session $(cat "$RUN_DIR/evidence/tc-0803-session.txt")` (the id filled in), and `test -s "$RUN_DIR/evidence/tc-0803-second.out"; echo $?` prints `1`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-exec 2>/dev/null || true
rm -f "$RUN_DIR/evidence/tc-0803-env-a.json" "$RUN_DIR/evidence/tc-0803-env-b.json" \
      "$RUN_DIR/evidence/tc-0803-window.txt" "$RUN_DIR/evidence/tc-0803-session.txt" \
      "$RUN_DIR/evidence/tc-0803-second.out" "$RUN_DIR/evidence/tc-0803-second.err" \
      "$RUN_DIR/evidence/tc-0803-second.exit"
```

