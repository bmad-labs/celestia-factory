# TC-1.18-01: The Factory runs its own Claude Code, a real file at the pinned path

Proves Story 1.18 acceptance criterion 1: the Factory uses `~/.celestia/tools/claude/<version>/claude`
only, never the User's install, and a new version installs beside the old one.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-07`).

**Host / environment**: this Mac, npm 11.13.0, the User's `claude` at `/opt/homebrew/bin/claude`
(2.1.308). The npm download is the one outside call the case stands in for when it installs a second
pin, so no 273 MB download is repeated; the real install of 2.1.308 happened in the Story's build.

## Preconditions

- [ ] `$PROJECT_ROOT` holds the runtime tree (verify: `test -d "$PROJECT_ROOT/runtime/celestia"`)

---

### TC-1.18-01: A real file at the Factory path, and a new pin beside the old

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-22 "The Factory owns its own install per version";
`04-egress-api/claude-cli.md` "Version check"

**Given** the pinned version is `2.1.308`  
**When** the Factory install for it is inspected  
```bash
ls -l ~/.celestia/tools/claude/2.1.308/claude
~/.celestia/tools/claude/2.1.308/claude --version
```  
**Then** the path is a regular file, not a symlink, and it answers the pin  
  — verify: `test ! -L ~/.celestia/tools/claude/2.1.308/claude && echo real` prints `real`, and
  `--version` prints `2.1.308 (Claude Code)`  
**And** it is not the User's install  
  — verify: `readlink ~/.celestia/tools/claude/2.1.308/claude` prints nothing, while `which claude`
  prints `/opt/homebrew/bin/claude`  
**When** a second pin installs into the same tools folder  
**Then** the new version is a real file in its own folder and the old folder still holds its binary  
  — evidence: `evidence/tc-1.18-01-pin.txt`

**Cleanup**:
```bash
rm -rf /tmp/cfuat-18 /var/folders/*/*/T/cfuat-18-tools-*
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-07/summary.md`.
