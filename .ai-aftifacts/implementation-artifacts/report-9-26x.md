# Build report: Story 9.26 follow-up — the Setup merge proof reads `main`

Branch `fix/setup-merge-proof-main`, cut from `feat/epic-9-reliability` @ `9fd9b8e7`. Build commit:
`204bbfad`. Implement phase only; no merge, no push.

## Defect

UAT run `tests/uat/run/2026-12-09-10/`, scenario 2 (report `uat-9-26-run3.md`). A Setup Story was
merged into `main` by a normal merge commit, and the `main` → `staging` sync wrote no `done`. The Story
stayed `validating` and held the Lab.

- `GitHubGhApi.pull_for_commit` accepted only a PR whose **base** was `staging`
  (`_merged_into_staging`), and `_merged_pr` passed no base. A Setup PR targets `main`.
- `SyncStagingHandler._write_setup_done` called `_merged_pr` only when `worktrees.json` held a branch
  for the Story (`if not found and branch is not None`), which a parked or validating Story can miss.

## What changed

- `runtime/celestia/shared/domain/apis/github_api.py`: `pull_for_commit(sha, base=STAGING_BRANCH)`.
  The default keeps the readiness grade on `staging`.
- `runtime/celestia/shared/api/impl/github_gh_api.py`: the associated-PR filter takes the requested
  base (`_merged_into`), so `base="main"` reads a Setup PR.
- `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py`: the grade asks explicitly
  with `base=STAGING_BRANCH`.
- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py`: `_merged_pr` asks with
  `base=MAIN_BRANCH` for every Setup Story. With a recorded branch the PR head must equal it; with no
  recorded branch a `setup/` head names the Story. `_write_setup_done` always runs the probe.
- Test fakes: `modules/delivery/usecases/fakes.py` and `modules/github_writes/usecases/fakes.py` take
  `base`; the delivery fake records the bases it was asked for.

No new record kind, RPC method, or error code. No interface change beyond the `base` parameter.

## Red to green

Every test was written first and ran red at `9fd9b8e7` before the code.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_write_one_done_and_merged_when_a_setup_pr_merged_into_main_with_a_merge_commit` | no `done`, no `merged` | one `done`, one `merged`, `bases == ["main"]` |
| `test_should_find_the_merged_setup_pr_when_no_branch_is_recorded` | stays `ready-for-dev` | `done`, run `merged` |
| `test_should_not_take_a_merged_pr_into_staging_for_a_setup_story` | took the `staging` PR and wrote `done` | no `done`, no `merged` |
| `test_should_ask_for_the_staging_base_when_the_readiness_grade_reads_the_pull` | asked with no base | `bases == ["staging"]` |

The first red run was `4 failed`; the green run is `4 passed`. `_setup_origin` gained
`merge_commit=True` (a `--no-ff` merge), because a squash merge lets the content proof close the Story
without the PR proof. The new tests use a subject without the Story id for the same reason.

## Gates at `204bbfad`

In `AGENTS.md` section 9 order:

1. `ruff format --check` — `1186 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7472 passed in 518.59s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

## Not verified

The UAT case was not re-run: this fix was built without the VM, as the task required. The next batched
UAT pass must show a Setup PR merged into `main` by a merge commit reaching `done`/`merged` with no
recorded branch.

## Round 2 (blind review)

Fix at `a40a383c`, after the blind review of `49ff55c5`. Tests were written first; the red run failed
on the foreign-Setup, unreadable-worktrees and already-merged rows (`3 failed`). The tie test uses a
lower PR number for the Setup head, so the old `max` order fails it too.

- **High — another Story's Setup PR could close this one.** The `setup/` prefix fallback is gone.
  `_write_setup_done` takes the Story's branch from `worktrees.json`, or from the newest
  `branch.pushed` keyed by the Story id when that file has no entry, and `_merged_pr` requires the PR
  head to equal it. No recorded branch closes nothing.
- **Medium — an unreadable `worktrees.json` sent every Story to the fallback.** `_write_setup_done`
  reads `load_worktrees`' `readable` flag and skips the PR proof for that sync when it is False.
- **Medium — a tied merge time hid the Setup PR.** `pull_for_commit` orders merged PRs by merge time,
  then prefers a `setup/` head when two share the time.
- **Medium/low — a `merged` Story was probed again, and the docstring claimed a `setup/` head named the
  Story.** `_merged_pr` returns None for a run already `merged`; the docstring now names the push record
  as the source of the branch.

New tests:

| Test | File |
| --- | --- |
| `test_should_find_the_merged_setup_pr_when_only_the_push_record_names_its_branch` | `modules/delivery/commands/handlers/test_sync_staging_handler.py` |
| `test_should_not_take_another_setup_storys_merged_pr` | same |
| `test_should_not_take_a_merged_pr_whose_head_is_not_a_setup_branch` | same |
| `test_should_not_take_a_closed_unmerged_pr_as_the_setup_merge` | same |
| `test_should_skip_the_merged_pr_probe_when_worktrees_json_did_not_read` | same |
| `test_should_skip_the_merged_pr_probe_when_the_run_is_already_merged` | same |
| `test_should_prefer_the_setup_head_when_two_merged_prs_share_a_merge_time` | `shared/api/impl/test_github_gh_api.py` |

## Gates at `a40a383c`

1. `ruff format --check` — `1186 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7478 passed in 542.22s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

## Round 3 (blind r2)

Fix at `41fcad2b`, after the blind review of `f157bb21`. The four new rows ran red (`4 failed`) before
the code.

- **Medium — a branch-name mismatch left a merged Story `validating`.** `_merged_pr` also accepts the PR
  when `state.head_sha` is one of the SHAs in the Story's `branch.pushed` records. Three tests cover a
  renamed PR head, a newer push of another branch, and a stale `worktrees.json` entry.
- **Medium — a later non-setup PR still won.** `pull_for_commit` filters to `setup/` heads before it
  chooses the newest merge, so an earlier Setup PR answers for the commit even when another PR merged
  later. The test uses distinct merge times.
- **Lows — the pushed-time annotation and the docstring.** The map is annotated with the record's `str`
  time, and the docstring now says the range starts at the run's `sha`, the branch tip at `validating`.

New tests:

| Test | File |
| --- | --- |
| `test_should_take_the_merged_pr_when_its_head_branch_was_renamed_after_the_push` | `modules/delivery/commands/handlers/test_sync_staging_handler.py` |
| `test_should_take_the_merged_pr_when_a_newer_push_names_another_branch` | same |
| `test_should_take_the_merged_pr_when_the_worktree_record_is_stale` | same |
| `test_should_choose_the_setup_head_over_a_later_pr_when_both_name_the_commit` | `shared/api/impl/test_github_gh_api.py` |

## Gates at `41fcad2b`

1. `ruff format --check` — `1186 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7481 passed in 487.99s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

## Round 4 (blind r3)

Fix at `7055654a`, after the blind review of `417af1f0`. Five new tests ran red (`5 failed`) before
the code. Per the verifier note, the shared-SHA test seeds the same SHA for Stories 4-2 and 4-3, so the
union mutant that accepts any Story's pushed SHA dies: the test failed against that union before the
ownership map landed.

- **Build `pushed: sha → Story id` from every Story's push records.** `_pushed_refs` drops a SHA that
  more than one Story pushed. A merged PR closes Story S only when its head equals S's branch, or its
  head SHA is one only S pushed. `test_should_close_neither_story_when_two_stories_record_one_sha`
  covers the shared SHA.
- **Every merged candidate, not one.** `GitHubApi.merged_pulls_for_commit(sha, base)` returns all
  base-filtered merged PRs; the handler reads and checks each. `pull_for_commit` keeps the readiness
  grade's single answer. `test_should_check_every_merged_pull_when_one_names_the_story` has a foreign
  PR 8 and the Story's PR 7 on one commit.
- **Low — record the Story's PR number at `agent.pr.open`.** `OpenPrUseCase` writes `pr` into the
  Story's `worktrees.json` entry (new or existing PR), and `setup_pulls` reads it. The sync closes on
  that number before the commit proofs, so a rename plus an unrecorded force-push cannot strand the
  Story. Tests: `test_should_record_the_pr_number_in_the_storys_worktree_entry` and
  `test_should_close_on_the_recorded_pr_when_no_branch_or_sha_matches`.

New tests:

| Test | File |
| --- | --- |
| `test_should_close_neither_story_when_two_stories_record_one_sha` | `modules/delivery/commands/handlers/test_sync_staging_handler.py` |
| `test_should_check_every_merged_pull_when_one_names_the_story` | same |
| `test_should_close_on_the_recorded_pr_when_no_branch_or_sha_matches` | same |
| `test_should_record_the_pr_number_in_the_storys_worktree_entry` | `modules/github_writes/usecases/test_open_pr_usecase.py` |
| `test_should_answer_every_merged_pull_into_the_base_when_a_commit_lists_two` | `shared/api/impl/test_github_gh_api.py` |

## Gates at `7055654a`

1. `ruff format --check` — `1186 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7486 passed in 488.73s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

## Round 4 follow-up (blind r4 M2)

Fix at `68c60e1f`. `OpenPrUseCase._record_pr` reads and replaces `worktrees.json` after `gh pr create`.
A store fault there now logs `PR <n> opened, but worktrees.json did not record it; the next sync reads
it by branch or SHA` and the call still answers the PR number. Before, the `OSError` escaped as an
unknown answer after the PR existed, so a retry repeated the open.

Blind M1 (two Stories naming one `setup/<slug>`) is not a defect: `plan_check` refuses a duplicate setup
slug with `CF610`, so the shape is unreachable. The attribution is unchanged for it.

Test, red before the guard:

| Test | File |
| --- | --- |
| `test_should_answer_the_pr_number_when_the_worktree_store_fails_to_record_it` | `modules/github_writes/usecases/test_open_pr_usecase.py` |

## Gates at `68c60e1f`

1. `ruff format --check` — `1186 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7487 passed in 501.13s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.
