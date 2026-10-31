# TC-1.7-01: A Blueprint without a PRD or a technical design is refused

Proves Story 1.7 acceptance criterion 1 (FR-1). The User points `celestia start` at a Blueprint that holds
`intent/` and `architecture/` only. The start is refused with `CF604`, and the summary names the missing parts in
plain words. Nothing is cloned, so the refusal costs no GitHub call and no wait.

**Host / environment**: scratch Factory home at `/tmp/cfuat-tc-1-7-01/home`, served by the runner started by hand;
a scratch product repo installed at `$RUN_DIR/product-1-7-01` with the required settings filled; the Blueprint at
`$RUN_DIR/blueprint-1-7-01`. No GitHub, no keychain, no tmux. Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] `uv` and `node` are on `PATH` (verify: `command -v uv && command -v node` prints two paths)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-7-01 && echo clean` prints `clean`)

---

### TC-1.7-01: The refusal names PRD and technical design and clones nothing

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/control.start.md` Errors (`CF604`); `01-project-structure/error-codes.md` `CF604 CONFIG_MISSING` row; rule `check_blueprint` (`runtime/celestia/shared/domain/rules/blueprint_parts.py:35`); code `StartFactoryUseCase._check_blueprint` (`runtime/celestia/modules/control/usecases/start_factory_usecase.py:83`)

**Given** a Blueprint with `intent/` and `architecture/`, and neither `prds/` nor a technical design — verify: the block prints `2` then `parts`  
```bash
export FACTORY_HOME="/tmp/cfuat-tc-1-7-01/home"
export PRODUCT="$RUN_DIR/product-1-7-01"
export BLUEPRINT="$RUN_DIR/blueprint-1-7-01"
mkdir -p "$FACTORY_HOME" "$BLUEPRINT/intent" "$BLUEPRINT/architecture"
printf '# Intent\n' > "$BLUEPRINT/intent/brief.md"
printf '# Spine\n' > "$BLUEPRINT/architecture/spine.md"
find "$BLUEPRINT" -type f | wc -l
test ! -e "$BLUEPRINT/prds" && test ! -e "$BLUEPRINT/design" && echo parts
```
**And** the runner serves this home — verify: the block prints `up`  
```bash
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-7-01-install.out" 2>&1 )
config="$PRODUCT/.factory-runtime/config/factory.toml"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config"
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/tc-1-7-01-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-7-01-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```
**And** nothing was cloned for this home — verify: `test ! -e "$FACTORY_HOME/gate" && test ! -e "$FACTORY_HOME/work" && echo nothing-cloned` prints `nothing-cloned`  

**When** the User runs `celestia start` on that Blueprint  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-1-7-01.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-7-01.out"
```

**Then** the start is refused with exit 3 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-7-01.out"` prints `exit=3`  
**And** the message names both missing parts in plain words — verify: `grep -Fc 'has no PRD, no technical design; add them and start again' "$RUN_DIR/evidence/tc-1-7-01.out"` prints `1`  
**And** the message names the Blueprint folder the User passed — verify: `grep -Fc -- "$BLUEPRINT" "$RUN_DIR/evidence/tc-1-7-01.out"` prints `1`  
**And** the code is `CF604` — verify: `uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["status"], d["code"])'` prints `refused CF604`  
**And** nothing was cloned — verify: `test ! -e "$FACTORY_HOME/gate" && test ! -e "$FACTORY_HOME/work" && echo nothing-cloned` prints `nothing-cloned`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-7-01-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-7-01 "$RUN_DIR/product-1-7-01" "$RUN_DIR/blueprint-1-7-01"
rm -f "$RUN_DIR/evidence/tc-1-7-01.out" "$RUN_DIR/evidence/tc-1-7-01-install.out" \
  "$RUN_DIR/evidence/tc-1-7-01-runner.log" "$RUN_DIR/evidence/tc-1-7-01-runner.pid"
```
