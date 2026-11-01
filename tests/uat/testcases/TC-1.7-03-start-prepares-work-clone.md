# TC-1.7-03: A passing start builds the work clone with its worktrees

Proves Story 1.7 acceptance criterion 4. Every check passes, so `SyncStagingCommand` brings `staging` up to `main`
(creating the branch when the remote has only `main`), and `StartFactoryUseCase` builds `work/` with a read-only
`staging/` and one worktree per shared Role. The User's own checkout keeps its HEAD and its clean status.

**Status**: Runnable. It needs the User's GitHub App token (TC-1.5-01), the pinned Claude Code, and the Factory
tmux server. The agent runs it with the User's authorisation, on the product repo `bmad-labs/celestia-factory-test`.

**Host / environment**: the User's Mac; the product repo `bmad-labs/celestia-factory-test` with the App installed,
cloned at `$PRODUCT_ROOT`; its Factory home at `~/.celestia/bmad-labs-celestia-factory-test`; the runtime
installed at `$PRODUCT_ROOT/.factory-runtime`; a complete Blueprint at
`$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts`. Commands run from `$PRODUCT_ROOT`.

## Preconditions

- [ ] The App private key is in the keychain under `celestia.bmad-labs-celestia-factory-test.app-key` (TC-1.5-01 proves the mint)
- [ ] The product repo has `main`, and `staging` is absent or equal to `main` (verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/bmad-labs/celestia-factory-test/compare/main...staging" --jq .status` prints `identical`, or answers 404 when `staging` does not exist yet)
- [ ] The pinned Claude Code sits in the Factory tools folder (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version | cut -d' ' -f1` prints `2.1.308`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The Factory home is fresh, so no work clone exists yet (verify: `test ! -e "$FACTORY_HOME/work" && echo no-work` prints `no-work`)

---

### TC-1.7-03: Six worktrees appear and the User's checkout is untouched

**Priority**: High
**Design Ref**: `04-egress-api/git.md` "Commands" Sync staging, Work clone, Staging worktree and Role worktree rows; `03-ingress-api/rpc/control.start.md` Result; `01-project-structure/modules.md` `StartFactoryUseCase` row

**Given** the User's checkout is clean and its HEAD is recorded — verify: the block prints `0`, then one SHA  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
cd "$PRODUCT_ROOT"
git rev-parse HEAD > "$RUN_DIR/evidence/pre-head.txt"
git status --porcelain | wc -l
cat "$RUN_DIR/evidence/pre-head.txt"
```
**And** no work clone exists yet — verify: `test ! -e "$FACTORY_HOME/work" && echo no-work` prints `no-work`  

**When** the User runs `celestia start` on that Blueprint  
```bash
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-start.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-start.out"
```

**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-start.out"` prints `exit=0`  
**And** `work/` holds the six worktrees of `staging/` and the five shared Roles — verify: `ls -d "$FACTORY_HOME"/work/{staging,po,architect,delivery-manager,review-lead,operations-director} | wc -l` prints `6`  
**And** git lists them — verify: `git -C "$FACTORY_HOME/work" worktree list --porcelain | grep -c '^worktree '` prints `7`  
**And** `staging/` sits at `origin/staging` — verify: `test "$(git -C "$FACTORY_HOME/work/staging" rev-parse HEAD)" = "$(git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging)" && echo at-staging` prints `at-staging`  
**And** every Role worktree sits at `origin/staging` — verify: `for role in po architect delivery-manager review-lead operations-director; do test "$(git -C "$FACTORY_HOME/work/$role" rev-parse HEAD)" = "$(git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging)" || echo "off: $role"; done; echo roles-ok` prints only `roles-ok`  
**And** `staging` holds `main` on GitHub — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/bmad-labs/celestia-factory-test/compare/main...staging" --jq .status` prints `identical`  
**And** no file in `staging/` is writable by its owner — verify: `find "$FACTORY_HOME/work/staging" -type f -perm -u+w | wc -l` prints `0`  
**And** the Agents' worktrees stay writable — verify: `touch "$FACTORY_HOME/work/po/.uat-write-check" && rm "$FACTORY_HOME/work/po/.uat-write-check" && echo po-writable` prints `po-writable`  
**And** the User's checkout keeps its HEAD and a clean status — verify: `test "$(git -C "$PRODUCT_ROOT" rev-parse HEAD)" = "$(cat "$RUN_DIR/evidence/pre-head.txt")" && test "$(git -C "$PRODUCT_ROOT" status --porcelain | wc -l)" -eq 0 && echo untouched` prints `untouched`  
**And** the summary names the Agents that run — verify: `grep -Fc 'Agents running:' "$RUN_DIR/evidence/tc-start.out"` prints `1`  

**Cleanup**: none. The Factory stays up for the live cases that follow; `celestia stop` at the end of the run.

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on every assertion. `evidence/tc-1703-work.txt`:

```
six folders = 6
worktree count = 7
staging at origin/staging -> at-staging
roles at origin/staging -> roles-ok
staging files writable by owner = 0
po-writable
staging HEAD = 9446dbb (detached)
GitHub compare main...staging -> identical
```

The start printed `Started on …/planning-artifacts. Agents running: Nahida, Zhongli, Domain Keeper, Neuvillette,
Asmoday.` The User's checkout stayed at `9446dbb` with an empty `git status` (the runtime writes
`.factory-runtime/celestia/**/__pycache__` when `uv` runs the CLI in place; the run removed them after the case).

One correction to this case, from the run: the original `When` used a scratch product repo and a separate
`checkout-1-7-03` clone. The run uses the product repo itself, so the "User's checkout" the case protects is
`$PRODUCT_ROOT`, and no second clone is made.

Evidence: `evidence/tc-1703-work.txt`, `evidence/tc-start.out`, `evidence/pre-head.txt`,
`evidence/pre-status.txt`.
