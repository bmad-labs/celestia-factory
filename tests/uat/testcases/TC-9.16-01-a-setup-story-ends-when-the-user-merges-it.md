# TC-9.16-01: A setup Story ends when the User merges it

Proves CAP-16 on one live court: a setup Story the User merged reads `merged` in its run record and leaves
the Lab's parked count; a setup Story claimed while the Dev is live leaves no branch and starts once the
Dev ends; a setup worktree holds the unit `SPEC.md`; and the Release report fires when every feature
Story is merged while a setup Story is still open, and names that Story.

**Status**: NOT RUN — the case needs a court on `factory-lab`, real Dev turns, and the User's merges of two
Setup PRs on GitHub.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`,
the scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. Start the court from
the GUI session (`sudo launchctl asuser 501 sudo -u admin zsh -lc '…celestia start …'`): an SSH shell
cannot read the App key from the login keychain. The court spends real Claude Code tokens.

**Harness gate**: Control YES — the agent drives the `celestia` CLI, the scratch repo with the guest's
`gh` login, and an Agent pane with `tmux -L celestia send-keys -l` then a separate `Enter`. Observation YES
— `runs/<story>/state.jsonl`, `worktrees.json`, the work clone's branches, the worktree's untracked files,
the DM inbox and the GitHub issue list are read back; no assertion rests on what an Agent says. The
User's merges are case steps, not observations.

**Priority**: Critical.

**Design ref**: `epics.md:2571-2596`; CAP-16 (`SPEC.md:194-203`); RD-11 (`reliability-decisions.md:95`);
AD-7 (`ARCHITECTURE-SPINE.md:260`); `designs/README.md:158-181` (run states, with the new `merged` row).

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The product is at the journey start state: `main` and `staging` at the same commit, which holds the
  Blueprint and a fresh install, with no `README.md`, `.gitignore` or `.github/pull_request_template.md`
  (`tests/uat/run/2026-12-06-03/evidence/pre-reset/` shows the reset)  
- [ ] The Factory home holds no `factory/state`, no Lab and no Role worktree; `registry/runtime.json` is
  kept  
- [ ] The court is started and the Plan PR is approved and merged; the plan holds three `kind: setup`
  Stories before the feature Stories, as in `tests/uat/run/2026-12-06-03/evidence/1.3-plan-pr-78.json`  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export UNIT="${UNIT:?export UNIT to the work unit id, such as spec-todo-cli}"
export UNIT_SPEC="${UNIT_SPEC:?export UNIT_SPEC to the unit spec path, such as .ai-aftifacts/specs/spec-todo-cli/SPEC.md}"
export SETUP_A="${SETUP_A:?export SETUP_A to the first setup Story id}"
export SETUP_B="${SETUP_B:?export SETUP_B to the second setup Story id}"
export SETUP_C="${SETUP_C:?export SETUP_C to the third setup Story id}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
```

Wait on a fact, never a guess: poll with `$PROJECT_ROOT/tests/uat/harness/wait_until.sh <timeout>
<interval> -- <check>`, and read Agents' words from their transcripts, not from a pane capture.

## Scenario 1: two merged Setup PRs end their Stories

**Given** the court built `$SETUP_A` and `$SETUP_B`, each Setup PR targets `main`, and the App Validator passed each at its head  
**When** the User squash-merges both PRs with `gh pr merge <n> --squash --match-head-commit <sha>`, and the runner's next loops sync `main` into `staging`  
**Then** each Story's newest run record reads `to: merged` written by `runner`, the spec at `origin/staging` reads `status: done`, and no run in Lab 1 is `parked`  
**And** a later DM merge request for either PR answers `ok`, never `CF101`  

```bash
for story in "$SETUP_A" "$SETUP_B"; do
  "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 20 -- \
    sh -c "tail -1 '$FACTORY/runs/$story/state.jsonl' | grep -q '\"to\":\"merged\"'"
  tail -1 "$FACTORY/runs/$story/state.jsonl" > "$RUN_DIR/evidence/s1-$story-last-state.json"
done
for f in "$FACTORY"/runs/*/state.jsonl; do tail -1 "$f"; done \
  | jq -c 'select(.lab_id == "lab-1" or .lab_id == null) | {story_id, to}' \
  > "$RUN_DIR/evidence/s1-lab1-states.jsonl"
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" log --format='%s' -6 origin/staging > "$RUN_DIR/evidence/s1-staging-log.txt"
```

**Pass when**: both `s1-<story>-last-state.json` files hold `"to":"merged"` and `"agent":"runner"`;
`s1-lab1-states.jsonl` holds no `"to":"parked"`; `s1-staging-log.txt` holds `$SETUP_A: done` and
`$SETUP_B: done`.

## Scenario 2: a setup Story claimed while the Dev is live leaves nothing behind

**Given** Lab 1's Dev session is live on a feature Story, and `$SETUP_C` is ready  
**When** the DM claims `$SETUP_C` into Lab 1 (or the operator runs the claim below as the DM's step), and the runner's dispatch loop runs at least twice  
**Then** the work clone holds no `setup/` branch for `$SETUP_C` and no `story-$SETUP_C` folder while the Dev is live, and the runner log names the live Dev, not "already exists"  
**And** within two loops after that Dev session ends, `$SETUP_C` is dispatched: `worktrees.json` names its `setup/` branch and its run moves to `building`  

```bash
"$CELESTIA" run set --request-id "uat-9-16-claim-c" --story-id "$SETUP_C" --to claimed --lab-id lab-1 \
  > "$RUN_DIR/evidence/s2-claim.json" 2>&1 || true
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 20 -- \
  sh -c "grep -c '$SETUP_C' '$FACTORY_HOME/logs/runner.err.log' | grep -q -v '^0$'"
git -C "$FACTORY_HOME/work" branch --list 'setup/*' > "$RUN_DIR/evidence/s2-branches-while-live.txt"
ls "$FACTORY_HOME/work/lab-1" > "$RUN_DIR/evidence/s2-lab1-folders-while-live.txt"
grep "$SETUP_C" "$FACTORY_HOME/logs/runner.err.log" | tail -5 > "$RUN_DIR/evidence/s2-runner-log.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 30 -- \
  sh -c "tail -1 '$FACTORY/runs/$SETUP_C/state.jsonl' | grep -q '\"to\":\"building\"'"
jq -c --arg s "$SETUP_C" '.worktrees[] | select(.story_id == $s)' "$FACTORY/worktrees.json" \
  > "$RUN_DIR/evidence/s2-worktree.json"
```

**Pass when**: `s2-branches-while-live.txt` holds no branch made for `$SETUP_C` while the Dev was live;
`s2-lab1-folders-while-live.txt` has no `story-$SETUP_C`; `s2-runner-log.txt` holds no `already exists and
no record gives it`; `s2-worktree.json` has `"kind":"setup"` and a `setup/` branch.

## Scenario 3: the setup worktree holds the unit spec

**Given** `$SETUP_C` is dispatched (Scenario 2)  
**When** the operator reads its worktree  
**Then** `$UNIT_SPEC` exists in the worktree, `git ls-files --others` lists it, and `git ls-tree HEAD` does not  

```bash
W="$(jq -r '.path' "$RUN_DIR/evidence/s2-worktree.json")"
{ test -f "$W/$UNIT_SPEC" && echo "present"
  git -C "$W" ls-files --others -- "$UNIT_SPEC"
  echo "--- tracked:"; git -C "$W" ls-tree -r --name-only HEAD -- "$UNIT_SPEC"; } \
  > "$RUN_DIR/evidence/s3-unit-spec.txt"
```

**Pass when**: `s3-unit-spec.txt` reads `present`, lists `$UNIT_SPEC` once, and prints nothing after
`--- tracked:`.

## Scenario 4: the Release report names an open setup Story

**Given** every feature and fix Story of `$UNIT` is merged to `staging`, and one setup Story of `$UNIT` is still open (`$SETUP_C`, PR open on `main`, not merged by the User)  
**When** the runner's next loop reads the plan on `staging`  
**Then** the DM's inbox holds one `notice` whose summary starts `Every feature and fix Story of $UNIT is done` and names `$SETUP_C`  
**And** within 15 minutes one `factory:release` issue is open, assigned to the User, and its body names the open setup Story's PR as not yet on `main`  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 30 -- \
  sh -c "grep -q 'runner:release:$UNIT' '$FACTORY/agents/delivery-manager/inbox.jsonl'"
grep "runner:release:$UNIT" "$FACTORY/agents/delivery-manager/inbox.jsonl" \
  > "$RUN_DIR/evidence/s4-release-notice.jsonl"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 30 -- \
  sh -c "cd '$PRODUCT_ROOT' && gh issue list --label factory:release --json number -q length | grep -q -v '^0$'"
(cd "$PRODUCT_ROOT" && gh issue list --label factory:release --state all \
  --json number,title,body,assignees) > "$RUN_DIR/evidence/s4-release-issue.json"
```

**Pass when**: `s4-release-notice.jsonl` has one line whose `summary` names `$SETUP_C`;
`s4-release-issue.json` holds one issue assigned to the User whose body names `$SETUP_C`'s PR number.

## Cleanup

- [ ] Close the release issue and any open Setup PR with a comment; delete the run's `setup/` and
  `story/` branches on the scratch repo  
- [ ] Stop the court with `"$CELESTIA" stop`; check no runner, launchd job or tmux server is left  
- [ ] Copy `$RUN_DIR` to the host before any host-to-guest sync (`tests/uat/run/` exists only in the
  guest)  
- [ ] Stop the VM with `tart-box stop`; `tart-box status` says `factory-lab is off`; then record the result
  in the Story spec's `## Verification`  
