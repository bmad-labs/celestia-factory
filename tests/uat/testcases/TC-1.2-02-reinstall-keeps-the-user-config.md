# TC-1.2-02: A re-install keeps the User's config and replaces Factory files

Proves Story 1.2 acceptance criterion 2. The User edits `factory.toml`, a Factory file is gone from the new
version, and the User keeps a skill folder of their own. A second install updates the Factory code, leaves every
config file alone, and prints the iTerm2 advice no more.

**Host / environment**: a scratch product repo at `$RUN_DIR/product-reinstall`; the package at `$PROJECT_ROOT`; the
five Stack tools on `PATH`.

## Preconditions

- [ ] The package holds the installer (verify: `test -f "$PROJECT_ROOT/installer/cli.mjs" && echo installer` prints `installer`)
- [ ] The tool check passes on this Mac (verify: `cd "$PROJECT_ROOT" && uv run --no-project runtime/celestia/apps/cli_app.py install-check | tail -1` prints `All 5 tools pass.`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.2-02: Factory files change, User files stay

**Priority**: High
**Design Ref**: `README.md` D28 last sentence (re-install replaces Factory-owned folders and never touches `config/`); `01-project-structure/configuration.md` "Stack presets (D28)"; code `removeFactoryOwned` and `copyTree` (`installer/install.mjs:99`, `installer/install.mjs:113`)

**Given** an installed product repo whose `factory.toml` the User changed, with one stale Factory file and one User skill folder — verify: the block prints `user config kept`  
```bash
mkdir -p "$RUN_DIR/product-reinstall"
cd "$RUN_DIR/product-reinstall"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack node > "$RUN_DIR/evidence/tc-1-2-02-first.out" 2>&1
sed -i '' -E 's/^max_labs = 5( +)/max_labs = 2\1/' .factory-runtime/config/factory.toml
touch .factory-runtime/celestia/old_module.py
# The manifest names the file, so it counts as one the installed release shipped.
node -e 'const fs = require("node:fs"); const file = ".factory-runtime/MANIFEST.json"; const manifest = JSON.parse(fs.readFileSync(file)); manifest.files[".factory-runtime/celestia/old_module.py"] = require("node:crypto").createHash("sha256").update("").digest("hex"); fs.writeFileSync(file, JSON.stringify(manifest));'
mkdir -p .claude/skills/my-own-skill
printf 'mine\n' > .claude/skills/my-own-skill/SKILL.md
grep -qE '^max_labs = 2' .factory-runtime/config/factory.toml && echo "user config kept"
```
**And** the stale Factory file names a module the package does not ship — verify: `test ! -e "$PROJECT_ROOT/runtime/celestia/old_module.py" && test -f "$RUN_DIR/product-reinstall/.factory-runtime/celestia/old_module.py" && echo stale` prints `stale`  

**When** the User runs the installer again with another preset  
```bash
cd "$RUN_DIR/product-reinstall"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack python \
  > "$RUN_DIR/evidence/tc-1-2-02.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-2-02.out"
```

**Then** the install exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-2-02.out"` prints `exit=0`  
**And** the User's `max_labs = 2` is still there — verify: `grep -cE '^max_labs = 2 +#' "$RUN_DIR/product-reinstall/.factory-runtime/config/factory.toml"` prints `1`  
**And** `quality.toml` is still the node preset the first install wrote — verify: `grep -cF 'command = "npm run lint"' "$RUN_DIR/product-reinstall/.factory-runtime/config/quality.toml"` prints `1`  
**And** the python preset did not replace it — verify: `grep -cF 'uv run ruff check' "$RUN_DIR/product-reinstall/.factory-runtime/config/quality.toml"` prints `0`  
**And** the file the new version no longer ships is gone — verify: `test ! -e "$RUN_DIR/product-reinstall/.factory-runtime/celestia/old_module.py" && echo "old file gone"` prints `old file gone`  
**And** the User's own skill folder stays — verify: `test -f "$RUN_DIR/product-reinstall/.claude/skills/my-own-skill/SKILL.md" && echo "user skill kept"` prints `user skill kept`  
**And** the shipped skill folders are still complete — verify: `ls -d "$RUN_DIR/product-reinstall"/.claude/skills/factory-* | wc -l` prints `7`  
**And** the iTerm2 advice is not printed a second time — verify: `grep -c 'When attaching, restore windows as' "$RUN_DIR/evidence/tc-1-2-02.out"` prints `0`  
**And** the installer says why the preset was not used — verify: `grep -Fx 'quality.toml and factory.toml exist, so --stack python was not used.' "$RUN_DIR/evidence/tc-1-2-02.out"` prints that line  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product-reinstall"
rm -f "$RUN_DIR/evidence/tc-1-2-02.out" "$RUN_DIR/evidence/tc-1-2-02-first.out"
```
