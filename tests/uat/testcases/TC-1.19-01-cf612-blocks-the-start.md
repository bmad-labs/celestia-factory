# TC-1.19-01: `celestia start` refuses `CF612` and launches no session when Claude Code is not logged in

Proves Story 1.19 acceptance criterion 1 on a real runner: an unauthenticated Factory config refuses the
start, names the authorize URL and `celestia login --code <code>`, and opens no tmux window.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab`. The real `build_runner` from the runtime tree, a real runner
socket, the real `celestia` CLI, real tmux on the private server, and a stand-in `claude` that answers
`auth status --json` with `loggedIn: false` and prints one authorize URL on `auth login`. No session and no
Claude Code turn starts.

## Preconditions

- [ ] `$PROJECT_ROOT` holds the runtime tree (verify: `test -d "$PROJECT_ROOT/runtime/celestia"`)
- [ ] The scratch home is empty (verify: `test ! -d "$RUN_DIR/home"`)
- [ ] The stand-in `claude` is on the Factory tools path (verify: `test -x "$RUN_DIR/tools/2.1.308/claude"`)

---

### TC-1.19-01: `CF612`, the URL, and no window

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "Detection"; `01-project-structure/modules.md` `LoginCoordinator`; `FR-39`

**Given** a Factory config whose `claude auth status --json` answers `loggedIn: false`  
**When** the User runs `celestia start <blueprint>`  
```bash
cd "$RUN_DIR" && "$RUN_DIR/bin/celestia" start "$RUN_DIR/product/blueprint" --json
```  
**Then** the answer is `refused` with `CF612`, and the message holds the authorize URL and
`celestia login --code <code>`  
  — verify: `"code": "CF612"`, and the message holds `https://claude.com/cai/oauth/authorize`  
**And** `registry/login.json` holds `url`, `started_at`, `deadline` and `state: pending`, mode `0600`  
  — verify: `stat -f %Lp "$RUN_DIR/home/.celestia/acme-shop/registry/login.json"` prints `600`  
**And** no tmux window opened on the private server  
  — verify: `tmux -L celestia list-windows -t factory` finds no session  
**And** no `session.started` record exists under `.factory/`  
  — verify: `grep -r "session.started" "$RUN_DIR/home/.celestia/acme-shop/gate/state/.factory"` finds nothing  
  — evidence: `evidence/tc-1.19-01-cf612.txt`

**Cleanup**:
```bash
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$RUN_DIR"
```

## Observed

Not run yet.
