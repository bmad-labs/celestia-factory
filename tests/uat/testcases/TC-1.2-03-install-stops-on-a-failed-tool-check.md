# TC-1.2-03: The install stops when the tool check fails

Proves Story 1.2 acceptance criterion 1, first clause. The Mac reports `tmux 3.6a`, below the `3.6b` minimum. The
installer runs the Story 1.1 check first, prints its lines, copies nothing, and exits 3 with `CF607`.

**Host / environment**: the Agent's own Mac; the package at `$PROJECT_ROOT`; a shim folder `$RUN_DIR/fakebin`
stands in front of `PATH` and holds a fake `tmux`.

## Preconditions

- [ ] The package holds the installer (verify: `test -f "$PROJECT_ROOT/installer/cli.mjs" && echo installer` prints `installer`)
- [ ] `node` is on `PATH` (verify: `command -v node` prints an absolute path)
- [ ] No shim folder was left by an earlier case (verify: `test ! -e "$RUN_DIR/fakebin" && echo clean` prints `clean`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.2-03: A failing tool check copies nothing

**Priority**: High
**Design Ref**: `01-project-structure/error-codes.md` `CF607 TOOL_CHECK_FAILED` row; `01-project-structure/configuration.md` Stack minimums; code `install` (`installer/install.mjs:47`)

**Given** a `tmux` that reports `3.6a` — verify: the block prints `tmux 3.6a`  
```bash
mkdir -p "$RUN_DIR/fakebin"
printf '#!/bin/sh\necho "tmux 3.6a"\n' > "$RUN_DIR/fakebin/tmux"
chmod +x "$RUN_DIR/fakebin/tmux"
PATH="$RUN_DIR/fakebin:$PATH" tmux -V
```
**And** an empty product repo — verify: the block prints `empty`  
```bash
mkdir -p "$RUN_DIR/product-blocked"
[ -z "$(ls -A "$RUN_DIR/product-blocked")" ] && echo "empty"
```

**When** the User runs the installer there  
```bash
cd "$RUN_DIR/product-blocked"
PATH="$RUN_DIR/fakebin:$PATH" node "$PROJECT_ROOT/installer/cli.mjs" install --stack node \
  > "$RUN_DIR/evidence/tc-1-2-03.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-2-03.out"
```

**Then** the install exits 3 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-2-03.out"` prints `exit=3`  
**And** the tool check output is printed and names `tmux` with the brew line — verify: `grep -Fx 'tmux: found 3.6a, minimum 3.6b, too old. Install: brew install tmux' "$RUN_DIR/evidence/tc-1-2-03.out"` prints that line  
**And** the installer says it stopped — verify: `grep -Fx 'CF607: Install stopped: the tool check did not pass. Nothing was copied.' "$RUN_DIR/evidence/tc-1-2-03.out"` prints that line  
**And** the product repo is still empty — verify: `ls -A "$RUN_DIR/product-blocked" | wc -l` prints `0`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/fakebin" "$RUN_DIR/product-blocked"
rm -f "$RUN_DIR/evidence/tc-1-2-03.out"
```
