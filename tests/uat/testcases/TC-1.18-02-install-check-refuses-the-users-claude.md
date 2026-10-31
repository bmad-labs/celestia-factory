# TC-1.18-02: `install-check` refuses the User's `claude` at the Factory path

Proves Story 1.18 acceptance criterion 1 on the CLI: a symlink to the User's install never satisfies the
check, and the Factory's own real file does.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-07`).

**Host / environment**: a scratch `HOME` at `/tmp/cfuat-18/home`, so the check reads a scratch
`~/.celestia/tools/claude/` and never this Mac's real one. The real `celestia` CLI runs each step.

## Preconditions

- [ ] `$PROJECT_ROOT` holds the runtime tree (verify: `test -d "$PROJECT_ROOT/runtime/celestia"`)
- [ ] A scratch home exists (verify: `test -d /tmp/cfuat-18/home`)

---

### TC-1.18-02: A symlink fails, a real file passes

**Priority**: Critical
**Design Ref**: `01-project-structure/configuration.md` `claude_code_version`;
`03-ingress-api/user-control.md` `celestia install-check` (`CF607`)

**Given** `~/.celestia/tools/claude/2.1.308/claude` is a symlink to `/opt/homebrew/bin/claude`  
**When** the User runs `celestia install-check`  
```bash
HOME=/tmp/cfuat-18/home uv run --no-project runtime/celestia/apps/cli_app.py install-check
```  
**Then** the check fails with `CF607` and names the Factory path as missing  
  — verify: exit code 3, and the line reads
  `claude (/tmp/cfuat-18/home/.celestia/tools/claude/2.1.308/claude): missing, minimum any`  
**When** the same path holds the Factory's own real file  
**Then** the check passes that line and exits 0  
  — verify: `All 5 tools pass.`  
  — evidence: `evidence/tc-1.18-02-install-check.txt`

**Cleanup**:
```bash
rm -rf /tmp/cfuat-18
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-07/summary.md`.
