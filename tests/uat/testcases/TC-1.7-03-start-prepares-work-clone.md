# TC-1.7-03: A passing start builds the work clone with its worktrees

Proves Story 1.7 acceptance criterion 4. Every check passes, so `SyncStagingCommand` brings `staging` up to `main`
(creating the branch when the remote has only `main`), and `StartFactoryUseCase` builds `work/` with a read-only
`staging/` and one worktree per shared Role. The User's own checkout keeps its HEAD and its clean status.

**Status**: BLOCKED — needs the User's GitHub App token (TC-1.5-01), the pinned Claude Code, and the Factory tmux
server. The agent must not use the User's keychain, product repo or tmux server. The User runs it.

**Host / environment**: the User's Mac; scratch GitHub repo `celestia-uat/sandbox` with `main` only and the App
installed; the User's clone of it at `$RUN_DIR/checkout-1-7-03`; scratch Factory home at `/tmp/cfuat-tc-1-7-03/home`
with the real Claude Code `2.1.308` copied to `/tmp/cfuat-tc-1-7-03/tools/claude/2.1.308/claude`; the product repo
installed at `$RUN_DIR/product-1-7-03` with real App ids; a complete Blueprint at `$RUN_DIR/blueprint-1-7-03`.
Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] The App private key is in the keychain under account `123456` (verify: `security find-generic-password -s celestia.celestia-uat-sandbox.app-key -a 123456 > /dev/null && echo item` prints `item`)
- [ ] The scratch repo has `main` and no `staging` yet (verify: `gh api repos/celestia-uat/sandbox/branches --jq '[.[].name]'` prints a list with `main` and without `staging`)
- [ ] The real pinned Claude Code sits in this case's tools folder (verify: `/tmp/cfuat-tc-1-7-03/tools/claude/2.1.308/claude --version | cut -d' ' -f1` prints `2.1.308`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-7-03 && echo clean` prints `clean`)

---

### TC-1.7-03: Six worktrees appear and the User's checkout is untouched

**Priority**: High
**Design Ref**: `04-egress-api/git.md` "Commands" Sync staging, Work clone, Staging worktree and Role worktree rows; `03-ingress-api/rpc/control.start.md` Result; `01-project-structure/modules.md` `StartFactoryUseCase` row

**Given** a Blueprint with the four required parts and a valid config that names App `123456` — verify: the block prints `2`  
```bash
export UAT_OWNER=celestia-uat
export UAT_NAME=sandbox
export FACTORY_HOME="/tmp/cfuat-tc-1-7-03/home"
export PRODUCT="$RUN_DIR/product-1-7-03"
export BLUEPRINT="$RUN_DIR/blueprint-1-7-03"
export CHECKOUT="$RUN_DIR/checkout-1-7-03"
mkdir -p "$FACTORY_HOME"
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-7-03-install.out" 2>&1 )
config="$PRODUCT/.factory-runtime/config/factory.toml"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config"
mkdir -p "$BLUEPRINT/intent" "$BLUEPRINT/prds" "$BLUEPRINT/architecture/designs"
printf '# Intent\n' > "$BLUEPRINT/intent/brief.md"
printf '# PRD\n' > "$BLUEPRINT/prds/prd.md"
printf '# Spine\n' > "$BLUEPRINT/architecture/spine.md"
printf '# Design\n' > "$BLUEPRINT/architecture/designs/README.md"
grep -cE '^budget_usd_per_day = 25.0$|^github_app_id = 123456$' "$config"
```
**And** the User's checkout is clean and its HEAD is recorded — verify: the block prints `0`, then one SHA (clone messages may come first)  
```bash
gh repo clone "$UAT_OWNER/$UAT_NAME" "$CHECKOUT"
git -C "$CHECKOUT" rev-parse HEAD > "$RUN_DIR/evidence/tc-1-7-03-checkout-head.txt"
git -C "$CHECKOUT" status --porcelain | wc -l
cat "$RUN_DIR/evidence/tc-1-7-03-checkout-head.txt"
```
**And** the runner serves this home — verify: the block prints `up`  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo "$UAT_OWNER/$UAT_NAME" \
  > "$RUN_DIR/evidence/tc-1-7-03-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-7-03-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```
**And** no work clone exists yet — verify: `test ! -e "$FACTORY_HOME/work" && echo no-work` prints `no-work`  

**When** the User runs `celestia start` on that Blueprint  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-1-7-03.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-7-03.out"
```

**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-7-03.out"` prints `exit=0`  
**And** `work/` holds the six worktrees of `staging/` and the five shared Roles — verify: `ls -d "$FACTORY_HOME"/work/{staging,po,architect,delivery-manager,review-lead,operations-director} | wc -l` prints `6`  
**And** git lists them — verify: `git -C "$FACTORY_HOME/work" worktree list --porcelain | grep -c '^worktree '` prints `7`  
**And** `staging/` sits at `origin/staging` — verify: `test "$(git -C "$FACTORY_HOME/work/staging" rev-parse HEAD)" = "$(git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging)" && echo at-staging` prints `at-staging`  
**And** every Role worktree sits at `origin/staging` — verify: `for role in po architect delivery-manager review-lead operations-director; do test "$(git -C "$FACTORY_HOME/work/$role" rev-parse HEAD)" = "$(git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging)" || echo "off: $role"; done; echo roles-ok` prints only `roles-ok`  
**And** `staging` was created on GitHub from `main` and holds it — verify: `gh api "repos/$UAT_OWNER/$UAT_NAME/compare/main...staging" --jq .status` prints `identical`  
**And** no file in `staging/` is writable by its owner — verify: `find "$FACTORY_HOME/work/staging" -type f -perm -u+w | wc -l` prints `0`  
**And** the Agents' worktrees stay writable — verify: `touch "$FACTORY_HOME/work/po/.uat-write-check" && rm "$FACTORY_HOME/work/po/.uat-write-check" && echo po-writable` prints `po-writable`  
**And** the User's checkout keeps its HEAD and a clean status — verify: `test "$(git -C "$CHECKOUT" rev-parse HEAD)" = "$(cat "$RUN_DIR/evidence/tc-1-7-03-checkout-head.txt")" && test "$(git -C "$CHECKOUT" status --porcelain | wc -l)" -eq 0 && echo untouched` prints `untouched`  
**And** the summary names the Agents that run — verify: `grep -Fc 'Agents running:' "$RUN_DIR/evidence/tc-1-7-03.out"` prints `1`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-7-03-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
tmux -L celestia kill-session -t factory 2>/dev/null || true
rm -rf /tmp/cfuat-tc-1-7-03 "$RUN_DIR/product-1-7-03" "$RUN_DIR/blueprint-1-7-03" "$RUN_DIR/checkout-1-7-03"
rm -f "$RUN_DIR/evidence/tc-1-7-03.out" "$RUN_DIR/evidence/tc-1-7-03-install.out" \
  "$RUN_DIR/evidence/tc-1-7-03-runner.log" "$RUN_DIR/evidence/tc-1-7-03-runner.pid" \
  "$RUN_DIR/evidence/tc-1-7-03-checkout-head.txt"
```
