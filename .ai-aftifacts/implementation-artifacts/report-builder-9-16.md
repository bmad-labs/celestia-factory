# Builder report — Story 9.16

Model `deepseek-v4.1-flash`, effort high. Session `builder-9-16`. Branch
`feat/epic-9-reliability`. Implement phase only; review is the leader's.

## What changed

| AC | Code | Tests |
| --- | --- | --- |
| 3 | `live_session.live_lab_dev`; the dispatch refuses a live Lab Dev before any git step; a refused launch removes the worktree and the branch it made; `GitApi.branch_delete`; `worktree_remove --force`; DM skill claim line | `test_dispatch_story_usecase.py` (5), `test_live_session.py` (1), `test_git_cli_api.py` (dirty removal) |
| 4 | `_copy_setup_spec(worktree, unit, story)` also copies `unit.path` untracked, keeping an existing file | `test_dispatch_story_usecase.py` (2) |
| 1 | six `… → merged` rows in `RUN_STATE_MOVES`; `_write_setup_done` answers `(story_id, pr)`; `_write_merged_states` after the push; `_merged_pr` answers `int \| None` | `test_run.py` (3), `test_sync_staging_handler.py` (4), `test_can_claim.py` (1) |
| 2 | `_story_branch` accepts only the Story's recorded `setup/` branch on a merged PR; open or foreign setup PRs keep `CF101`; a setup answer writes the single `merged` move and keeps the setup worktree | `test_execute_request_usecase.py` (3) |
| 5 | `ReadyUnit`; `ready_units` counts feature and fix Stories only and names open setup Stories; the notice names each open setup Story and its PR | `test_release_report.py` (3 updated, 3 new), `test_announce_release_usecase.py` (2) |

Design corrections C1–C4 applied from
`planning-artifacts/sprint-change-proposal-2026-12-07-9-16-release-docs.md`; `03-grade-and-merge.svg`
re-rendered; `check_states.py` unchanged.

## Gates

1. `ruff format --check`: `1176 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `6979 passed`.
4. `node --test "installer/**/test_*.mjs"`: `37` pass.

## Mutants (exported copy, removed after)

| Mutant | Test | Result |
| --- | --- | --- |
| Drop `branch_delete` in the refused dispatch | `test_should_leave_no_branch_and_no_worktree_when_the_launch_is_refused_for_a_live_name` | red: `refs/heads/setup/…` remained |
| Move `_write_merged_states` before the push | `test_should_write_no_merged_record_when_the_push_fails` | red: run was `merged` |
| Count every Story in `ready_units` | `test_should_mark_a_unit_ready_when_every_feature_story_is_done_and_a_setup_story_is_open` | red: `[]` |

The first named test was red before the fix (worktree left on disk), as the spec requires.

## Deviations and notes

- **AC 2 moves.** A merged Setup PR writes one `merged` record, not `merging` then `merged`. The canon
  (`designs/README.md:183`, `run-states.puml:30-35`) has six `… → merged` rows and no setup
  `… → merging` row; inventing one would break AD-11 and the canon equality test. The result is the
  same: `done` plus a run at `merged`.
- **Setup worktree on the merge answer.** The setup worktree is kept, per plan §5; `lab-destroy` or the
  next dispatch's trash owns it.
- `git_cli_api.worktree_remove` now forces. The API test that pinned the old refusal became
  `test_should_remove_a_dirty_worktree_when_worktree_remove_runs`; the merge caller still guards with
  `status` and `worktree_ignored` first.
- `deferred-work.md:79-81` left untouched for the retro.
- UAT `TC-9.16-01` not run; the leader's UAT runner owns the `factory-lab` run.

## Smell check (Fowler)

Fixed: Duplicated Code in the two setup-spec copies (extracted `_copy_staging_file`); Shotgun Surgery
is the Story's cross-layer nature.

Accepted: Data Clumps in the `run.state-changed` field dict (mirrors `execute_request_usecase.\_state_fields`,
which is module-private); Primitive Obsession in `(story_id, pr)` (the plan fixes the tuple); no Dead
Code, Speculative Generality or Message Chains introduced.

## Files

Code: `shared/domain/rules/live_session.py`, `shared/domain/apis/git_api.py`,
`shared/api/impl/git_cli_api.py`, `shared/domain/entities/run.py`,
`shared/domain/rules/release_report.py`, `modules/publishing/usecases/fakes.py`,
`modules/delivery/usecases/{dispatch_story_usecase,execute_request_usecase,announce_release_usecase}.py`,
`modules/delivery/commands/handlers/sync_staging_handler.py`,
`skills/factory-delivery-manager/SKILL.md`.

Tests: the five test modules named above plus `shared/domain/rules/test_can_claim.py`.

Design: `designs/01-project-structure/modules.md`, `designs/09-story-pipeline/README.md`,
`designs/07-sequences/03-grade-and-merge.puml` and `.svg`.
