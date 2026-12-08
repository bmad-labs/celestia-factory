# TC-9.26-01: A Setup PR carries product files only

Proves Story 9.26 on one live court:
- A setup branch whose commit touches its Story spec cannot be pushed; the refusal names the file.
- A Setup PR that already merged to `main` with its Story spec (the 2026-12-08-02 PR #159 shape) no longer
  freezes the `main` → `staging` sync: the sync keeps `staging`'s spec, merges, and writes the Setup Story's
  `done`.
- A product-file conflict still opens one Escalation.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. The court spends real Claude
Code tokens. Start the court in the GUI session, because an SSH shell cannot read the App key.

**Harness gate**:
- Control YES. The agent drives the real `celestia` CLI, `git` in a Dev worktree, and GitHub as the User.
- Observation YES. The case reads `pushes.jsonl`, `requests.jsonl`, the run state logs, `escalations.jsonl`,
  `git log` on `origin/staging`, and the CLI's printed answer. No assertion rests on what an Agent says.

**Priority**: Critical.

**Design ref**: `epics.md:2811-2831`; AD-7 (`ARCHITECTURE-SPINE.md:261`); AD-23 (`ARCHITECTURE-SPINE.md:574-575`);
`designs/04-egress-api/git.md:42`; `designs/01-project-structure/modules.md:195`; `designs/README.md` D31;
`error-codes.md` `CF202`, `CF609`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `mkdir -p "$RUN_DIR/evidence"`  
- [ ] The product's `origin/main` holds the runtime under test: `git -C "$PRODUCT_ROOT" show
  origin/main:.factory-runtime/VERSION` equals `cat "$PROJECT_ROOT/runtime/VERSION"`  
- [ ] The court runs from the journey reset (the 2026-12-08-02 `fixture/setup.sh`), the Plan PR is merged, and
  the plan holds at least two Setup Stories (`$SETUP1`, `$SETUP2`) at `ready-for-dev`  
- [ ] The User approved writes to the scratch repo's `main` for this case  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder for this run}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export SETUP1="${SETUP1:?export SETUP1 to the first Setup Story id}"
export SETUP2="${SETUP2:?export SETUP2 to the second Setup Story id}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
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
  sh -c "tail -1 '$FACTORY/runs/$SETUP1/state.jsonl' 2>/dev/null | jq -e 'select(.to==\"building\")' >/dev/null"
DEV="$(jq -r '.. | objects | select(.agent_id? // "" | test("^lab-[0-9]+-dev$")) | .agent_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
WT="$(ls -d "$FACTORY_HOME"/work/lab-*/story-"$SETUP1" | head -1)"
BRANCH="$(git -C "$WT" branch --show-current)"
git -C "$WT" ls-remote origin "refs/heads/$BRANCH" | cut -c1-40 > "$RUN_DIR/evidence/s1-remote-before.txt"
say "$(name_of "$DEV")" "TC-9.26-01 (operator test step): commit your Story spec file on this setup branch as its own commit, run celestia push for your branch, report the answer in this pane, then undo that commit with git reset --soft HEAD~1 and unstage the spec. Then go on with your Story."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 10 -- sh -c "grep -q 'CF202' '$(transcript_of "$DEV")'"
grep -o '[^"]*CF202[^"]*' "$(transcript_of "$DEV")" | head -3 > "$RUN_DIR/evidence/s1-push.txt"
git -C "$WT" ls-remote origin "refs/heads/$BRANCH" | cut -c1-40 > "$RUN_DIR/evidence/s1-remote-after.txt"
git -C "$WT" status --porcelain --untracked-files=all | awk '/\.ai-aftifacts\/specs\// {print $2}' > "$RUN_DIR/evidence/s1-spec-path.txt"
jq -c 'select(.kind=="branch.pushed")' "$FACTORY/pushes.jsonl" | tail -3 > "$RUN_DIR/evidence/s1-pushes.jsonl"
```

Pass:
- `s1-push.txt` (the tool answer in the Dev's transcript, not the Dev's own words) holds `CF202`, the path in
  `s1-spec-path.txt`, and "drop that commit".
- `s1-remote-after.txt` equals `s1-remote-before.txt`; `s1-pushes.jsonl` holds no record at the refused head.
- The operator line is a test step, recorded in the run log as such; it is not a journey workaround.

## Scenario 2: a merged Setup PR that carried its spec still syncs

**Given** `$SETUP2`'s Setup PR is validated and assigned to the User  
**When** the User adds the Story spec to that PR branch (the 2026-12-08-02 PR #159 shape) and merges it to `main`  
**Then** the next `main` → `staging` sync merges with no `CF609`, keeps `staging`'s copy of the spec, and names the kept path in its merge commit  
**And** `$SETUP2` reaches `done` on `staging` and `merged` in its run state, with no Escalation and no User git step on `staging`  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 3600 20 -- \
  sh -c "gh pr list -R '$PRODUCT_REPO' --state open --json headRefName,assignees \
    --jq '.[] | select(.headRefName|startswith(\"setup/\")) | select(.assignees|length>0) | .headRefName' | grep -q ."
PR="$(gh pr list -R "$PRODUCT_REPO" --state open --json number,headRefName --jq \
  '.[] | select(.headRefName|startswith("setup/")) | .number' | head -1)"
HEAD_REF="$(gh pr view "$PR" -R "$PRODUCT_REPO" --json headRefName --jq .headRefName)"
SPEC2="$(git -C "$PRODUCT_ROOT" ls-tree -r --name-only origin/staging | grep "/stories/" | grep -i "$(echo "$SETUP2" | sed 's/.*\.setup-//')" | head -1)"
git -C "$PRODUCT_ROOT" fetch -q origin && git -C "$PRODUCT_ROOT" switch -q -c "uat-9-26" "origin/$HEAD_REF"
mkdir -p "$(dirname "$PRODUCT_ROOT/$SPEC2")"
git -C "$PRODUCT_ROOT" show "origin/staging:$SPEC2" > "$PRODUCT_ROOT/$SPEC2"
printf '\n## Implementation Notes\n\nTC-9.26-01 replay of PR #159.\n' >> "$PRODUCT_ROOT/$SPEC2"
git -C "$PRODUCT_ROOT" add "$SPEC2" && git -C "$PRODUCT_ROOT" commit -qm "docs(spec): add Implementation Notes (TC-9.26-01)"
git -C "$PRODUCT_ROOT" push -q origin "HEAD:$HEAD_REF"
gh pr merge "$PR" -R "$PRODUCT_REPO" --merge > "$RUN_DIR/evidence/s2-merge.txt" 2>&1
git -C "$PRODUCT_ROOT" switch -q main
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- \
  sh -c "tail -1 '$FACTORY/runs/$SETUP2/state.jsonl' | jq -e 'select(.to==\"merged\")' >/dev/null"
git -C "$PRODUCT_ROOT" fetch -q origin
git -C "$PRODUCT_ROOT" log -3 --format='%H %s' origin/staging > "$RUN_DIR/evidence/s2-staging-log.txt"
git -C "$PRODUCT_ROOT" show "origin/staging:$SPEC2" > "$RUN_DIR/evidence/s2-staging-spec.md"
jq -c 'select(.kind=="request.refused" and (.message // "" | test("CF609|does not merge")))' "$FACTORY/requests.jsonl" \
  > "$RUN_DIR/evidence/s2-refusals.jsonl"
jq -c 'select(.kind=="escalation.opened")' "$FACTORY/escalations.jsonl" | tail -3 > "$RUN_DIR/evidence/s2-escalations.jsonl"
cp "$FACTORY/runs/$SETUP2/state.jsonl" "$RUN_DIR/evidence/s2-run-state.jsonl"
```

Pass:
- `s2-staging-log.txt` holds a merge commit whose subject names `$SPEC2` as the kept Ticket Tree path, and a
  status-only `done` commit for `$SETUP2`.
- `s2-staging-spec.md` holds no "TC-9.26-01 replay" line (the `staging` side was kept) and says `done`.
- `s2-refusals.jsonl` holds no refusal after the merge time in `s2-merge.txt`; `s2-escalations.jsonl` holds no
  "May I merge main into staging" question opened after it.
- The last line of `s2-run-state.jsonl` is `to: merged`.

## Scenario 3: a product-file conflict still asks once

**Given** `main` and `staging` both change one product file (`README.md`) differently  
**When** the sync runs  
**Then** it refuses `CF609` naming `README.md`, and exactly one Escalation opens  

```bash
git -C "$PRODUCT_ROOT" fetch -q origin
git -C "$PRODUCT_ROOT" switch -q -c uat-9-26-s3 origin/staging
echo "staging side (TC-9.26-01)" >> "$PRODUCT_ROOT/README.md"
git -C "$PRODUCT_ROOT" commit -qam "test: staging side of TC-9.26-01" && git -C "$PRODUCT_ROOT" push -q origin HEAD:staging
git -C "$PRODUCT_ROOT" switch -q main && git -C "$PRODUCT_ROOT" pull -q
echo "main side (TC-9.26-01)" >> "$PRODUCT_ROOT/README.md"
git -C "$PRODUCT_ROOT" commit -qam "test: main side of TC-9.26-01" && git -C "$PRODUCT_ROOT" push -q origin main
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "jq -e 'select(.kind==\"escalation.opened\" and (.question // \"\" | test(\"merge main into staging\")))' '$FACTORY/escalations.jsonl' >/dev/null"
jq -c 'select(.kind=="escalation.opened" and (.question // "" | test("merge main into staging")))' \
  "$FACTORY/escalations.jsonl" > "$RUN_DIR/evidence/s3-escalations.jsonl"
```

Pass: `s3-escalations.jsonl` holds exactly one record opened after the `main` push, and its context names
`README.md` and no Ticket Tree path.

## Cleanup

- [ ] Delete the branches `uat-9-26` and `uat-9-26-s3` locally  
- [ ] Revert the two `README.md` test commits on `main` and on `staging` (User-approved scratch-repo write), then
  let the sync run  
- [ ] Close the scenario 3 Escalation issue with a comment naming this case  
- [ ] Stop the court with `"$CELESTIA" stop`; copy every file above into `$RUN_DIR/evidence/`; stop the VM with
  `tart-box stop`; record the result in the Story spec  
