# TC-1.7-02: A `claude` whose version differs from the pin refuses the start

Proves Story 1.7 acceptance criterion 3, the `CF605` branch. The Factory-owned `claude` at
`tools/claude/2.1.308/claude` reports `2.1.312`, so the start stops there. The message names the binary path, the
version it found and the pin. Nothing is cloned, so no GitHub call is made.

**Host / environment**: scratch Factory home at `/tmp/cfuat-tc-1-7-02/home`, served by the runner started by hand;
a scratch product repo installed at `$RUN_DIR/product-1-7-02` with the required settings filled and the default pin
`2.1.308`; a stand-in `claude` under `/tmp/cfuat-tc-1-7-02/tools/claude/2.1.308/`; a complete Blueprint at
`$RUN_DIR/blueprint-1-7-02`. No GitHub, no keychain, no tmux. Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] `uv` and `node` are on `PATH` (verify: `command -v uv && command -v node` prints two paths)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-7-02 && echo clean` prints `clean`)

---

### TC-1.7-02: The refusal names the binary, the found version and the pin

**Priority**: High
**Design Ref**: `03-ingress-api/rpc/control.start.md` Errors (`CF605`); `01-project-structure/configuration.md` `claude_code_version` row; `01-project-structure/error-codes.md` `CF605 CLAUDE_VERSION_MISMATCH` row; code `StartFactoryUseCase._check_claude` (`runtime/celestia/modules/control/usecases/start_factory_usecase.py:103`) and `ClaudeCliProcessApi.version` (`runtime/celestia/shared/api/impl/claude_cli_process_api.py:37`)

**Given** a complete Blueprint with the four required parts — verify: the block prints `4`  
```bash
export FACTORY_HOME="/tmp/cfuat-tc-1-7-02/home"
export PRODUCT="$RUN_DIR/product-1-7-02"
export BLUEPRINT="$RUN_DIR/blueprint-1-7-02"
mkdir -p "$FACTORY_HOME" "$BLUEPRINT/intent" "$BLUEPRINT/prds" "$BLUEPRINT/architecture/designs"
printf '# Intent\n' > "$BLUEPRINT/intent/brief.md"
printf '# PRD\n' > "$BLUEPRINT/prds/prd.md"
printf '# Spine\n' > "$BLUEPRINT/architecture/spine.md"
printf '# Design\n' > "$BLUEPRINT/architecture/designs/README.md"
find "$BLUEPRINT" -type f | wc -l
```
**And** the installed config pins `2.1.308` — verify: the block prints `1`  
```bash
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-7-02-install.out" 2>&1 )
config="$PRODUCT/.factory-runtime/config/factory.toml"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config"
grep -cE '^claude_code_version = "2\.1\.308"' "$config"
```
**And** the Factory-owned `claude` for that pin reports another version — verify: the block prints `2.1.312`  
```bash
mkdir -p "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308"
printf '#!/bin/sh\necho "2.1.312 (Claude Code)"\n' > "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude"
chmod +x "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude"
"$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude" --version | cut -d' ' -f1
```
**And** the runner serves this home — verify: the block prints `up`  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/tc-1-7-02-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-7-02-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```

**When** the User runs `celestia start` on that Blueprint  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-1-7-02.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-7-02.out"
```

**Then** the start is refused with exit 3 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-7-02.out"` prints `exit=3`  
**And** the message names the binary the runner ran — verify: `grep -Fc -- "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude --version gave version 2.1.312, not the pinned 2.1.308" "$RUN_DIR/evidence/tc-1-7-02.out"` prints `1`  
**And** the code is `CF605` — verify: `uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["status"], d["code"])'` prints `refused CF605`  
**And** nothing was cloned — verify: `test ! -e "$FACTORY_HOME/gate" && test ! -e "$FACTORY_HOME/work" && echo nothing-cloned` prints `nothing-cloned`  
**And** no Agent was launched, so no CLI shim was installed — verify: `test ! -e "$FACTORY_HOME/bin/celestia" && echo no-shim` prints `no-shim`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-7-02-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-7-02 "$RUN_DIR/product-1-7-02" "$RUN_DIR/blueprint-1-7-02"
rm -f "$RUN_DIR/evidence/tc-1-7-02.out" "$RUN_DIR/evidence/tc-1-7-02-install.out" \
  "$RUN_DIR/evidence/tc-1-7-02-runner.log" "$RUN_DIR/evidence/tc-1-7-02-runner.pid"
```
