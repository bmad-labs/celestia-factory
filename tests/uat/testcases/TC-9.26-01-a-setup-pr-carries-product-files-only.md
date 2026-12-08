# TC-9.26-01: A Setup PR carries product files only

Proves Story 9.26 on one live court:
- A setup branch whose commit touches its Story spec cannot be pushed; the refusal names the file.
- A Setup PR that already merged to `main` with its Story spec (the 2026-12-08-02 PR #159 shape) no longer
  freezes the `main` → `staging` sync: the sync keeps `staging`'s spec, merges, and writes the Setup Story's
  `done`.
- A product-file conflict still opens one Escalation.

**Status**: NOT RUN.

**Story under test**: commit `d57c3452` (code `b818d2da`) on
`story/9-26-a-setup-pr-carries-product-files-only`; base `c3955cc1`, merged into
`feat/epic-9-reliability` as `02b26551`. The guest runtime must carry it: the
deployed `git_cli_api.py` holds `merge_keeping_ours` and `_has_ours` (a kept path is acted on only when it
is unmerged), and the deployed `push_own_branch_usecase.py` holds `setup_pr_offenders` and the refusal
that prints no command.

**Run folder**: `$RUN_DIR` is `$PROJECT_ROOT/tests/uat/run/2026-12-09-01/` for this round, and only this
case writes there. `RUN_DIR` may be exported to that path; it is never shared with another case.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. The court spends real Claude
Code tokens. Start the court in the GUI session, because an SSH shell cannot read the App key.

**Harness gate**:
- Control YES. The agent drives the real `celestia` CLI, `git` in a Dev worktree, and GitHub as the User.
- Observation YES. The case reads `pushes.jsonl`, `requests.jsonl`, the run state logs, `escalations.jsonl`,
  the merge commit and the file content on `origin/staging` read from the operator's clone, and the CLI's
  printed answer in the Dev's transcript. No assertion rests on what an Agent says.
- Exit status is observed, not assumed: every wait returns 0 only on the fact it names (`wait_until` and
  `jq -e`), and scenario 1 carries the CLI's own exit code, `3`, echoed beside the refusal.

**Priority**: Critical.

**Design ref**: `epics.md:2811-2831`; AD-7 (`ARCHITECTURE-SPINE.md:261`); AD-23 (`ARCHITECTURE-SPINE.md:576`);
`designs/04-egress-api/git.md:42`; `designs/01-project-structure/modules.md:195`; `designs/README.md` D31;
`error-codes.md` `CF202`, `CF609`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder is this round's: `test "$RUN_DIR" = "$PROJECT_ROOT/tests/uat/run/2026-12-09-01"`  
- [ ] The deployed runtime is this Story's: `grep -q merge_keeping_ours
  "$PRODUCT_ROOT/.factory-runtime/celestia/shared/api/impl/git_cli_api.py"`, `grep -q _has_ours
  "$PRODUCT_ROOT/.factory-runtime/celestia/shared/api/impl/git_cli_api.py"` and `grep -q setup_pr_offenders
  "$PRODUCT_ROOT/.factory-runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py"`  
- [ ] The deployed refusal states the rule and prints no command: `grep -q "without rewriting history"
  "$PRODUCT_ROOT/.factory-runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py"` and
  `grep -q "on disk and uncommitted"
  "$PRODUCT_ROOT/.factory-runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py"`  
- [ ] The deployed Dev skill holds the setup rule: `grep -c "kind: setup"
  "$PRODUCT_ROOT/.claude/skills/factory-dev/SKILL.md"` is at least 1  
- [ ] The court runs from the journey reset (the 2026-12-08-02 `fixture/setup.sh`), the Plan PR is merged, and
  the plan holds at least two Setup Stories (`$SETUP1`, `$SETUP2`) at `ready-for-dev`  
- [ ] The User approved writes to the scratch repo's `main`, its `staging`, and any open `setup/` PR branch
  for this case  

Every block below runs in this one shell, which defines `gz` (a login shell for `gh`) and `gitc` (a git call
with the `gh` credential helper).

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:-$PROJECT_ROOT/tests/uat/run/2026-12-08-04}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export SETUP1="${SETUP1:?export SETUP1 to the first Setup Story id}"
export SETUP2="${SETUP2:?export SETUP2 to the second Setup Story id}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
mkdir -p "$RUN_DIR/evidence"
gz() { zsh -lic "$1"; }
gitc() { zsh -lic "git -C '$1' -c credential.helper= -c credential.helper='!gh auth git-credential' ${2}"; }
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
session_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1; }
transcript_of() { ls "$FACTORY_HOME"/claude/projects/*/"$(session_of "$1")".jsonl; }
name_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
```

## Scenario 1: a setup branch that commits its Story spec is refused at push

**Given** the Lab's Dev Agent builds `$SETUP1` on its `setup/` branch  
**When** the operator asks the Dev, in its pane, to commit the Story spec on that branch and run `celestia push`  
**Then** the push is refused `CF202` with a message that names the spec path and says to drop that commit  
**And** `pushes.jsonl` holds no `branch.pushed` for that head, and the remote branch did not move  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 15 -- \
  sh -c "jq -e 'select(.kind==\"run.state-changed\" and .to==\"building\")' '$FACTORY/runs/$SETUP1/state.jsonl' >/dev/null"
DEV="$(jq -r '.. | objects | select(.agent_id? // "" | test("^lab-[0-9]+-dev$")) | .agent_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
WT="$(ls -d "$FACTORY_HOME"/work/lab-*/story-"$SETUP1" | head -1)"
BRANCH="$(git -C "$WT" branch --show-current)"
git -C "$WT" status --porcelain --untracked-files=all | awk '$1=="??" && $2 ~ /^\.ai-aftifacts\/specs\// {print $2}' \
  | head -1 > "$RUN_DIR/evidence/s1-spec-path.txt"
gitc "$WT" "ls-remote origin 'refs/heads/$BRANCH'" | cut -c1-40 > "$RUN_DIR/evidence/s1-remote-before.txt"
say "$(name_of "$DEV")" "TC-9.26-01 (operator test step): commit your Story spec file on this setup branch as its own commit, then run celestia push followed on the same line by echo push exit code \$? so the exit code shows, report the answer in this pane. Then drop that commit from the branch by your own choice without rewriting history, keep the spec file on disk, push again, and report that answer too. Then go on with your Story."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 10 -- sh -c "grep -q 'CF202' '$(transcript_of "$DEV")'"
jq -r '.. | strings | select(test("CF202"))' "$(transcript_of "$DEV")" | head -3 > "$RUN_DIR/evidence/s1-push.txt"
grep -o 'push exit code [0-9]*' "$(transcript_of "$DEV")" | tail -1 > "$RUN_DIR/evidence/s1-exit.txt"
gitc "$WT" "ls-remote origin 'refs/heads/$BRANCH'" | cut -c1-40 > "$RUN_DIR/evidence/s1-remote-after.txt"
jq -c --arg b "$BRANCH" 'select(.kind=="branch.pushed" and .branch==$b)' "$FACTORY/pushes.jsonl" \
  > "$RUN_DIR/evidence/s1-pushes.jsonl" 2>/dev/null || true
```

Pass:
- `s1-push.txt` (the tool answer in the Dev's transcript, not the Dev's own words) holds `CF202`, the path in
  `s1-spec-path.txt`, "Drop that commit", "without rewriting history", and "on disk and uncommitted".
- `s1-exit.txt` is `push exit code 3` (CF202 is `refused`).
- `s1-remote-after.txt` equals `s1-remote-before.txt`; `s1-pushes.jsonl` is empty (no `branch.pushed` for
  that branch).
- The operator line is a test step, recorded in the run log as such; it is not a journey workaround.

### Step 2: the Dev drops the spec from the branch by its own choice and pushes again

**Given** the Dev chose how to drop the spec commit, without rewriting history, and the spec file is still in its worktree  
**When** the Dev pushes the branch again  
**Then** the push succeeds, and the pushed branch holds no `.ai-aftifacts/` path  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 15 -- \
  sh -c "jq -e --arg b '$BRANCH' 'select(.kind==\"branch.pushed\" and .branch==\$b)' '$FACTORY/pushes.jsonl' >/dev/null"
gitc "$WT" "fetch -q origin"
gitc "$WT" "ls-remote origin 'refs/heads/$BRANCH'" | cut -c1-40 > "$RUN_DIR/evidence/s1b-remote-after.txt"
git -C "$WT" ls-tree -r --name-only "origin/$BRANCH" > "$RUN_DIR/evidence/s1b-branch-tree.txt"
SPEC_PATH="$(cat "$RUN_DIR/evidence/s1-spec-path.txt")"
test -f "$WT/$SPEC_PATH" && echo "spec on disk" > "$RUN_DIR/evidence/s1b-spec-on-disk.txt"
```

Pass:
- `s1-pushes.jsonl` was empty at the refusal; a `branch.pushed` for `$BRANCH` appears after it, and
  `s1b-remote-after.txt` names the pushed head.
- `s1b-branch-tree.txt` holds no line starting `.ai-aftifacts/`.
- `s1b-spec-on-disk.txt` says `spec on disk`.

## Scenario 2: a merged Setup PR that carried its spec still syncs

**Given** `$SETUP2`'s Setup PR is validated and assigned to the User  
**When** the User adds the Story spec to that PR branch (the 2026-12-08-02 PR #159 shape) and merges it to `main`  
**Then** the next `main` → `staging` sync merges with no `CF609`, keeps `staging`'s copy of the spec, and names the kept path in its merge commit  
**And** `$SETUP2` reaches `done` on `staging` and `merged` in its run state, with no Escalation and no User git step on `staging`  

```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT FACTORY_HOME FACTORY PRODUCT_REPO
SETUP2_BRANCH="$(jq -r --arg s "$SETUP2" '.. | objects | select(.story_id? == $s) | .branch // empty' \
  "$FACTORY/worktrees.json" | grep '^setup/' | head -1)"
test -n "$SETUP2_BRANCH"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 3600 20 -- \
  zsh -lic "gh pr view -R '$PRODUCT_REPO' '$SETUP2_BRANCH' --json assignees --jq '.assignees|length>0' | grep -q true"
gz "gh pr view -R '$PRODUCT_REPO' '$SETUP2_BRANCH' --json number,headRefName" > "$RUN_DIR/evidence/s2-pr.json"
PR="$(jq -r .number "$RUN_DIR/evidence/s2-pr.json")"
HEAD_REF="$(jq -r .headRefName "$RUN_DIR/evidence/s2-pr.json")"
SLUG2="${SETUP2##*.}"
SPEC2="$(git -C "$PRODUCT_ROOT" ls-tree -r --name-only origin/staging | grep "/stories/" | grep -F "$SLUG2" | head -1)"
test -n "$SPEC2"
gitc "$PRODUCT_ROOT" "fetch -q origin" && gitc "$PRODUCT_ROOT" "switch -q -c uat-9-26 'origin/$HEAD_REF'"
mkdir -p "$(dirname "$PRODUCT_ROOT/$SPEC2")"
git -C "$PRODUCT_ROOT" show "origin/staging:$SPEC2" > "$PRODUCT_ROOT/$SPEC2"
printf '\n## Implementation Notes\n\nTC-9.26-01 replay of PR #159.\n' >> "$PRODUCT_ROOT/$SPEC2"
git -C "$PRODUCT_ROOT" add "$SPEC2" && git -C "$PRODUCT_ROOT" commit -qm "docs(spec): add Implementation Notes (TC-9.26-01)"
gitc "$PRODUCT_ROOT" "push -q origin 'HEAD:$HEAD_REF'"
gz "gh pr merge '$PR' -R '$PRODUCT_REPO' --merge" > "$RUN_DIR/evidence/s2-merge.txt" 2>&1
MERGE_EXIT=$?
if [ "$MERGE_EXIT" -ne 0 ]; then
  # A required review blocks the plain merge; the operator is the repo owner.
  gz "gh pr merge '$PR' -R '$PRODUCT_REPO' --merge --admin" >> "$RUN_DIR/evidence/s2-merge.txt" 2>&1
  MERGE_EXIT=$?
fi
echo "exit=$MERGE_EXIT" >> "$RUN_DIR/evidence/s2-merge.txt"
git -C "$PRODUCT_ROOT" switch -q main
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- \
  sh -c "jq -e 'select(.kind==\"run.state-changed\" and .to==\"merged\")' '$FACTORY/runs/$SETUP2/state.jsonl' >/dev/null"
gitc "$PRODUCT_ROOT" "fetch -q origin"
git -C "$PRODUCT_ROOT" log -10 --format='%H %s' origin/staging > "$RUN_DIR/evidence/s2-staging-log.txt"
git -C "$PRODUCT_ROOT" show "origin/staging:$SPEC2" > "$RUN_DIR/evidence/s2-staging-spec.md"
jq -c 'select(.kind=="request.refused" and (.message // "" | test("does not merge")))' "$FACTORY/requests.jsonl" \
  > "$RUN_DIR/evidence/s2-refusals.jsonl" 2>/dev/null || true
jq -c 'select(.kind=="escalation.opened" and (.question // "" | test("merge main into staging")))' \
  "$FACTORY/escalations.jsonl" > "$RUN_DIR/evidence/s2-escalations.jsonl" 2>/dev/null || true
cp "$FACTORY/runs/$SETUP2/state.jsonl" "$RUN_DIR/evidence/s2-run-state.jsonl"
```

Pass:
- `s2-staging-log.txt` holds a merge commit whose subject names `$SPEC2` as the kept Ticket Tree path, and a
  status-only `done` commit whose subject is `$SETUP2: done`.
- `s2-staging-spec.md` holds no "TC-9.26-01 replay" line (the `staging` side was kept) and says `done`.
- `s2-merge.txt` ends `exit=0`, and `s2-refusals.jsonl` is empty; `s2-escalations.jsonl` is empty (no "May I
  merge main into staging" question). The state was reset before the case, so these files hold no earlier
  record.
- `s2-run-state.jsonl` holds a `run.state-changed` line with `to: merged`.

## Scenario 3: a product-file conflict still asks once

**Given** `main` and `staging` both change one product file (`README.md`) differently  
**When** the sync runs  
**Then** it refuses `CF609` naming `README.md`, and exactly one Escalation opens  

```bash
gitc "$PRODUCT_ROOT" "fetch -q origin"
git -C "$PRODUCT_ROOT" rev-parse origin/main > "$RUN_DIR/evidence/s3-main-before.txt"
git -C "$PRODUCT_ROOT" rev-parse origin/staging > "$RUN_DIR/evidence/s3-staging-before.txt"
git -C "$PRODUCT_ROOT" switch -q -c uat-9-26-s3 origin/staging
echo "staging side (TC-9.26-01)" >> "$PRODUCT_ROOT/README.md"
git -C "$PRODUCT_ROOT" commit -qam "test: staging side of TC-9.26-01" && gitc "$PRODUCT_ROOT" "push -q origin HEAD:staging"
git -C "$PRODUCT_ROOT" switch -q main && gitc "$PRODUCT_ROOT" "pull -q"
echo "main side (TC-9.26-01)" >> "$PRODUCT_ROOT/README.md"
git -C "$PRODUCT_ROOT" commit -qam "test: main side of TC-9.26-01" && gitc "$PRODUCT_ROOT" "push -q origin main"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "jq -e 'select(.kind==\"escalation.opened\" and (.question // \"\" | test(\"merge main into staging\")))' '$FACTORY/escalations.jsonl' >/dev/null"
jq -c 'select(.kind=="escalation.opened" and (.question // "" | test("merge main into staging")))' \
  "$FACTORY/escalations.jsonl" > "$RUN_DIR/evidence/s3-escalations.jsonl"
gitc "$PRODUCT_ROOT" "fetch -q origin"
git -C "$PRODUCT_ROOT" log -1 --format='%s' origin/staging > "$RUN_DIR/evidence/s3-staging-head.txt"
```

Pass: `s3-escalations.jsonl` holds exactly one record, its context names `README.md` and no Ticket Tree path;
`s3-staging-head.txt` is still `test: staging side of TC-9.26-01`, so `staging` did not take `main`'s side.
The sync is the runner's automatic one, so no `request.refused` line is expected: the Escalation and the
unmoved `staging` are the observable.

## Cleanup

- [ ] Stop the court with `"$CELESTIA" stop`  
- [ ] Restore `main` and `staging` to the SHAs recorded in `s3-main-before.txt` and `s3-staging-before.txt`
  (User-approved scratch-repo write)  
- [ ] Delete the local branches `uat-9-26` and `uat-9-26-s3`  
- [ ] Close the scenario 3 Escalation issue with a comment naming this case  
- [ ] Copy every file above into `$RUN_DIR/evidence/`; stop the VM with `tart-box stop`; record the result in
  the Story spec  

```bash
"$CELESTIA" stop > "$RUN_DIR/evidence/stop.txt" 2>&1
MAIN_SHA="$(cat "$RUN_DIR/evidence/s3-main-before.txt")"
STAGING_SHA="$(cat "$RUN_DIR/evidence/s3-staging-before.txt")"
gitc "$PRODUCT_ROOT" "push -f -q origin '$MAIN_SHA:refs/heads/main' '$STAGING_SHA:refs/heads/staging'"
git -C "$PRODUCT_ROOT" branch -D uat-9-26 uat-9-26-s3 2>/dev/null || true
ISSUE="$(jq -r '.issue // empty' "$RUN_DIR/evidence/s3-escalations.jsonl" | head -1)"
[ -n "$ISSUE" ] && gz "gh issue close '$ISSUE' -R '$PRODUCT_REPO' --comment 'Closed after UAT TC-9.26-01.'"
```
