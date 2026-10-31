# TC-1.1-02: `install-check` reports every tool and passes

Proves Story 1.1 acceptance criterion 2. On a Mac with the five Stack tools installed, the User runs the tool check
and reads one line per tool with its found version and the Stack minimum, then an exit 0.

**Host / environment**: the Agent's own Mac; `$PROJECT_ROOT` is the Factory checkout; commands run from
`$PROJECT_ROOT`. The `celestia` shim arrives in Story 1.2, so the check runs as the app script.

## Preconditions

- [ ] `uv` is on `PATH` (verify: `command -v uv` prints an absolute path)
- [ ] `tmux`, `git`, `gh` and `claude` are on `PATH` (verify: `for tool in tmux git gh claude; do command -v "$tool" || echo "missing $tool"; done` prints four paths)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.1-02: Five tools are reported with their found version and minimum

**Priority**: Critical
**Design Ref**: `03-ingress-api/user-control.md` "User control" table, `celestia install-check` row; `01-project-structure/error-codes.md` status map; code `run_install_check` (`runtime/celestia/shared/transports/cli/install_check.py:43`)

**Given** the five Stack tools are on `PATH` — verify: `for tool in uv tmux git gh claude; do command -v "$tool" > /dev/null && echo "found $tool"; done` prints five `found <tool>` lines  
**And** the five requirements carry the Stack minimums, with none for `git` and `claude` — verify: `grep -cE 'ToolRequirement\("(uv|tmux|git|gh|claude)", (None|"[0-9.]+[a-z]?"), "brew install' "$PROJECT_ROOT/runtime/celestia/shared/domain/constants/tools.py"` prints `5`  

**When** the User runs the check  
```bash
cd "$PROJECT_ROOT"
uv run --no-project runtime/celestia/apps/cli_app.py install-check \
  > "$RUN_DIR/evidence/tc-1-1-02.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-1-02.out"
```

**Then** the check exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-1-02.out"` prints `exit=0`  
**And** it prints one line per tool with the found version, the minimum and `ok` — verify: `grep -cE '^(uv|tmux|git|gh|claude): found [^,]+, minimum (0\.11|3\.6b|any|2\.103), ok$' "$RUN_DIR/evidence/tc-1-1-02.out"` prints `5`  
**And** the summary says every tool passes — verify: `sed -n '6p' "$RUN_DIR/evidence/tc-1-1-02.out"` prints `All 5 tools pass.`  
**And** `git` and `claude` report the minimum `any`, because the Stack sets none — verify: `grep -cE '^(git|claude): found [^,]+, minimum any, ok$' "$RUN_DIR/evidence/tc-1-1-02.out"` prints `2`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1-1-02.out"
```
