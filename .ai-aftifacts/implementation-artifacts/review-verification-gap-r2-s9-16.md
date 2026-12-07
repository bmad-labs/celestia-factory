# Verification Gap review — Story 9.16, round 2

Diff `01d4dc64...13f41314`, branch `feat/epic-9-reliability`, read at `13f41314`. Lens:
`verification-gap.md` (bmad-code-review). Scope: the r1 rows only (`triage-9-16-r1.md`). Context:
`review-verification-gap-r1-s9-16.md`, `report-builder-9-16-fix1.md`, `spec-9-16-…md`.

## Checks that hold

- **Every r1 row has a test that dies under its mutant.** Mutants run in an exported copy
  (`git archive 13f41314` into `/tmp`, copy removed, repo untouched):

| Mutant | Test | Observed |
| --- | --- | --- |
| `_branch_content_merged`: `base == tip → return True` (`sync_staging_handler.py:319-321`) | `test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main` (`test_sync_staging_handler.py:1779`) | red: `staging:SETUP_SPEC` held `status: done` |
| Drop `reuse` from `keep_record` (`dispatch_story_usecase.py:143`) | `test_should_dispatch_the_setup_story_again_when_a_reused_launch_fails_once` (`test_dispatch_story_usecase.py:883`) | red: `_worktrees(world)["worktrees"]` unpacked 0 entries after the failure |
| `_write_setup_done` appends `merged` only when `_done_on` moved HEAD | `test_should_write_the_merged_run_state_when_the_setup_spec_already_says_done` (`:1813`) | red: run `VALIDATING`; both `writes_a_setup_done` tests stayed green, so the r1 Demonstration reproduces |
| `_copy_setup_spec`: restore `if len(found) != 1: return` before the unit copy | `test_should_copy_the_unit_spec_when_the_story_spec_is_missing` (`test_dispatch_story_usecase.py:281`) | red: `FileNotFoundError` on the worktree's `SPEC.md` |

  The append-fault mutant (drop the `except (FactoryError, OSError)` at
  `sync_staging_handler.py:397-400`) was not run; by inspection `execute` then raises and the test's
  Act fails.
- **Cleanup test proves both halves.** `test_should_remove_the_new_worktree_and_keep_a_recorded_branch_
  when_the_launch_fails` (`test_dispatch_story_usecase.py:853`) asserts
  `("worktree_remove", world.worktree) in world.git.calls`, `("branch_delete", world.home.work, branch)
  not in world.git.calls`, `refs/heads/setup/… == OTHER_SHA`, the `worktrees.json` entry kept, and a
  second dispatch `dispatched is True`. Reverting the gate to `created is not None and new_branch`
  fails the first assert; `delete_branch=True` fails the second. The re-dispatch test (`:883`) covers
  the reuse path: record kept, next dispatch succeeds.
- **R14 pair is real.** `spec_status="done"` and `sprint=_sprint("done")`, run seeded at `validating`,
  assert `MERGED`; mutant 3 kills it. Note: the proof is the squash subject `4-2: …` from
  `_setup_origin`, not `_branch_content_merged`; the merged append at `sync_staging_handler.py:298-300`
  is the same for both, so the r1 mutant is caught either way.
- **Untouched branch kills the r1 bug.** Mutant 1 red at `staging:SETUP_SPEC` (`:1808`).
- **Three-setup notice.** `test_should_represent_every_open_setup_story_when_three_are_open`
  (`test_announce_release_usecase.py:138`) names `todo-cli.setup-readme`,
  `todo-cli.setup-gitignore`, and `and 1 more`. A cap that hides the third or drops the count fails.
- **Unit spec.** Mutant 4 red; the unit copy now precedes the Story-spec guard
  (`dispatch_story_usecase.py:390-393`).
- **Append fault.** `FakeRecords.failures` is one-shot and path-scoped (`usecases/fakes.py:52-56`), so
  the fault hits exactly the merged append. The test asserts the `done` push landed and the run stayed
  `validating` (`test_sync_staging_handler.py:1842-1844`).
- **Suite green at the fix head.** The five test modules this fix touches, exported at `13f41314`:
  488 passed.
- **UAT still proves the live merge and the release issue.** `TC-9.16-01` is unchanged. Scenario 1's
  pass-when reads `runs/<story>/state.jsonl` for `to: merged` and `agent: runner` (`:79-81`); Scenario
  4 waits for the `factory:release` issue and reads its body for `$SETUP_C`'s PR (`:138-144`).

## Findings

### The append-fault test never proves the retry it is named for

- **Changed surface:** `_write_merged_states` now catches `(FactoryError, OSError)` around the merged
  append (`sync_staging_handler.py:387-400`) and logs, so the sync succeeds with the record missing.
  The new docstring promises "The same key is retried by the next sync" (`:359-363`, `:399`).
- **Impacted consumer:** the `main → staging` sync after one lost `run.state-changed` append. The
  Story's run stays at `validating` or `parked`, so it still counts against the Lab's parked cap and
  holds the Release (AC 1, R14).
- **Existing test evidence:** `test_should_keep_the_sync_when_the_merged_state_cannot_write`
  (`test_sync_staging_handler.py:1828-1844`) runs **one** sync and asserts the spec is `done` on
  `staging` and the run stayed `validating`. Its fixture `_sync_with_records` (`:1685-1697`) passes no
  `worktrees.json` snapshot and no GitHub fake, so a second sync in that fixture has no proof: `branch
  is None` (`sync_staging_handler.py:291`) and `_merged_pr` answers `None` (`:339-341`). No test runs a
  second sync after the fault. I searched `test_sync_staging_handler.py` for
  `failures["runs/`: one hit (`:1833`). The retry test (`:1513`) starts from a refused push, not a
  failed append, and asserts no run state.
- **Missing verification:** a second `execute(SyncStagingCommand())` after the fault, with
  `worktrees.json` (`_setup_record()`) and `FakeMergedPull`, asserting `Run.from_records(...).state is
  RunState.MERGED` and one `to: merged` record.
- **Demonstration:** call `_write_merged_states` only when this sync pushed (`_merge_and_push` already
  knows: the `if ref_sha(merge, HEAD) != staging_sha` branch). The retry-after-fault sync pushes
  nothing, so the record is never rewritten. Every test that asserts `merged` pushes a commit: the
  sync-writes-done test (the `done` commit), the R14 pair (main moved), the retry-after-refusal test
  (the `done` commit). So all stay green and the lost record blocks the Lab as in R14. A probe test in
  the same `/tmp` copy, with `_setup_record()` plus `FakeMergedPull`, ran the second sync and reached
  `MERGED`, so the code recovers today; nothing in the repo pins that.
- **Consequence:** the recovery half of R1-16-6 ships unverified. An R14-class loss of the merged
  record returns with no failing test.
- **Disposition:** `patch` — extend the fault test with a second `execute` and the `MERGED` assertion,
  seeded with `worktrees.json` and a merged-Pull fake; keep the one-shot `records.failures`.

### The untouched-branch test asserts only two non-events

- **Changed surface:** `_branch_content_merged` answers False when `base == tip`
  (`sync_staging_handler.py:318-321`), so only the merged-PR proof may close an untouched branch.
- **Impacted consumer:** the sync over an untouched `setup/` branch when `main` moved for another
  Story (R1-16-1).
- **Existing test evidence:** `test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main`
  (`test_sync_staging_handler.py:1779-1810`) asserts the `staging` spec still reads `ready-for-dev`
  (`:1808`) and the run stays `VALIDATING` (`:1810`). Both hold before the sync: the run is seeded by
  `_seed_setup_run`, and the spec was pushed before the Act. Nothing asserts the sync merged the moved
  `main` (`other.txt`) into `staging`; the sibling pattern does (`git.pushes == ["staging"]` at `:1668`
  and `:1561`). The r1 mutant is caught, so the fix is pinned.
- **Missing verification:** one positive assertion that the sync processed the moved `main`.
- **Demonstration:** add an early `return ()` in `_write_setup_done`; the test still passes, since it
  only reads two values that do not change. It cannot tell "the sync decided not to close" from "the
  sync never looked".
- **Consequence:** the case this test exists for can be silently skipped while the test stays green.
  The suite's positive tests still cover the write path, so the AC stays protected.
- **Disposition:** `patch` — add
  `assert "other.txt" in run_git("ls-tree", "-r", "--name-only", "staging", cwd=origin)` or
  `assert git.pushes == ["staging"]`.

## Other findings

- `assert len(notice_text) <= 200` (`test_announce_release_usecase.py:171`) cannot fail: the use case
  passes `summary(text)` (`announce_release_usecase.py:88`), already cut at 200
  (`shared/domain/rules/inbox.py:15-17`). The `and 1 more` assertion carries the real check.
- `TC-9.16-01` Scenario 1's **And** "a later DM merge request for either PR answers `ok`, never
  `CF101`" (`:64`) has no command and no pass-when line (`:75-81`). AC 2 is unit-covered, so this is a
  case-text gap, not a product gap.
