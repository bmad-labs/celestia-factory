# TC-1.14-04: The `factory` skill maps the User's words to the CLI

Proves Story 1.14 acceptance criterion 5: the User's `factory` skill carries the seven mapping rows of
`03-ingress-api/user-control.md`, tells the User's Claude Code to run the `celestia` command, and to show
the summary as it is.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-02`).

**Host / environment**: the Factory checkout. The skill is a file, so the check reads the real artifact.
No runner, no GitHub, no keychain.

## Preconditions

- [ ] `$PROJECT_ROOT/skills/factory/SKILL.md` exists (verify: `test -f "$PROJECT_ROOT/skills/factory/SKILL.md"` exits 0)

---

### TC-1.14-04: Seven phrases, seven commands, the summary unchanged

**Priority**: High
**Design Ref**: `03-ingress-api/user-control.md` (the "User says / CLI" table and the CLI rules); `designs/README.md` D26 (start and open); the Story 1.14 acceptance criteria

**Given** the User's `factory` skill  
**When** the file is read  
**Then** every phrase of the design's table maps to its CLI command — verify:  
```bash
grep -E '^\| "' "$PROJECT_ROOT/skills/factory/SKILL.md"
```
prints one row for `start the factory on`, `open the factory`, `factory status`, `pause the factory`,
`resume the factory`, `stop the factory`, `hold <agent>` and `release <agent>`  
**And** the skill names the CLI and forbids the socket — verify: `grep -c "celestia" "$PROJECT_ROOT/skills/factory/SKILL.md"` is 8 or more, and `grep "Do not call the runner socket"` prints one line  
**And** the skill tells the reader to show the summary as it is — verify: `grep "Show the summary the command prints"` prints one line  
**And** the skill explains a display name — verify: `grep "fixed id" "$PROJECT_ROOT/skills/factory/SKILL.md"` prints the line that names `review-lead` and `Neuvillette`  

**When** the installer copies the package  
**Then** the skill lands in `.claude/skills/factory/SKILL.md` — verify: `node --test "installer/**/test_*.mjs"` passes its copy test, and `grep "skills" installer/install.mjs` shows `["skills", ".claude/skills"]`  

**Cleanup**: none; the case writes nothing.

## Observed (2026-11-01)

The table prints the eight rows (`start`, `open`, `status`, `pause`, `resume`, `stop`, `hold`,
`release`), the file's frontmatter is `name: factory`, and its rules name the CLI, the socket ban, the
display-name resolution, the `--off` release, and "show the summary … in its own words".
