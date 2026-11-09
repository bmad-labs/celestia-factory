# TC-1.19-04: The timeout and `--cancel` stop the child and clear the pending state

Proves Story 1.19 acceptance criterion 4: a login not finished in time, or cancelled, ends its child and
clears `registry/login.json`; `start` still answers `CF612`.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab`. The real `build_runner` and `celestia` CLI from a scratch
`runtime/` copy, and a stand-in `claude` at `$CELESTIA_ROOT/tools/claude/2.1.308/claude` whose `auth login`
prints one URL and then waits forever on stdin. `$CELESTIA_ROOT` is `dirname "$FACTORY_HOME"`
(`/tmp/cfuat-19`), so the stand-in never lands on the guest's real `~/.celestia/tools/claude`.
`login_timeout_min` is lowered to `1` for the timeout case and put back before the run ends. Both the
runner and the CLI read `RUNTIME/config`, so both must run from that copy for the lowered value to apply.
The last `When` (a start) needs the `TC-1.19-01` setup, because the Blueprint check and the smoke test run
before the login gate.

## Preconditions

- [ ] `login_timeout_min = 1` in the scratch copy `$RUNTIME_DIR/config/factory.toml` (verify: `grep "^login_timeout_min = 1$" "$RUNTIME_DIR/config/factory.toml"`)
- [ ] No login waits (verify: `test ! -e "$FACTORY_HOME/registry/login.json"`)

---

### TC-1.19-04: Timeout and cancel leave nothing

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "Timeout `login_timeout_min`"; `FR-39`

**Given** a login that waits for a code  
**When** nobody answers it for more than `login_timeout_min`  
**Then** the next `celestia login --code <code>` answers `CF612`, because the expired login is cleared
before the code is read; its message is `No login waits; run celestia login first`  
  — verify: `"code": "CF612"`, and the message holds `No login waits`  
**And** the child is stopped and `registry/login.json` is gone  
  — verify: `pgrep -f "claude auth login"` finds nothing; `test ! -e "$FACTORY_HOME/registry/login.json"`  
**And** `celestia start <blueprint>` still answers `CF612` and launches no session  
**When** a new login waits and the User runs `celestia login --cancel`  
**Then** the answer is `ok` with `state: none`, the child is stopped and the state is cleared  
  — verify: `"state": "none"`; `pgrep -f "claude auth login"` finds nothing  
  — evidence: `evidence/tc-1.19-04-timeout-cancel.txt`

**Cleanup**:
```bash
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$RUN_DIR"
```

## Observed

Not run yet.
