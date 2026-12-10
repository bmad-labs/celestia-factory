# Report — builder 9.15, fix round 2

Story: `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md`. Triage: `triage-9-15-r2.md`.
Base `7edbe47f`. Branch `feat/epic-9-reliability`. Implement phase of the fix round only.

## Rows fixed

| Row | Fix |
| --- | --- |
| R2-15-1 | New rule `recorded_worktree_branch`; `_own_branch` reads the branch `worktrees.json` recorded at dispatch, never the live checkout. A Dev that switches the worktree to `story/<id>-alt` and pushes it is skipped. Test: `test_should_keep_the_recorded_branch_when_the_worktree_moved_to_a_side_branch`. |
| R2-15-2 | The runner's move and result are keyed by the head and the **claim record id**: `runner:building:<story>:<head>:<claim>`, `runner:build:<story>:<head12>:<claim>`. `parked → claimed` and `merging → claimed` raise neither counter, so only the claim separates the attempts. Tests: `test_should_write_a_new_result_when_a_parked_run_is_claimed_again_at_the_same_head`, `…_a_merging_run_…`. |
| R2-15-3 | `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open`: open tick (announce), then `find_pr` answers `None` with no `run.pr`; the `_seen_open` settle stops the poll. |
| R2-15-4 | `test_should_read_nothing_when_the_worktree_branch_is_another_storys`: the recorded branch is `story/4-6-build`, so the `branch_is_ours` guard refuses it. |
| R2-15-5 | The exact-story live Dev is kept; `_pass` logs one line per (Story, agent) when the Lab's Dev entry names no Story, naming the wait. The limit (no worktree clause; the reconcile will not re-dispatch while the session runs) is in `_warn_unnamed_dev`'s docstring and here. |
| R2-15-6 | The announce settles on the PR's comment marker: a fresh instance that finds the marker settles the row at once, so a later disappearance is not polled; a settled PR that reopens is not announced twice. `CLOSED` is now tested beside `MERGED`. A closed PR with no `pr` field and no open sighting in this process cannot be settled — recorded in the class docstring and below. |
| R2-15-7 | A push that names another branch logs once per (Story, SHA, branch) and is skipped; the R2-15-1 test asserts the line. |
| R2-15-8 | Spec `:91`, `:102`, `:139` and plan `:121`, `:126` now state the claim-id key and the claim-reset guard. The tautological partial-validation test is deleted (the accepted limit stays in the spec and the rule docstring). The idempotency test uses the store's real contract (same content answers the first record) and asserts the replay re-attempted both ids. `test_should_keep_the_read_when_the_cost_reading_fails` covers the reading's failure. |

Not changed, by boundary: the `AnnounceSetupReadyUseCase` row in `designs/01-project-structure/modules.md`
still omits the `idle`/open/non-draft/`main` conditions. The design package was not touched this round;
R2-15-8's `modules.md` clause needs a correct-course edit, and the builder cannot make it under the
approved-G1–G4 boundary.

## Gates, in AGENTS 9 order

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1181 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `7107 passed`, `rc=0` |
| `node --test "installer/**/test_*.mjs"` | `tests 37, pass 37, fail 0` |

## Mutants, in an exported copy (`/tmp/cf-mut-9-15-r2`, removed after)

1. **R2-15-1** — `_own_branch` reads `git.current_branch` again. Red:
   `test_should_keep_the_recorded_branch_when_the_worktree_moved_to_a_side_branch` (the alt push writes
   the move).
2. **R2-15-2** — the keys go back to `:<lab_loop>:<review_cycle>`. Red:
   `test_should_write_a_new_result_when_a_parked_run_…`, `…_a_merging_run_…`, and
   `…_a_send_back_push_repeats_the_head` (3 failed; the earlier result's id is reused and `CF104`
   suppresses the write).
3. **R2-15-6** — the marker no longer settles. Red:
   `test_should_settle_on_the_marker_when_a_restart_finds_the_pr_still_open` (`find_pr` 2 calls vs 1).

## Recorded limits

- A Setup PR that is closed or merged with no `pr` field on the run and no open sighting in the running
  process is polled once per tick until a record names the PR. The marker settle needs the PR number; the
  Validator's `validating` move names none. The class docstring states this limit.
- A registry Dev entry with no `story_id` is not the read's Dev, so its claimed run waits for that
  session to end; one warning names it, and the reconcile does not re-dispatch while the wider rule calls
  it live.
- A partial validation (some results recorded, then `idle`) still reads as passed: no record names the
  expected count.

## Verification status

Built; UAT `TC-9.15-01` remains NOT RUN (leader's run). Other Stories' uncommitted work in the live tree
was left as found and not staged.
