# Build report — Story 9.4

- Story: 9.4 "A setup Story reaches `main`" (CAP-4; AD-23, AD-7, AD-6; J13, J14, J10, J1).
- Branch: `feat/9-4-setup-story-reaches-main`, from `main` at `48d90174`.
- Plan: `.ai-aftifacts/implementation-artifacts/plan-9-4.md`.
- Story record: `.ai-aftifacts/implementation-artifacts/spec-9-4-a-setup-story-reaches-main.md`.
- Commit: one Conventional Commit on the branch. Its subject is `feat(9-4): send a setup Story to main`;
  run `git log -1 --format=%H` for the full SHA.
- No `Co-Authored-By` trailer.

## Delivered

| Area | Change |
| --- | --- |
| Dispatch | `kind: setup` → `setup/<slug>` from the fetched `origin/main`; `worktrees.json` says `kind: setup`; feature/fix unchanged |
| Claim | a setup Story's `claimed` record carries `origin/main` |
| Ownership | push and `pr open` accept exactly the one `setup/<slug>` recorded for a `kind: setup` worktree |
| Build result | the PR proof accepts the worktree's own `setup/` branch (closes Story 9.3's T16) |
| Sync | a merged Setup Story gets one status-only `done` (spec + sprint line) before the single push; a refusal opens one `decision` Escalation naming the paths |
| Request | `agent.request` accepts `sync-staging`, runs the sync and answers `request.done` |
| Contracts | clause 19 (`worktrees.json` `setup` kind) and clause 20 (`origin/main` claim SHA) were already on `main` in `4ada677b`; the code now matches them |

## Tests

New and changed tests:

- `modules/delivery/usecases/test_dispatch_story_usecase.py` — setup branch/base/kind, second dispatch.
- `modules/story/usecases/test_set_run_state_usecase.py` — setup claim records `origin/main`.
- `shared/domain/rules/test_github_writes.py`, `modules/github_writes/usecases/test_push_own_branch_usecase.py` — recorded setup branch only.
- `modules/github_writes/usecases/test_open_pr_usecase.py` — setup PR base `main` on a recorded setup branch.
- `shared/domain/rules/test_protected_path.py` — setup branch allows config/workflows, refuses a Ticket Tree file.
- `modules/delivery/usecases/test_read_build_result_usecase.py` — setup branch PR proof.
- `modules/delivery/commands/handlers/test_sync_staging_handler.py` — `done` written/not written, one Escalation per heads.
- `modules/delivery/usecases/test_execute_request_usecase.py` — setup PR with `sprint-status.yaml` grades bronze; `sync-staging` retry.
- `apps/test_runner_app.py`, `test_reconcile_runs_usecase.py` — `CF611` seam adapted (every catalog action is now built).

**Red before the fix** (first failing test, pasted from the run before the dispatch change):

```text
FAILED runtime/celestia/modules/delivery/usecases/test_dispatch_story_usecase.py::test_should_create_a_setup_worktree_from_main_and_record_kind_setup_when_the_story_kind_is_setup
E       AssertionError: assert {'story_id': ...nt-per-story'} == {'story_id': ...nt-per-story'}
E         Differing items:
E         {'branch': 'story/4-3-dispatch-a-fresh-dev-agent-per-story'} != {'branch': 'setup/dispatch-a-fresh-dev-agent-per-story'}
```

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6216 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## UAT

`TC-9.4-01` (`tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md`) is **NOT RUN**. It needs a
court on `factory-lab`, a real Dev turn, and the User's merge of the setup PR. No court was started; no
`tests/uat/run/` folder was touched. Its row is in `tests/uat/test-plan.md`.

## Blockers

None. Not proven: the live court leg (real setup Story, PR to `main`, User merge, next sync's `done`)
and a real GitHub App push of the sync's `done`.

## Fix round 1

All nine triage rows are fixed on top of `52d9c01f`; one Conventional Commit follows.

| Row | Fix | Test |
| --- | --- | --- |
| U1 | The sync reads the whole `main` history instead of the watch cursor, so a refused sync, a hand-merge and `request sync-staging` still find the Setup PR and write `done` with one push. | `test_should_write_the_setup_done_on_the_retry_after_a_refused_sync` |
| U2 | A `setup/` branch refuses every Ticket Tree file, its own spec included; `story_pr_offenders` returns that spec. | `test_should_deny_the_storys_own_spec_when_the_branch_is_a_setup_branch`, `test_should_refuse_the_storys_own_spec_when_a_setup_pr_carries_it` |
| U3 | A grade measures the PR from its own base: `main` for a Setup PR, `staging` otherwise. | `test_should_grade_a_setup_pr_against_main_when_staging_has_diverged` |
| U4 | A sprint file with no line for a quick-flow Setup Story no longer stops the spec `done`. | `test_should_write_a_quick_flow_setup_storys_spec_done_when_sprint_holds_no_line` |
| U5 | Dispatch refuses a second Setup Story with the same title slug (`CF610`, naming both), so `setup/<slug>` stays unique. | `test_should_refuse_a_second_setup_story_when_two_titles_share_one_slug` |
| U6 | A setup worktree is reused by its Story folder, so a title edit never trashes a live worktree. | `test_should_reuse_the_setup_worktree_when_the_title_changed_after_claim` |
| U7 | The `done` commit refuses any changed path outside the spec and `sprint-status.yaml`. | `test_should_refuse_a_done_commit_that_touches_a_third_file` |
| U8 | A `fix` Story keeps `story/<id>-<slug>`; two refusals at different `main` heads open distinct Escalation ids. | `test_should_add_the_story_worktree_from_the_claim_sha_when_a_fix_story_is_claimed`, `test_should_use_a_distinct_escalation_id_when_another_main_head_is_refused` |
| U9 | `branch_is_ours` accepts only the exact recorded `setup/` branch; a failing `commit_subjects` logs and the merge still pushes. | `test_should_accept_only_the_recorded_setup_branch_when_a_setup_branch_is_asked_about`, `test_should_write_no_result_when_a_setup_branch_is_not_the_recorded_one`, `test_should_merge_without_a_done_when_the_main_history_does_not_read` |

**Gates after the fix:** `ruff format --check` 1137 files formatted; `ruff check` passed; `pytest` 6230
passed, 0 failed; `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.

No design, `epics.md`, UAT or harness file changed. `TC-9.4-01` stays NOT RUN.

## Fix round 2

X1–X7 and the test/count parts of X8 are fixed. The `CF610` sentence (clause 22) and the UAT gate text are
not ours to edit; clause 22 lands separately, and the UAT file is excluded by this round's rules.

| Row | Fix | Test |
| --- | --- | --- |
| X1 | A worktree recorded `kind: setup` owns only its recorded `setup/<slug>`; a `story/<id>-` push from it is `CF206`. | `test_should_refuse_a_story_branch_when_a_setup_worktree_is_recorded`, `test_should_refuse_cf206_when_a_setup_worktree_pushes_a_story_branch` |
| X2 | A merged Setup PR is proved by a canonical subject (`<id>:` or `<id> `) in this sync's own commits, or by the recorded branch whose changed content `main` holds; a whole-history old subject never matches. | `test_should_write_the_setup_done_when_the_squash_subject_has_no_colon`, `test_should_write_the_setup_done_when_the_plan_title_changed_after_the_pr`, `test_should_write_no_done_when_an_old_subject_names_the_story_but_its_pr_never_merged` |
| X3 | The duplicate-branch guard reads recorded setup branches by Story id, not current titles. | `test_should_refuse_a_second_setup_story_when_a_recorded_branch_already_names_the_slug` |
| X4 | One guarded `worktrees.json` read per pass; a malformed file logs once and loses no Story or merge. | `test_should_dispatch_a_setup_story_when_worktrees_json_is_malformed`, `test_should_keep_the_pass_when_the_worktrees_record_is_malformed`, `test_should_merge_and_write_done_when_worktrees_json_is_malformed` |
| X5 | A missing or unreadable record on a `setup/` branch is unknown: nothing is written and the read waits. | `test_should_wait_when_a_setup_worktrees_record_is_missing` |
| X6 | The runner's build-result read receives the snapshot store. | `test_should_inject_the_snapshot_store_into_the_build_result_read` |
| X7 | The setup-base test advances `main` with a Ticket Tree file; forcing the `staging` base makes it bronze (checked). | `test_should_grade_a_setup_pr_against_main_when_main_is_ahead_of_staging` |
| X8 | The retry runs through the canonical `request sync-staging` action; one `setup_worktree` helper replaces the duplicate; the counts and test list are corrected. | `test_should_write_the_setup_done_when_the_delivery_manager_requests_sync_staging` |

**Gates after the fix:** `ruff format --check` 1138 files formatted; `ruff check` passed; `pytest` 6241
passed, 0 failed (11 new tests, from 6230); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.

`TC-9.4-01` stays NOT RUN. No design, `epics.md`, UAT or harness file changed.

## Final fix

`main` (with `6d2ae1aa` and clause 22 `c1b09141`) was merged into the branch as `de5987f1`; the one code
conflict was the `CF610` message, updated to the design's exact sentence.

| Row | Fix | Test |
| --- | --- | --- |
| Y1 | A deleted setup branch no longer hides a merged PR: for the commits since the claim's `main` SHA, `GitHubApi.pull_for_commit` finds the PR whose head branch is the Story's, and the `done` is written. | `test_should_write_the_setup_done_when_the_merged_branch_was_deleted` |
| Y2 | The no-colon test drops the `worktrees.json` record, so only the `<id> ` subject path can pass and colon-only reds it. | `test_should_write_the_setup_done_when_the_squash_subject_has_no_colon` |
| Y3 | Clause 22's `CF610` row is in the design file, and the code message matches it (the parity test passes). | `test_should_match_every_row_of_the_design_when_codes_are_listed` |
| Y4 | This record and the Story spec carry the final counts. | — |
| Y5 | A malformed `worktrees` field dispatches; a transient read keeps other entries; a local branch with no record is refused; only an IO fault waits, while a readable absent record still ends `blocked`. | `test_should_dispatch_when_the_worktrees_field_is_malformed`, `test_should_keep_other_entries_when_the_first_worktrees_read_is_transient`, `test_should_refuse_a_setup_story_when_its_branch_exists_with_no_record`, `test_should_write_blocked_when_a_setup_record_never_existed` |

**Gates after the final fix:** `ruff format --check` 1138 files formatted; `ruff check` passed; `pytest`
6247 passed, 0 failed; `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.
