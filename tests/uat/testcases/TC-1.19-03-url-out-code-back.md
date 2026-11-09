# TC-1.19-03: The URL crosses the VM boundary and the code comes back with no forwarded port

Proves Story 1.19 acceptance criterion 3: in the guest, `celestia login` prints the URL; the User opens
it on the host; the User pastes the code back through `celestia login --code`; `auth status` turns true,
and no port is forwarded.

**Status**: BLOCKED. It needs the User's own Claude account sign-in in a browser on the host, and a
desktop window on the guest for the browser step. The agent cannot sign in for the User.

**Host / environment**: the VM `factory-lab` (`tart-box gui` for the guest window) and the User's Mac.
The real pinned Claude Code 2.1.308 in the guest, the real runner, the real `celestia` CLI over
`tart-box ssh`, and `open_browser = false` in the guest `factory.toml`.

## Preconditions

- [ ] The VM runs with its window (verify: `tart-box gui`; `cua-vm` lists the guest desktop)
- [ ] The guest has no Claude login (verify: `tart-box ssh claude auth status --json` prints `"loggedIn": false`)
- [ ] `open_browser = false` in the guest product's `.factory-runtime/config/factory.toml`, so nothing tries
  to open a guest browser
  — verify: `tart-box ssh 'grep "^open_browser = false" /Users/admin/uat/celestia-factory-test/.factory-runtime/config/factory.toml'`

---

### TC-1.19-03: URL out, code back

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "The flow crosses a VM or container boundary as text"; `FR-39`

**Given** the guest runs the Factory and Claude Code is not logged in  
**When** the User runs `celestia login` in the guest  
```bash
tart-box ssh 'cd /Users/admin/uat/celestia-factory-test && ~/.celestia/bmad-labs-celestia-factory-test/bin/celestia login --json'
```  
**Then** it prints the authorize URL and does not try to open a browser in the guest  
**When** the User opens that URL on the host and signs in  
**Then** the page shows a code, and the User pastes it back through the guest  
```bash
tart-box ssh 'cd /Users/admin/uat/celestia-factory-test && ~/.celestia/bmad-labs-celestia-factory-test/bin/celestia login --code <code> --json'
```  
**Then** the answer is `state: verified` and `registry/login.json` is gone  
  — verify: `tart-box ssh 'test ! -e ~/.celestia/bmad-labs-celestia-factory-test/registry/login.json'`  
**And** no port is forwarded between host and guest, and no token crosses the boundary  
  — verify: `tart-box ssh 'lsof -nP -iTCP -sTCP:LISTEN'` shows no new forwarded port for the Factory  
  — evidence: `evidence/tc-1.19-03-guest-login.txt`

**Cleanup**:
```bash
tart-box stop
```

## Observed

Blocked; run by the User.
