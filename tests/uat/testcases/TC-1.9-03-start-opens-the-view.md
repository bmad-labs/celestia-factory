# TC-1.9-03: `celestia start` opens the view by itself after an ok start

Proves Story 1.9 acceptance criterion 1: after `control.start` answers `ok` and the `factory` session
exists, the CLI — not the runner — runs `osascript` to open the iTerm2 window that attaches the view,
and the start summary gains one sentence saying so. The switch is `open_iterm_on_start` in the runtime
`factory.toml`.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). With the
switch on, `start` exited `0`, its summary ended with the view sentence and one control-mode client was
attached.

Read the switch from the tree the CLI runs. The installer's `bin/celestia` reads its own installed
`runtime/<sha>/config/factory.toml`, so a switch changed in the product config reaches `start` only when
the CLI runs from the deployed tree.

**Host / environment**: a product repo with a valid `factory.toml` and the switch on, iTerm2 installed;
the Factory's private tmux server `-L celestia`.

## Preconditions

- [ ] The switch is on in the runtime config (verify: `grep -c '^open_iterm_on_start = true' "$PROJECT_ROOT/runtime/config/factory.toml"` prints `1`)
- [ ] The blueprint path is exported and holds the required parts (verify: `ls "$BLUEPRINT_PATH"` shows the intent, PRD, architecture and technical design files the start checks read)
- [ ] The start checks pass on this Mac (verify: `uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" install-check` exits 0)
- [ ] The pinned `claude` answers (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version` prints `2.1.308 (Claude Code)`)
- [ ] No control-mode client is attached yet (verify: `tmux -L celestia list-clients -F '#{client_control_mode}' | wc -l` prints `0`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.9-03: The start summary names the opened view

**Priority**: Critical
**Design Ref**: `04-egress-api/macos-host.md` "iTerm2 view" (Caller, Switch); `shared/transports/cli/iterm_view.py` `open_iterm_on_start`, `open_view`; `apps/cli_app.py` `main` (the view step after an ok `control.start`); `ARCHITECTURE-SPINE.md` AD-1 (D26)

**Given** the switch `open_iterm_on_start` is true — verify: `grep -c '^open_iterm_on_start = true' "$PROJECT_ROOT/runtime/config/factory.toml"` prints `1`  
**And** no view is attached, so the tabs the case counts belong to this run — verify: `tmux -L celestia list-clients -F '#{client_control_mode}' | wc -l` prints `0`  

**When** the User runs `celestia start` on the blueprint  
```bash
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" start "$BLUEPRINT_PATH" \
  > "$RUN_DIR/evidence/tc-0903.out" 2> "$RUN_DIR/evidence/tc-0903.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-0903.exit"
tmux -L celestia list-clients -F '#{client_control_mode}' > "$RUN_DIR/evidence/tc-0903-clients.txt"
```

**Then** the CLI exits 0 — verify: `cat "$RUN_DIR/evidence/tc-0903.exit"` prints `exit=0`  
**And** the summary ends with the view sentence — verify: `tail -1 "$RUN_DIR/evidence/tc-0903.out" | grep -c 'Opened the Factory view in iTerm2 (one tab per Agent)\.$'` prints `1`  
**And** the CLI opened the view, so one control-mode client is attached — verify: `cat "$RUN_DIR/evidence/tc-0903-clients.txt"` prints `1`, and `wc -l < "$RUN_DIR/evidence/tc-0903-clients.txt"` prints `1`  
**And** the Agents were already running when the view opened, so the summary also names them — verify: `head -1 "$RUN_DIR/evidence/tc-0903.out" | grep -c 'Agents running: Nahida'` prints `1`  
**And** the runner itself opened no window, so its log holds no `osascript` call — verify: `grep -c 'osascript' "$HOME/.celestia/<repo>/logs/runner.out.log" "$HOME/.celestia/<repo>/logs/runner.err.log"` prints `0` for both files  

**Cleanup**:
```bash
osascript -e 'tell application "iTerm2" to close window 1' 2>/dev/null || true
rm -f "$RUN_DIR/evidence/tc-0903.out" "$RUN_DIR/evidence/tc-0903.err" \
      "$RUN_DIR/evidence/tc-0903.exit" "$RUN_DIR/evidence/tc-0903-clients.txt"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

PASS. The deployed `factory.toml` carried `open_iterm_on_start = true` (count `1`). The one-line summary
read `Started on … Agents running: Nahida, Zhongli, Domain Keeper, Neuvillette, Asmoday. Warning: … No
health problem. Opened the Factory view in iTerm2 (one tab per Agent).` The exit code was `0`, `tmux
list-clients` printed `1`, window 1 held `6` tabs, and both runner logs held `0` `osascript` lines.
