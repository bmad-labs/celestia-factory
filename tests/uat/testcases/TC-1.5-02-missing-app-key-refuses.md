# TC-1.5-02: A missing App key refuses the token mint with CF604

Proves Story 1.5 acceptance criterion 2. The keychain holds no item `celestia.celestia-uat-sandbox.app-key`, so
the first call that needs a token refuses with `CF604` and the message names the item. `celestia start` stops
there: no token file, no `gate/` clone.

**Status**: BLOCKED — the runner reads the User's login keychain, which the agent must not call. The User runs it.

**Host / environment**: the User's Mac and login keychain with no App-key item; a scratch Factory home at
`/tmp/cfuat-tc-1-5-02/home` served by the runner; a scratch product repo at `$RUN_DIR/product-1-5-02` with a valid
config; a stand-in `claude` that reports the pinned version, so the start reaches the git step. Commands run from
`$PROJECT_ROOT`.

## Preconditions

- [ ] `uv`, `node` and `git` are on `PATH` (verify: `command -v uv && command -v node && command -v git` prints three paths)
- [ ] The keychain holds no App-key item (verify: `security find-generic-password -s celestia.celestia-uat-sandbox.app-key -a 123456 -w` prints nothing and exits 44)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-5-02 && echo clean` prints `clean`)

---

### TC-1.5-02: The refusal names the keychain item and nothing is cloned

**Priority**: High
**Design Ref**: `01-project-structure/error-codes.md` `CF604 CONFIG_MISSING` row; `04-egress-api/macos-host.md` "App private key" row; `04-egress-api/git.md` "Sync staging" row; code `GitHubAppTokenApi._jwt` (`runtime/celestia/shared/api/impl/github_app_token_api.py:101`)

**Given** a valid config that names App `123456` and installation `7890123` — verify: the block prints `2`  
```bash
export UAT_OWNER=celestia-uat
export UAT_NAME=sandbox
export UAT_SLUG="$UAT_OWNER-$UAT_NAME"
export FACTORY_HOME="/tmp/cfuat-tc-1-5-02/home"
export PRODUCT="$RUN_DIR/product-1-5-02"
export BLUEPRINT="$RUN_DIR/blueprint-1-5-02"
mkdir -p "$FACTORY_HOME"
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-5-02-install.out" 2>&1 )
config="$PRODUCT/.factory-runtime/config/factory.toml"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config"
grep -cE '^budget_usd_per_day = 25.0$|^github_app_id = 123456$' "$config"
```
**And** the Blueprint holds the four required parts — verify: the block prints `blueprint`  
```bash
mkdir -p "$BLUEPRINT/intent" "$BLUEPRINT/prds" "$BLUEPRINT/architecture/designs"
printf '# Intent\n' > "$BLUEPRINT/intent/brief.md"
printf '# PRD\n' > "$BLUEPRINT/prds/prd.md"
printf '# Spine\n' > "$BLUEPRINT/architecture/spine.md"
printf '# Design\n' > "$BLUEPRINT/architecture/designs/README.md"
echo blueprint
```
**And** a stand-in Factory-owned `claude` reports the pin `2.1.308` — verify: the block prints `2.1.308`  
```bash
mkdir -p "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308"
printf '#!/bin/sh\necho "2.1.308 (Claude Code)"\n' > "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude"
chmod +x "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude"
"$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude" --version | cut -d' ' -f1
```
**And** the runner serves this home — verify: the block prints `up`  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo "$UAT_OWNER/$UAT_NAME" \
  > "$RUN_DIR/evidence/tc-1-5-02-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-5-02-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```
**And** no token was written yet — verify: `test ! -e "$FACTORY_HOME/secrets/app-token" && echo no-token` prints `no-token`  

**When** the User runs `celestia start` on that Blueprint  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-1-5-02.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-5-02.out"
```

**Then** the start is refused with exit 3 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-5-02.out"` prints `exit=3`  
**And** the message names the missing keychain item — verify: `grep -Fc 'keychain item celestia.celestia-uat-sandbox.app-key is missing' "$RUN_DIR/evidence/tc-1-5-02.out"` prints `1`  
**And** no token file was written — verify: `test ! -e "$FACTORY_HOME/secrets/app-token" && echo no-token` prints `no-token`  
**And** nothing was cloned — verify: `test ! -e "$FACTORY_HOME/gate" && test ! -e "$FACTORY_HOME/work" && echo nothing-cloned` prints `nothing-cloned`  
**And** the refusal is `CF604`, not another code — verify: `uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["status"], d["code"])'` prints `refused CF604`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-5-02-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-5-02 "$RUN_DIR/product-1-5-02" "$RUN_DIR/blueprint-1-5-02"
rm -f "$RUN_DIR/evidence/tc-1-5-02.out" "$RUN_DIR/evidence/tc-1-5-02-install.out" \
  "$RUN_DIR/evidence/tc-1-5-02-runner.log" "$RUN_DIR/evidence/tc-1-5-02-runner.pid"
```
