# TC-9.4-01: A setup Story reaches `main`

Proves CAP-4 on one live court: a `kind: setup` Story is dispatched on `setup/<slug>` from `main`, its
worktree record says `kind: setup`, its PR targets `main` with product files only, and the next
`main` → `staging` sync writes its status-only `done`.

**Status**: NOT RUN — the case needs a court on `factory-lab`, a real Dev turn, and the User's merge of
the setup PR on GitHub. No court was started and no block below has been executed.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`,
the scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. The court spends
real Claude Code tokens.

**Harness gate**: Control YES — the agent drives the real `celestia` CLI, the runner socket and the
court. Observation YES — `worktrees.json`, the plan's Story spec at `origin/staging`, the PR's base and
file list, and the sync's commits are read back; no assertion rests on what the product prints about
itself. The User's merge is a case step, not an observation.

**Priority**: Critical.

**Design ref**: `epics.md:2298-2322`; CAP-4 (`SPEC.md:70-79`); AD-23 (`ARCHITECTURE-SPINE.md:558-560`);
AD-7 (`:252-258`); AD-6 (`:238-245`); `designs/04-egress-api/github.md:74`.

## Preconditions

- [ ] The VM is up and the court answers: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The plan holds a `kind: setup` Story whose `touches` name a config or workflow path, at the front of
  its unit and `ready-for-dev`  
- [ ] The scratch product is clean and on its `main`: `git -C "$PRODUCT_ROOT" status --short` prints
  nothing and `git -C "$PRODUCT_ROOT" rev-parse --abbrev-ref HEAD` prints `main`  
- [ ] The CLI answers: `"$FACTORY_HOME/bin/celestia" status` prints a running summary, never `command not
  found`  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
export STORY="${STORY:?export STORY to the setup Story id}"
export SLUG="${SLUG:?export SLUG to the setup Story title slug}"
export SPEC_PATH="${SPEC_PATH:?export SPEC_PATH to the Story spec path under .ai-aftifacts/implementation-artifacts}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
```

## Scenario 1: a setup Story goes to `main` and turns `done` on `staging`

**Given** a `kind: setup` Story is planned at `ready-for-dev`, and the Delivery Manager claims it with
`"$CELESTIA" run set --request-id "uat-9-4-claim" --story-id "$STORY" --to claimed --lab-id lab-1`  
**When** dispatch runs, the Dev Agent commits a `.factory-runtime/config/**` or `.github/workflows/**` file
and opens the PR with `kind: setup`, and the User squash-merges it into `main`  
**Then** `worktrees.json` names the Story's worktree with `kind: setup` and branch `setup/$SLUG`, the PR's
base is `main` and its files hold no Ticket Tree path, and after `"$CELESTIA" request sync-staging` runs
the spec at `origin/staging` reads `status: done` with one `done` commit on top of the merge  

```bash
"$CELESTIA" run set --request-id "uat-9-4-claim" \
  --story-id "$STORY" --to claimed --lab-id lab-1 \
  > "$RUN_DIR/evidence/claim.json"
jq -c --arg story "$STORY" \
  '.worktrees[] | select(.story_id == $story)' \
  "$FACTORY/worktrees.json" > "$RUN_DIR/evidence/worktree.json"
```

After the Dev Agent pushes and opens the PR, read the PR back:

```bash
gh pr view "$(jq -r '.data.number' "$RUN_DIR/evidence/pr-open.json")" --repo "$PRODUCT_REPO" \
  --json baseRefName,files,state,headRefName \
  > "$RUN_DIR/evidence/setup-pr.json"
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" show "origin/setup/$SLUG:$(jq -r '.spec_path' "$RUN_DIR/evidence/claim.json")" \
  > "$RUN_DIR/evidence/spec-before-merge.md" 2>/dev/null || true
```

After the User merges, retry the sync and read the merged `staging`:

```bash
"$CELESTIA" request sync-staging --request-id "uat-9-4-sync-1" \
  > "$RUN_DIR/evidence/sync.json"
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" show "origin/staging:$SPEC_PATH" \
  > "$RUN_DIR/evidence/spec-after-sync.md"
git -C "$PRODUCT_ROOT" log -1 --format='%s' origin/staging \
  > "$RUN_DIR/evidence/staging-head.txt"
```

**Pass when**: `worktree.json` has `"kind":"setup"` and `"branch":"setup/$SLUG"`; `setup-pr.json` has
`"baseRefName":"main"` and no file under `.ai-aftifacts/` or `epics.md`; `spec-after-sync.md` holds
`status: done`; and `staging-head.txt` reads `$STORY: done`.

## Cleanup

- [ ] Reset the scratch product's `staging` and `main` to the commits the case started from, and delete
  the `setup/$SLUG` branch on the scratch repo  
- [ ] Stop the court with `"$CELESTIA" stop`; stop the VM with `tart-box stop`  
- [ ] Copy every file above into `$RUN_DIR/evidence/`, then record the result in the Story spec  
