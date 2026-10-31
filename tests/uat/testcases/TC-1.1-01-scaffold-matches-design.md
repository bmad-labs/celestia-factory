# TC-1.1-01: The repo tree matches the design

Proves Story 1.1 acceptance criterion 1. The User lists every folder named by the design source tree in the
`celestia-factory` checkout and finds each one, so every later Story has one agreed home.

**Host / environment**: the `celestia-factory` checkout at `$PROJECT_ROOT`; commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] `$PROJECT_ROOT` is the Factory checkout (verify: `test -f "$PROJECT_ROOT/package.json" && echo checkout`)
- [ ] The Python packages carry an `__init__.py` (verify: `test -f "$PROJECT_ROOT/runtime/celestia/utils/__init__.py" && echo package`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.1-01: Every path of the design tree exists

**Priority**: High
**Design Ref**: `01-project-structure/README.md` "Source tree — the `celestia-factory` repo"

**Given** the checkout holds the Factory source — verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" && echo source` prints `source`  
**And** the design tree it must match is readable — verify: `test -f "$PROJECT_ROOT/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/README.md" && echo design` prints `design`  

**When** the User lists each path of the design tree  
```bash
missing=0
for design_path in \
  package.json installer \
  runtime/celestia/modules \
  runtime/celestia/shared/domain runtime/celestia/shared/common \
  runtime/celestia/shared/bus runtime/celestia/shared/config \
  runtime/celestia/shared/files runtime/celestia/shared/api/impl \
  runtime/celestia/shared/transports runtime/celestia/shared/logger \
  runtime/celestia/utils runtime/celestia/apps \
  runtime/settings runtime/sandbox runtime/config \
  skills bmad-custom workflows tests/e2e tests/smoke; do
  [ -e "$PROJECT_ROOT/$design_path" ] || echo "missing: $design_path"
done > "$RUN_DIR/evidence/tc-1-1-01.out"
echo "missing=$(grep -c '^missing: ' "$RUN_DIR/evidence/tc-1-1-01.out")" >> "$RUN_DIR/evidence/tc-1-1-01.out"
```

**Then** no path is reported missing — verify: `grep -Fx 'missing=0' "$RUN_DIR/evidence/tc-1-1-01.out"` prints `missing=0`  
**And** the shipped trees are directories — verify: `ls -d "$PROJECT_ROOT/installer" "$PROJECT_ROOT/runtime" "$PROJECT_ROOT/skills" "$PROJECT_ROOT/bmad-custom" "$PROJECT_ROOT/workflows" | wc -l` prints `5`  
**And** the runtime package holds code, not only folders — verify: `test -f "$PROJECT_ROOT/runtime/celestia/utils/response.py" && test -f "$PROJECT_ROOT/runtime/celestia/utils/error_codes.py" && echo code` prints `code`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1-1-01.out"
```
