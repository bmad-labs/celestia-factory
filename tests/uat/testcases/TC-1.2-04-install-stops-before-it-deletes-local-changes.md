# TC-1.2-04: The install stops before it deletes a local Factory change

A User who fixed an installed Factory file must not lose the fix at the next install. The installer lists the
file and copies nothing; `--force` installs anyway.

**Host / environment**: a scratch product repo at `$RUN_DIR/product-changed`; the package at `$PROJECT_ROOT`; the
five Stack tools on `PATH`.

## Preconditions

- [ ] The tool check passes (verify: `cd "$PROJECT_ROOT" && uv run --no-project runtime/celestia/apps/cli_app.py install-check --tools-only | tail -1` prints `All 5 tools pass.`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.2-04: A changed Factory file stops the install

**Priority**: High
**Design Ref**: code `localChanges` in `installer/install.mjs`; `docs/setup-guide.md` "Upgrade the Factory"

**Given** an installed product repo where the User added a line to one Factory file  
```bash
mkdir -p "$RUN_DIR/product-changed"
cd "$RUN_DIR/product-changed"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack node > /dev/null 2>&1
echo "# my fix" >> .factory-runtime/celestia/apps/cli_app.py
```

**When** the User installs again, first plain and then with `--force`  
```bash
cd "$RUN_DIR/product-changed"
node "$PROJECT_ROOT/installer/cli.mjs" install > "$RUN_DIR/evidence/tc-1-2-04-plain.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-2-04-plain.out"
tail -1 .factory-runtime/celestia/apps/cli_app.py > "$RUN_DIR/evidence/tc-1-2-04-kept.out"
node "$PROJECT_ROOT/installer/cli.mjs" install --force > "$RUN_DIR/evidence/tc-1-2-04-force.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-2-04-force.out"
```

**Then** the plain install exits 3 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-2-04-plain.out"` prints `exit=3`  
**And** it names the changed file under `CF615` — verify: `grep -A1 '^CF615' "$RUN_DIR/evidence/tc-1-2-04-plain.out" | tail -1` prints `  .factory-runtime/celestia/apps/cli_app.py`  
**And** the fix is still there after it — verify: `cat "$RUN_DIR/evidence/tc-1-2-04-kept.out"` prints `# my fix`  
**And** the forced install exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-2-04-force.out"` prints `exit=0`  
**And** the file is the shipped one — verify: `cmp "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" "$RUN_DIR/product-changed/.factory-runtime/celestia/apps/cli_app.py" && echo same` prints `same`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product-changed"
```
