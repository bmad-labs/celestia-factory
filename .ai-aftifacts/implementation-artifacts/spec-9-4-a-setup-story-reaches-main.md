---
id: '9.4'
title: 'A setup Story reaches main'
status: 'in-review'
epic: '9'
review_loop_iteration: 1
baseline_commit: '48d90174'
deferred:
  - summary: 'The sync learns which Setup Stories `main` holds from the squash-commit subject `<story id>: <title>`, the fact `04-egress-api/github.md:74` already fixes for the retrospective match. It reads the whole `main` history, not the watch cursor, so the retry after a refused sync and a hand-merge still finds the PR. It adds one read to `GitApi`, `commit_subjects(base, head)`. No other detector exists in the design: a setup PR carries no Ticket Tree file, so its spec on `staging` names no PR and no merge.'
    owner: 'Architect — `04-egress-api/git.md` may name the `git log` read (detail)'
  - summary: 'Two Setup Stories with one title slug would share `setup/<slug>`; dispatch refuses the second with `CF610` and names both Stories. The branch keeps its AD-7 `setup/<slug>` shape.'
    owner: 'Story 9.4 builder (accepted)'
  - summary: 'A whole-history subject read may name an old Story id once more; the spec `done` check makes the write idempotent, so no second commit is made.'
    owner: 'Story 9.4 builder (accepted)'
  - summary: '`test_runner_app` proves `CF611` by removing `sync-staging` from `BUILT_ACTIONS` for that test, because the catalog now names only built actions; the refusal remains for a later action.'
    owner: 'Story 9.4 builder (accepted test seam)'
  - summary: 'The live court leg is `TC-9.4-01`, NOT RUN: it needs a court on `factory-lab`, a real Dev turn, and the User merging the setup PR on GitHub.'
    owner: 'Story 9.4 case owner — live court run'
---

# 9.4 A setup Story reaches `main`

Source: `epics.md:2298-2322`. Requirements: FR-1; AD-23, AD-7, AD-6. Capability: CAP-4
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:70-79`). Findings J13, J14, J10, J1. Approved
plan: `plan-9-4.md`; contract clauses 19 and 20 landed in `4ada677b`.

As the User,
I want a setup Story built on its own `setup/` branch from `main`,
So that its config and workflow changes reach me as one PR to merge (FR-1, AD-23).

## Story

A `kind: setup` Story is the one Story whose Protected config and workflow files may change. Dispatch
gave it a `story/<id>-<slug>` branch from the claim's `origin/staging` SHA and recorded
`kind: story`, so the branch could not carry `.github/workflows/**` or `.factory-runtime/config/**` on
`main`. The sync also merged `main` into `staging` without writing the merged Setup Story's `done`, and
a refusal opened only the health problem, so no Agent was asked to repair it. `agent.request` answered
`CF611` for `sync-staging`, so the Delivery Manager could not retry it.

The leader fixed four points before code. The worktree record may say `kind: setup` (clause 19). A setup
Story's claim records `origin/main` (clause 20). A refused sync opens a `decision` Escalation; no new
kind is added. A Dev worktree whose record says `kind: setup` may push exactly its one recorded
`setup/<slug>` branch.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a `kind: setup` Story is claimed | dispatch creates `work/lab-<n>/story-<id>/` on `setup/<slug>` from `main` and records `kind: setup` in `worktrees.json` | `epics.md:2306-2308` |
| 2 | that worktree | the Protected Files hook allows `.factory-runtime/config/**` and `.github/workflows/**`, `celestia push` accepts the branch, and `celestia pr open` with `kind: setup` targets `main` | `epics.md:2310-2312` |
| 3 | a setup PR | it carries product files only, no Ticket Tree file, and after the User merges it the runner writes the Story's `done` on `staging` | `epics.md:2314-2316` |
| 4 | a `main` → `staging` sync that does not merge | one Escalation names the conflicting paths, and `celestia request sync-staging` retries the sync | `epics.md:2318-2320` |
| 5 | a `feature` or `fix` Story | dispatch is unchanged | `epics.md:2322` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/delivery/usecases/test_dispatch_story_usecase.py` — `test_should_create_a_setup_worktree_from_main_and_record_kind_setup_when_the_story_kind_is_setup`, `test_should_reuse_the_setup_worktree_when_a_second_dispatch_finds_its_branch`; `modules/story/usecases/test_set_run_state_usecase.py` — `test_should_record_the_origin_main_commit_when_a_setup_story_is_claimed` |
| 2 | `shared/domain/rules/test_protected_path.py` — `test_should_allow_a_workflow_when_the_branch_is_a_setup_branch`, `test_should_refuse_a_ticket_tree_file_when_the_branch_is_a_setup_branch`; `shared/domain/rules/test_github_writes.py` — `test_should_accept_only_the_recorded_setup_branch_when_a_setup_storys_worktree_pushes`; `modules/github_writes/usecases/test_push_own_branch_usecase.py` — `test_should_push_the_recorded_setup_branch_when_a_setup_storys_worktree_owns_it`, `test_should_refuse_cf206_when_a_setup_worktree_pushes_another_setup_branch`; `modules/github_writes/usecases/test_open_pr_usecase.py` — `test_should_open_a_setup_pr_on_main_when_the_dev_agent_asks` |
| 3 | `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_grade_bronze_when_a_setup_pr_carries_sprint_status`; `modules/delivery/commands/handlers/test_sync_staging_handler.py` — `test_should_write_the_setup_storys_status_only_done_when_main_holds_its_merged_pr`, `test_should_write_no_done_when_main_moved_without_the_setup_storys_merged_pr`, `test_should_write_no_done_when_the_setup_storys_spec_already_says_done`; `modules/delivery/usecases/test_read_build_result_usecase.py` — `test_should_write_the_result_when_a_setup_branch_and_pr_hold_head` |
| 4 | `modules/delivery/commands/handlers/test_sync_staging_handler.py` — `test_should_open_one_sync_conflict_escalation_naming_the_paths_when_main_does_not_merge`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_run_the_sync_again_when_the_delivery_manager_requests_sync_staging` |
| 5 | every existing dispatch, push and `pr open` test stays green; `test_should_add_the_story_worktree_from_the_claim_sha_when_a_story_is_claimed` still names `story/<id>-<slug>` from the claim SHA |

## Implementation Notes

- **Dispatch.** `DispatchStoryUseCase._create` names `setup/<slug>` for a `kind: setup` Story and starts
  it at the fetched `origin/main` head, not the claim SHA (`origin/main` and `origin/staging` may differ;
  a stale gate clone is why it fetches first). `worktrees.json` records `kind: setup` and the branch.
  Every other Story keeps `story/<id>-<slug>` from its claim SHA, and `_worktree_kind` maps a plan kind to
  the record's `story`/`setup` value.
- **Claim.** `SetRunStateUseCase._claim_sha` reads `origin/staging`, or `origin/main` for a `kind: setup`
  Story, and `_fields` receives the Story the claim already read, so the plan is read once.
- **Ownership.** `own_branch` accepts one `setup/<slug>` branch only when `worktrees.json` records that
  branch for a worktree of `kind: setup`; any other setup branch, and a setup branch with no record, is
  refused. `PushOwnBranchUseCase` and `OpenPrUseCase` pass the record through `own_worktree_for_branch`.
- **Build result.** The PR proof accepts a `setup/` branch only when it equals the exact branch
  `worktrees.json` records for that worktree (T16 of Story 9.3).
- **Grade base.** A grade measures a Setup PR from `main` and every other PR from `staging`, so a diverged
  `staging` puts no unrelated file into the setup PR's diff. The Protected hook and `story_pr_offenders`
  refuse every Ticket Tree file on a `setup/` branch, the Story's own spec included.
- **Reuse.** A setup worktree is its Story's own folder, so dispatch reuses any `setup/` branch checked out
  there after a title edit, and never trashes a live one.
- **Sync `done`.** After a clean merge the sync reads the whole `main` history and matches a Setup Story by
  the squash subject `<story id>: <title>`; the watch cursor is never the base, so a retry after a refused
  sync and a hand-merge still writes the `done`. For each match it moves the spec's `status:` line, and its
  `sprint-status.yaml` line when the file holds that line, to `done` in the `merge/` worktree, commits with
  `Factory-Agent: runner`, refuses a commit that changes any third path or any line outside the status
  lines, and pushes once after every `done`. A quick-flow Story writes its spec alone, because its sprint
  file has no line for it. A Story that already says `done` writes nothing. A spec that does not read, or a
  history that does not read, logs and writes nothing for that Story alone; the merge still pushes.
- **Refused sync.** A `CF609` opens one `decision` Escalation with the conflicting paths in its context,
  the recommendation to merge by hand and ask again, and a request id keyed on both heads, so a second
  refusal for the same heads finds the first issue. The health problem `sync:main-staging` still opens.
- **Retry.** `agent.request` accepts `sync-staging`: `BUILT_ACTIONS` names it, `_sync_staging` runs the
  same `SyncStagingCommand`, and the answer is a `request.done` keyed by the request id.

## Verification

Branch `feat/9-4-setup-story-reaches-main`, from `main` at `48d90174`.

**Red before the fix.** The first test was written and run before the dispatch change:

```text
FAILED runtime/celestia/modules/delivery/usecases/test_dispatch_story_usecase.py::test_should_create_a_setup_worktree_from_main_and_record_kind_setup_when_the_story_kind_is_setup
E       AssertionError: assert {'story_id': ...nt-per-story'} == {'story_id': ...nt-per-story'}
E         Differing items:
E         {'branch': 'story/4-3-dispatch-a-fresh-dev-agent-per-story'} != {'branch': 'setup/dispatch-a-fresh-dev-agent-per-story'}
E         Use -v to get more diff
```

It failed at `dispatch_story_usecase.py`, where `_create` always named `story_branch` and the record
always said `"kind": "story"`.

**Commands (full suite, after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | 6216 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.4-1 | PASS — a setup Story branches at the fetched `origin/main` on `setup/<slug>`, its record says `kind: setup`, a second dispatch reuses the branch, and its claim records `origin/main` |
| 9.4-2 | PASS — the setup branch allows the two Protected globs and refuses a Ticket Tree file; push accepts only the one recorded setup branch; `pr open kind: setup` targets `main` |
| 9.4-3 | PASS — a setup PR carrying `sprint-status.yaml` grades bronze; a merged Setup Story gets one status-only `done` on `staging` in the same sync, and an unmerged or already-done Story gets none |
| 9.4-4 | PASS — a refused sync opens one `decision` Escalation naming the paths, and `request sync-staging` runs the sync again |
| 9.4-5 | PASS — a feature Story still gets `story/<id>-<slug>` from its claim SHA |

**UAT:** `TC-9.4-01` is **NOT RUN**. It needs a court on `factory-lab`, a real Dev turn and the User's
merge of the setup PR; this build started no court and touched no `tests/uat/run/` folder.

**Not proven:** the live court path (a real setup Story on `setup/<slug>`, its PR to `main`, the User's
squash merge, and the next sync's `done`), and the sync's `done` on a real GitHub App push.
