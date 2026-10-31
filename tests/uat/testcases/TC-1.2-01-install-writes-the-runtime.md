# TC-1.2-01: The first install copies the Factory and writes default settings

Proves Story 1.2 acceptance criterion 1. In an empty product repo the User runs `npx celestia-factory install`,
picks the `python` stack, and gets the four Factory trees, default config with `app_start_command` from the preset,
and the iTerm2 advice once.

**Host / environment**: a scratch product repo at `$RUN_DIR/product` with no Factory files; the package at
`$PROJECT_ROOT`; the five Stack tools on `PATH`.

## Preconditions

- [ ] The package holds the installer and the trees it ships (verify: `test -f "$PROJECT_ROOT/installer/cli.mjs" && test -d "$PROJECT_ROOT/runtime" && test -d "$PROJECT_ROOT/skills" && echo package` prints `package`)
- [ ] The tool check passes on this Mac (verify: `cd "$PROJECT_ROOT" && uv run --no-project runtime/celestia/apps/cli_app.py install-check | tail -1` prints `All 5 tools pass.`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.2-01: An empty repo becomes a Factory repo in one step

**Priority**: Critical
**Design Ref**: `README.md` D28 (stack presets); `01-project-structure/configuration.md` "Stack presets (D28)"; `04-egress-api/macos-host.md` "iTerm2 view (D26)" iTerm2 setting row; code `install` (`installer/install.mjs:41`)

**Given** an empty product repo — verify: the block prints `empty`  
```bash
mkdir -p "$RUN_DIR/product"
[ -z "$(ls -A "$RUN_DIR/product")" ] && echo "empty"
```
**And** the `python` preset sets `app_start_command = "uv run main.py"` — verify: `grep -cF '"python": { "app_start_command": "uv run main.py" }' "$PROJECT_ROOT/installer/presets/stacks.json"` prints `1`  

**When** the User runs the installer with the python preset  
```bash
cd "$RUN_DIR/product"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack python \
  > "$RUN_DIR/evidence/tc-1-2-01.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-2-01.out"
```

**Then** the install exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-2-01.out"` prints `exit=0`  
**And** it names the version it installed — verify: `grep -cF 'Installed Celestia Factory 0.1.0 into ' "$RUN_DIR/evidence/tc-1-2-01.out"` prints `1`  
**And** it names the preset it used — verify: `grep -Fx 'Stack preset python: wrote quality.toml and factory.toml.' "$RUN_DIR/evidence/tc-1-2-01.out"` prints that line  
**And** `runtime/` landed as `.factory-runtime/` with `VERSION` — verify: `cat "$RUN_DIR/product/.factory-runtime/VERSION"` prints `0.1.0`  
**And** the seven shipped skills landed under `.claude/skills/` — verify: `ls -d "$RUN_DIR/product"/.claude/skills/factory-* | wc -l` prints `7`  
**And** `_bmad/custom/` and `.github/workflows/` exist — verify: `test -d "$RUN_DIR/product/_bmad/custom" && test -d "$RUN_DIR/product/.github/workflows" && echo trees` prints `trees`  
**And** the default config is complete: `factory.toml`, seven profiles, two Term Sets and `quality.toml` — verify: `find "$RUN_DIR/product/.factory-runtime/config" -type f -name '*.toml' | wc -l` prints `11`  
**And** the preset set `app_start_command` — verify: `grep -F 'app_start_command = "uv run main.py"' "$RUN_DIR/product/.factory-runtime/config/factory.toml"` prints that line  
**And** `quality.toml` is the python preset — verify: `grep -cF 'command = "uv run ruff check"' "$RUN_DIR/product/.factory-runtime/config/quality.toml"` prints `1`  
**And** no test file was copied into the product repo — verify: `find "$RUN_DIR/product/.factory-runtime" -name 'test_*.py' -o -name 'conftest.py' | wc -l` prints `0`  
**And** the iTerm2 advice is printed once — verify: `grep -c 'When attaching, restore windows as' "$RUN_DIR/evidence/tc-1-2-01.out"` prints `1`  
**And** the session guard was added to `.claude/settings.json` — verify: `grep -c 'celestia-guard' "$RUN_DIR/product/.claude/settings.json"` prints `1`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product"
rm -f "$RUN_DIR/evidence/tc-1-2-01.out"
```
