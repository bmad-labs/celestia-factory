# TC-1.19-02: A pasted code verifies the login and clears the pending state

Proves Story 1.19 acceptance criterion 2 on a real runner: `celestia login` prints the URL,
`celestia login --code <code>` feeds it to the waiting child, `claude auth status` answers logged in, and
`registry/login.json` is gone.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab`. The real `build_runner`, the real `celestia` CLI and a
stand-in `claude`: `auth status --json` answers `loggedIn: false` until a marker file exists, `auth login`
prints one authorize URL and waits on stdin, and writing the code creates the marker. Nothing leaves the
VM and no Claude Code turn starts.

## Preconditions

- [ ] The runner answers (verify: `"$RUN_DIR/bin/celestia" status` exits 0)
- [ ] No login waits (verify: `test ! -e "$RUN_DIR/home/.celestia/acme-shop/registry/login.json"`)

---

### TC-1.19-02: The code clears the pending login

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "The User's shell calls"; `modules.md` `LoginCoordinator`; `FR-39`

**Given** Claude Code is not logged in and no login waits  
**When** the User runs `celestia login`  
```bash
"$RUN_DIR/bin/celestia" login --json
```  
**Then** the answer holds `state: pending` and the authorize URL  
  — verify: `"state": "pending"` and `https://claude.com/cai/oauth/authorize` in `data.url`  
**When** the User runs `celestia login --code <code>`  
```bash
"$RUN_DIR/bin/celestia" login --code example-code --json
```  
**Then** the answer is `ok` with `state: verified`  
**And** `claude auth status --json` was read again after the code, and answered `loggedIn: true`  
  — verify: the stand-in's call log holds a second `auth status` after the code  
**And** `registry/login.json` is gone, and the login child ended  
  — verify: `test ! -e .../registry/login.json`; `pgrep -f "claude auth login"` finds nothing  
**When** the User runs `celestia start <blueprint>`  
**Then** the start goes past the login gate and launches the shared Agents  
  — evidence: `evidence/tc-1.19-02-login-ok.txt`

**Cleanup**:
```bash
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$RUN_DIR"
```

## Observed

Not run yet.
