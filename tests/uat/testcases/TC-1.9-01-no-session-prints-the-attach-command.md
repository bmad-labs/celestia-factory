# TC-1.9-01: No `factory` session prints the attach command and still exits 0

Proves Story 1.9 acceptance criterion 3 with the missing-session reason: `celestia open` waits for the
tmux session `factory`, finds none, calls no `osascript`, prints the attach command with the reason in
plain words, and still exits 0.

**Host / environment**: this Mac, in the User's own shell; the Factory's private tmux server
`-L celestia`. The case needs the session `factory` absent, and restores an empty one at cleanup.

## Preconditions

- [ ] No tmux session `factory` on the private server (verify: `tmux -L celestia has-session -t factory 2>/dev/null; echo $?` prints `1`)
- [ ] `tmux` is on the CLI's `PATH` (verify: `command -v tmux` prints a path)
- [ ] The CLI runs from the checkout (verify: `uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" --help | head -3` prints the usage line)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.9-01: The view cannot open, so the CLI tells the User how

**Priority**: High
**Design Ref**: `04-egress-api/macos-host.md` "iTerm2 view" Failure row; `shared/transports/cli/iterm_view.py` `open_view`, `_session_missing`; `ARCHITECTURE-SPINE.md` AD-1 (D26)

**Given** the tmux session `factory` is not running — verify: `tmux -L celestia kill-session -t factory 2>/dev/null || true; tmux -L celestia has-session -t factory 2>/dev/null; echo $?` prints `1`  

**When** the User runs `celestia open`  
```bash
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open \
  > "$RUN_DIR/evidence/tc-0901.out" 2> "$RUN_DIR/evidence/tc-0901.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-0901.exit"
```

**Then** it exits 0 — verify: `cat "$RUN_DIR/evidence/tc-0901.exit"` prints `exit=0`  
**And** stdout is exactly the attach command with the reason — verify: `cat "$RUN_DIR/evidence/tc-0901.out"` prints `Open the Factory view with: tmux -L celestia -CC attach -d -t factory (the tmux session factory is not running).`  
**And** nothing goes to stderr — verify: `test -s "$RUN_DIR/evidence/tc-0901.err"; echo $?` prints `1`  
**And** the CLI started no tmux session itself, so the command is the User's to run — verify: `tmux -L celestia has-session -t factory 2>/dev/null; echo $?` prints `1`  

**Cleanup**:
```bash
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
rm -f "$RUN_DIR/evidence/tc-0901.out" "$RUN_DIR/evidence/tc-0901.err" "$RUN_DIR/evidence/tc-0901.exit"
```
