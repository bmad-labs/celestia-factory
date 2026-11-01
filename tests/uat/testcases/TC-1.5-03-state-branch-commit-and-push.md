# TC-1.5-03: The state branch is a clone, a worktree, and a bot commit

Proves Story 1.5 acceptance criteria 3 and 4. The runner clones the product repo into `gate/`, checks out
`factory/state` in `gate/state/`, and commits the records the runner itself wrote as `<app slug>[bot]`. The push
lands on `origin/factory/state`, so the remote ref and the local `HEAD` agree.

**Status**: Runnable. It needs the User's GitHub App, which TC-1.5-01 proves, and one real start: the records the
commit carries are the ones the five Agent launches and the runner's ticks write. The agent runs it with the
User's authorisation; the token is used only through `GH_TOKEN="$(cat …)"`.

**Host / environment**: the User's Mac; the product repo `bmad-labs/celestia-factory-test` with the App installed;
its Factory home at `~/.celestia/bmad-labs-celestia-factory-test`; the runtime installed at
`$PRODUCT_ROOT/.factory-runtime`. Commands run from `$PRODUCT_ROOT`.

## Preconditions

- [ ] The App private key is in the keychain under the name `celestia.bmad-labs-celestia-factory-test.app-key` (TC-1.5-01 proves the mint)
- [ ] The product repo has `main` (verify: `git -C "$PRODUCT_ROOT" rev-parse --verify origin/main`)
- [ ] The pinned Claude Code sits where the runner looks for it (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version | cut -d' ' -f1` prints `2.1.308`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The Factory home is fresh, so no gate clone exists yet (verify: `test ! -e "$FACTORY_HOME/gate" && echo no-gate` prints `no-gate`)

---

### TC-1.5-03: Records reach `factory/state` in one bot commit

**Priority**: High
**Design Ref**: `04-egress-api/git.md` "Commands" Gate clone, State worktree and State commit rows; "Auth" (commit author `<app-slug>[bot]`); `01-project-structure/modules.md` `CommitStateUseCase` row; code `CommitStateUseCase` (`runtime/celestia/modules/publishing/usecases/commit_state_usecase.py`)

**Given** a fresh Factory home and no gate clone — verify: `test ! -e "$FACTORY_HOME/gate" && echo no-gate` prints `no-gate`  

**When** the User starts the Factory and waits for the runner's first `loop` to write the state commit  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
cd "$PRODUCT_ROOT"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-start.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-start.out"
# the state worktree is made by the loop timer, 60 s after the runner starts
for _ in $(seq 1 300); do
  test -d "$FACTORY_HOME/gate/state/.git" && \
    [ "$(git -C "$FACTORY_HOME/gate/state" rev-parse HEAD 2>/dev/null)" = \
      "$(git -C "$FACTORY_HOME/gate/state" rev-parse refs/remotes/origin/factory/state 2>/dev/null)" ] && break
  sleep 1
done
```

**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-start.out"` prints `exit=0`  
**And** `gate/state/` is a worktree on `factory/state` — verify: `git -C "$FACTORY_HOME/gate/state" rev-parse --abbrev-ref HEAD` prints `factory/state`  
**And** the branch is listed in the clone's worktrees — verify: `git -C "$FACTORY_HOME/gate" worktree list --porcelain | grep -c '^branch refs/heads/factory/state$'` prints `1`  
**And** the commit is pushed: local `HEAD` equals `origin/factory/state` — verify: `test "$(git -C "$FACTORY_HOME/gate/state" rev-parse HEAD)" = "$(git -C "$FACTORY_HOME/gate/state" rev-parse refs/remotes/origin/factory/state)" && echo pushed` prints `pushed`  
**And** GitHub holds the branch at that commit — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/bmad-labs/celestia-factory-test/git/ref/heads/factory%2Fstate" --jq '.ref'` prints `refs/heads/factory/state`, and its `object.sha` equals `HEAD`  
**And** the author is the App bot — verify: `git -C "$FACTORY_HOME/gate/state" log -1 --format='%an'` prints `celestia-factory[bot]`  
**And** the commit carries no `Co-authored-by` trailer — verify: `git -C "$FACTORY_HOME/gate/state" log -1 --format=%B | grep -c 'Co-authored-by'` prints `0`  
**And** the commit holds runner-written records under `.factory/` — verify: `count=$(git -C "$FACTORY_HOME/gate/state" ls-tree -r --name-only HEAD | grep -c '^\.factory/'); [ "$count" -gt 0 ] && echo "records=$count"` prints `records=<n>` with `n` above 0  
**And** the commit takes no temporary file — verify: `git -C "$FACTORY_HOME/gate/state" ls-tree -r --name-only HEAD | grep -c '\.tmp$'` prints `0`  
**And** nothing the runner wrote is left uncommitted in the state worktree — verify: `git -C "$FACTORY_HOME/gate/state" status --porcelain | wc -l` prints `0` at the moment of the check  

**Cleanup**: none. The Factory stays up for the live cases that follow; `celestia stop` at the end of the run.

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on every assertion. `evidence/tc-1503-state.txt`:

```
worktree list porcelain (branch factory/state count) = 1
pushed
celestia-factory[bot] <350774560+celestia-factory[bot]@users.noreply.github.com>
Co-authored-by count = 0
records under .factory in HEAD = 13
HEAD = 2b42a4c5c04e3ae436024d6ffae0caf5ef707910
GitHub: refs/heads/factory/state, object.sha = 2b42a4c5c04e3ae436024d6ffae0caf5ef707910
```

The 13 records are the five `agents/<id>/sessions.jsonl` files the launches wrote, `budget.json` and its
archives, `channels/general.jsonl` and `github-watch.json`.

Two corrections to this case, from the run:

- The author is `celestia-factory[bot]`, the slug of this product's App, not `celestia-uat[bot]`.
- The original last assertion was "the write journal is emptied after the commit". That is not observable from
  outside: the commit clears the journal, and the next `loop` writes and journals `github-watch.json` again, so
  the file holds a path whatever moment the check runs. The case now asserts what the journal means for the
  User: every `.factory/` path the commit took is in `HEAD`, no `.tmp` file came with it, and the state worktree
  is clean.

`factory/state` already existed on `origin` from an earlier campaign on this repo, so the run proved the update
path (worktree on the existing remote branch, new commit pushed) rather than the root-commit path.

Evidence: `evidence/tc-1503-state.txt`, `evidence/tc-start.out`.
