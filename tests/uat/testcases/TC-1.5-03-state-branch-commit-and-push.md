# TC-1.5-03: The state branch is a clone, a worktree, and a bot commit

Proves Story 1.5 acceptance criteria 3 and 4. The runner clones the product repo into `gate/`, checks out
`factory/state` in `gate/state/`, and commits the records the runner itself wrote as `<app slug>[bot]`. The push
lands on `origin/factory/state`, so the remote ref and the local `HEAD` agree.

**Status**: BLOCKED — needs the User's GitHub App and keychain item (TC-1.5-01), the real pinned `claude`, and
real Agent sessions on the private tmux server, which produce the records. The agent must not use the User's
keychain or product repo. The User runs it.

**Host / environment**: the User's Mac, login keychain with the App key, App installed on scratch repo
`celestia-uat/sandbox` with a `main` branch; scratch Factory home at `/tmp/cfuat-tc-1-5-03/home`; product repo
installed at `$RUN_DIR/product-1-5-03` with real App ids. The real Claude Code `2.1.308` is copied by the User to
`/tmp/cfuat-tc-1-5-03/tools/claude/2.1.308/claude`. Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] The App private key is in the keychain under account `123456` (verify: `security find-generic-password -s celestia.celestia-uat-sandbox.app-key -a 123456 > /dev/null && echo item` prints `item`)
- [ ] The scratch repo has `main` and no `factory/state` yet (verify: `gh api repos/celestia-uat/sandbox/branches --jq '[.[].name]'` prints a list with `main` and without `factory/state`)
- [ ] The real pinned Claude Code sits in this case's tools folder (verify: `/tmp/cfuat-tc-1-5-03/tools/claude/2.1.308/claude --version | cut -d' ' -f1` prints `2.1.308`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-5-03 && echo clean` prints `clean`)

---

### TC-1.5-03: Records reach `factory/state` in one bot commit

**Priority**: High
**Design Ref**: `04-egress-api/git.md` "Commands" Gate clone, State worktree and State commit rows; "Auth" (commit author `<app-slug>[bot]`); `01-project-structure/modules.md` `CommitStateUseCase` row; code `CommitStateUseCase` (`runtime/celestia/modules/publishing/usecases/commit_state_usecase.py`)

**Given** a valid config that names App `123456` and installation `7890123` — verify: the block prints `2`  
```bash
export UAT_OWNER=celestia-uat
export UAT_NAME=sandbox
export UAT_SLUG="$UAT_OWNER-$UAT_NAME"
export APP_SLUG=celestia-uat
export FACTORY_HOME="/tmp/cfuat-tc-1-5-03/home"
export PRODUCT="$RUN_DIR/product-1-5-03"
export BLUEPRINT="$RUN_DIR/blueprint-1-5-03"
mkdir -p "$FACTORY_HOME"
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-5-03-install.out" 2>&1 )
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
**And** the runner serves this home — verify: the block prints `up`  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo "$UAT_OWNER/$UAT_NAME" \
  > "$RUN_DIR/evidence/tc-1-5-03-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-5-03-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```
**And** the real pinned `claude` sits where the runner looks for it — verify: `test -x "$(dirname "$FACTORY_HOME")/tools/claude/2.1.308/claude" && echo claude` prints `claude`  
**And** no gate clone exists yet — verify: `test ! -e "$FACTORY_HOME/gate" && echo no-gate` prints `no-gate`  

**When** the User starts the Factory and waits for the first state commit  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-1-5-03-start.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-5-03-start.out"
for _ in $(seq 1 300); do
  test -d "$FACTORY_HOME/gate/state/.git" && \
    [ "$(git -C "$FACTORY_HOME/gate/state" rev-parse HEAD 2>/dev/null)" = \
      "$(git -C "$FACTORY_HOME/gate/state" rev-parse refs/remotes/origin/factory/state 2>/dev/null)" ] && break
  sleep 1
done
```

**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-5-03-start.out"` prints `exit=0`  
**And** `gate/state/` is a worktree on `factory/state` — verify: `git -C "$FACTORY_HOME/gate/state" rev-parse --abbrev-ref HEAD` prints `factory/state`  
**And** the branch is listed in the clone's worktrees — verify: `git -C "$FACTORY_HOME/gate" worktree list --porcelain | grep -c '^branch refs/heads/factory/state$'` prints `1`  
**And** the commit is pushed: local `HEAD` equals `origin/factory/state` — verify: `test "$(git -C "$FACTORY_HOME/gate/state" rev-parse HEAD)" = "$(git -C "$FACTORY_HOME/gate/state" rev-parse refs/remotes/origin/factory/state)" && echo pushed` prints `pushed`  
**And** GitHub holds the branch — verify: `gh api "repos/$UAT_OWNER/$UAT_NAME/git/ref/heads/factory%2Fstate" --jq .ref` prints `refs/heads/factory/state`  
**And** the author is the App bot — verify: `git -C "$FACTORY_HOME/gate/state" log -1 --format='%an'` prints `celestia-uat[bot]`  
**And** the commit carries no `Co-authored-by` trailer — verify: `git -C "$FACTORY_HOME/gate/state" log -1 --format=%B | grep -c 'Co-authored-by'` prints `0`  
**And** the commit holds runner-written records under `.factory/` — verify: `count=$(git -C "$FACTORY_HOME/gate/state" ls-tree -r --name-only HEAD | grep -c '^\.factory/'); [ "$count" -gt 0 ] && echo "records=$count"` prints `records=<n>` with `n` above 0  
**And** the write journal is emptied after the commit — verify: `test ! -s "$FACTORY_HOME/registry/write-journal.txt" && echo journal-empty` prints `journal-empty`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-5-03-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
tmux -L celestia kill-session -t factory 2>/dev/null || true
rm -rf /tmp/cfuat-tc-1-5-03 "$RUN_DIR/product-1-5-03" "$RUN_DIR/blueprint-1-5-03"
rm -f "$RUN_DIR/evidence/tc-1-5-03-install.out" "$RUN_DIR/evidence/tc-1-5-03-runner.log" \
  "$RUN_DIR/evidence/tc-1-5-03-runner.pid" "$RUN_DIR/evidence/tc-1-5-03-start.out"
```
