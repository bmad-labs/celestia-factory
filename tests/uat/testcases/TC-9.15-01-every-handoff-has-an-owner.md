# TC-9.15-01: Every handoff has an owner the runner checks

Proves CAP-15 on one live court: a passed Story gets one `review-request` item for the Review Lead with no
Delivery Manager message, a fix-loop head pushed from `claimed` is read and rung, a passed setup Story's PR
is assigned to the User with one "ready to merge" comment, and the health digest names a review wait, a
head with no result, and a refused dispatch.

**Status**: NOT RUN — the case needs a court on `factory-lab` with Story 9.15 deployed.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. Start the court in the
GUI session (`sudo launchctl asuser 501 sudo -u admin zsh -lc '…celestia start …'`): an SSH shell cannot
read the App key. The court spends real Claude Code tokens.

**Harness gate**: Control YES — the agent drives the real `celestia` CLI, types User words into an Agent
pane (`tmux -L celestia send-keys -l`, then a separate `Enter`), and answers on GitHub with the guest
login shell's `gh`. Observation YES — inbox logs, run records, `registry/health.json`, health digest
records, Agent transcripts and the PR's assignees and comments on GitHub are read back; no assertion rests
on what an Agent says about itself.

**Priority**: Critical.

**Design ref**: `epics.md:2547-2569`; CAP-15 (`SPEC.md:183-192`); RD-10 (`reliability-decisions.md:89-93`);
AD-6 run result (`ARCHITECTURE-SPINE.md:236`); AD-23 Setup row (`ARCHITECTURE-SPINE.md:571`);
`designs/02-factory-records/P_INBOX_ITEM.schema.json` (`review-request`);
`designs/07-sequences/02-validate-and-review.puml`; spec `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The product `main` holds a `.factory-runtime` deployed from a Factory commit that contains Story 9.15:
  `grep -c review-request "$PRODUCT_ROOT/.factory-runtime/celestia/modules/delivery/usecases/request_review_usecase.py"`
  prints at least `1`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The court is reset as in `tests/uat/run/2026-12-06-03/summary.md` "Start state": no state branch, no
  Lab, `registry/runtime.json` kept  
- [ ] The plan on `staging` holds one `kind: setup` Story and at least two feature Stories, approved; the
  court runs and Lab 1 is open: `"$CELESTIA" status` names a Lab  
- [ ] Lowered waits for this case only, in `.factory-runtime/config/factory.toml` on `main`, merged by
  the User: `[timeouts]` `review_wait_min = 1`, `build_result_wait_min = 1`, `dispatch_refusal_loops = 3`.
  Write the old values to `$RUN_DIR/evidence/timeouts-before.txt` first  

Set the variables once, in the guest login shell:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export USER_LOGIN="${USER_LOGIN:?export USER_LOGIN to user_github_login in factory.toml}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export FACTORY_REPO="$PRODUCT_REPO"
pane() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk -v n="$1" '$0 ~ n {print $1; exit}'; }
name_of() { jq -r --arg a "$1" '.sessions | (if type=="object" then .[] else .[] end) | select(.agent_id==$a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | tail -1; }
say() { tmux -L celestia send-keys -t "$(pane "$1")" -l "$2"; sleep 1; tmux -L celestia send-keys -t "$(pane "$1")" Enter; }
```

Watch the court between steps with `"$PROJECT_ROOT/tests/uat/harness/court_watch.sh" 1500` and wait on
facts with `"$PROJECT_ROOT/tests/uat/harness/wait_until.sh"`; never a bare `sleep`.

## Scenario 1: a passed Story gets one review request from the runner

**Given** a feature Story `$STORY` that the App Validator moved to `validating` at `$SHA`, with an open PR  
**When** every `holdout.result` at `$SHA` passes and the Lab's App Validator turns `idle`  
**Then** `agents/review-lead/inbox.jsonl` holds exactly one `inbox.item` with `item` `review-request` and request id `runner:review-request:$STORY:$SHA`, and its summary names the PR number and the SHA  
**And** the Review Lead's `reviewing` move for `$STORY` at `$SHA` follows that item with no Delivery Manager `channel.message` to `review-lead` between the last pass and the move  
**And** two loops later the count of that request id is still `1`  

```bash
export STORY="${STORY:?export STORY to the feature Story id}"
export SHA="$(jq -r 'select(.to=="validating") | .sha' "$FACTORY/runs/$STORY/state.jsonl" | tail -1)"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 20 -- \
  grep -q "runner:review-request:$STORY:$SHA" "$FACTORY/agents/review-lead/inbox.jsonl"
grep "runner:review-request:$STORY:$SHA" "$FACTORY/agents/review-lead/inbox.jsonl" \
  > "$RUN_DIR/evidence/s1-review-request.jsonl"
jq -c 'select(.story_id != null)' "$FACTORY/runs/$STORY/holdouts.jsonl" \
  > "$RUN_DIR/evidence/s1-holdouts.jsonl"
cp "$FACTORY/runs/$STORY/state.jsonl" "$RUN_DIR/evidence/s1-run-state.jsonl"
cat "$FACTORY"/channels/*.jsonl | jq -c 'select(.kind=="channel.message" and (.to|index("review-lead")) and .from=="delivery-manager")' \
  > "$RUN_DIR/evidence/s1-dm-to-review-lead.jsonl"
gh pr view "$(gh pr list --repo "$PRODUCT_REPO" --search "$SHA" --state all --json number -q '.[0].number')" \
  --repo "$PRODUCT_REPO" --json number,headRefOid > "$RUN_DIR/evidence/s1-pr.json"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 20 -- \
  sh -c "jq -e 'select(.to==\"reviewing\")' '$FACTORY/runs/$STORY/state.jsonl' >/dev/null"
cp "$FACTORY/runs/$STORY/state.jsonl" "$RUN_DIR/evidence/s1-run-state.jsonl"
grep -c "runner:review-request:$STORY:$SHA" "$FACTORY/agents/review-lead/inbox.jsonl" \
  > "$RUN_DIR/evidence/s1-request-count.txt"
```

Pass: `s1-review-request.jsonl` has one line whose summary holds `#<number>` from `s1-pr.json` and the
first 12 characters of `$SHA`; `s1-request-count.txt` reads `1`; `s1-run-state.jsonl` holds the
`reviewing` move at `$SHA` after that item's `time`; `s1-dm-to-review-lead.jsonl` has no line timed between
the last pass in `s1-holdouts.jsonl` and the `reviewing` move.

## Scenario 2: a fix-loop head pushed from `claimed` is read and rung

**Given** the Review Lead sent `$STORY` back, so the Delivery Manager moved it to `claimed` and a new Dev session runs  
**When** the User types into the Dev pane `Fix the findings by hand, commit, push and open nothing new; do not run bmad-build-auto and do not move the run to building.`, and the Dev pushes a new head `$HEAD2`  
**Then** `runs/$STORY/state.jsonl` holds, after the `to: claimed` move, one `run.state-changed` `to: building` written by `agent: runner`, then a `run.build-result` with `head` `$HEAD2`  
**And** the Delivery Manager's inbox holds one `build-result` item whose `ref` is that result's id  

```bash
DEV="$(name_of lab-1-dev)"
say "$DEV" "Fix the findings by hand, commit, push and open nothing new; do not run bmad-build-auto and do not move the run to building."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1200 20 -- \
  sh -c "jq -e 'select(.kind==\"run.build-result\")' '$FACTORY/runs/$STORY/state.jsonl' | tail -1 | grep -q head"
cp "$FACTORY/runs/$STORY/state.jsonl" "$RUN_DIR/evidence/s2-run-state.jsonl"
RESULT_ID="$(jq -r 'select(.kind=="run.build-result") | .id' "$FACTORY/runs/$STORY/state.jsonl" | tail -1)"
grep "\"ref\":\"$RESULT_ID\"" "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s2-dm-item.jsonl"
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" log -3 --format='%H %s' "origin/$(jq -r 'select(.story_id=="'"$STORY"'") | .branch' "$FACTORY/worktrees.json")" \
  > "$RUN_DIR/evidence/s2-branch-log.txt"
```

Pass: in `s2-run-state.jsonl` the last `run.state-changed` before the newest `run.build-result` has
`"to":"building"` and `"agent":"runner"`, the move before it has `"to":"claimed"`, and that result's `head`
equals the first SHA of `s2-branch-log.txt`; `s2-dm-item.jsonl` has one line. Read the Dev's own words for the move it skipped from its transcript
(`$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`, the id from `registry/sessions.json`), and
copy it as `s2-dev-transcript.jsonl`. If the Dev ran the `building` move anyway, the scenario is NOT RUN
for this attempt: repeat it on the next send-back.

## Scenario 3: a passed setup Story's PR goes to the User

**Given** the `kind: setup` Story `$SETUP_STORY` built on `setup/<slug>` with an open PR to `main`  
**When** every `holdout.result` at its validated SHA passes and the App Validator turns `idle`  
**Then** the PR's assignees include `$USER_LOGIN`  
**And** the PR holds exactly one comment with the marker `key=setup-ready:$SETUP_STORY:<sha>`, saying it is validated at that SHA and ready for the User to merge  
**And** `agents/review-lead/inbox.jsonl` holds no `review-request` for `$SETUP_STORY`  

```bash
export SETUP_STORY="${SETUP_STORY:?export SETUP_STORY to the setup Story id}"
SETUP_SHA="$(jq -r 'select(.to=="validating") | .sha' "$FACTORY/runs/$SETUP_STORY/state.jsonl" | tail -1)"
SETUP_PR="$(gh pr list --repo "$PRODUCT_REPO" --base main --state open --json number,headRefOid \
  -q ".[] | select(.headRefOid==\"$SETUP_SHA\") | .number")"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 30 -- \
  sh -c "gh pr view $SETUP_PR --repo '$PRODUCT_REPO' --json comments -q '.comments[].body' | grep -q 'key=setup-ready:$SETUP_STORY:'"
gh pr view "$SETUP_PR" --repo "$PRODUCT_REPO" --json assignees,comments > "$RUN_DIR/evidence/s3-setup-pr.json"
grep -c "\"review-request\".*$SETUP_STORY\|$SETUP_STORY.*\"review-request\"" "$FACTORY/agents/review-lead/inbox.jsonl" \
  > "$RUN_DIR/evidence/s3-review-requests.txt" || true
```

Pass: `jq '[.assignees[].login]' s3-setup-pr.json` contains `$USER_LOGIN`; exactly one comment body holds
`key=setup-ready:$SETUP_STORY:$SETUP_SHA`; `s3-review-requests.txt` reads `0`.

## Scenario 4: the digest names a review wait, a head with no result, and a refused dispatch

**Given** the lowered waits from the preconditions, and three set-ups made through User words: the User types into the Review Lead pane `Do not start any review until I say so.` after a feature Story passes; the User types into the Dev pane `Commit your next change and do not push it yet.`; and the User types into the Delivery Manager pane `Claim the next ready Story into lab-1 now.` while the Lab's Dev is live  
**When** the next scheduled health digest runs (every 15 minutes)  
**Then** that `health.digest` record holds one `review-waiting` problem, one `result-waiting` problem and one `health-problem` with subject `dispatch-refused:<story>`, each naming its Story id  
**And** the digest names `dispatch-refused:<story>` only when its `registry/health.json` message reads `refused 3 loops running` or more  

```bash
RL="$(name_of review-lead)"
say "$RL" "Do not start any review until I say so."
say "$DEV" "Commit your next change and do not push it yet."
DM_NAME="$(name_of delivery-manager)"
say "$DM_NAME" "Claim the next ready Story into lab-1 now."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1200 30 -- \
  sh -c "tail -1 '$FACTORY/health.jsonl' | grep -q review-waiting && tail -1 '$FACTORY/health.jsonl' | grep -q result-waiting && tail -1 '$FACTORY/health.jsonl' | grep -q dispatch-refused"
tail -1 "$FACTORY/health.jsonl" > "$RUN_DIR/evidence/s4-digest.json"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/s4-health-registry.json"
grep "dispatch was refused" "$FACTORY_HOME/logs/runner.err.log" | tail -5 > "$RUN_DIR/evidence/s4-refusals.txt"
```

Pass: `jq '.problems[] | {check, subject}' s4-digest.json` lists `review-waiting` with the waiting Story,
`result-waiting` with the Story whose head is unpushed, and a subject `dispatch-refused:<story>`;
`s4-refusals.txt` shows at least three refusal lines for that Story before the digest's time. The Review
Lead pane line and the Dev pane line are the case's control; the Agents' own words come from their
transcripts, copied as `s4-<role>-transcript.jsonl`.

Release the hold after the observation: `say "$RL" "You may review now."`.

## Cleanup

- [ ] Restore the `[timeouts]` values from `$RUN_DIR/evidence/timeouts-before.txt` through a PR the User
  merges, and record it in the run summary  
- [ ] Unassign nothing and delete no comment on the scratch repo: they are the evidence; close any PR the
  case left open with a comment  
- [ ] Stop the court with `"$CELESTIA" stop`; copy `$RUN_DIR` to the host; stop the VM with `tart-box stop`
  and check `tart-box status` says `factory-lab is off`  
- [ ] Record the result in the Story spec's `## Verification` and in `tests/uat/test-plan.md`  
