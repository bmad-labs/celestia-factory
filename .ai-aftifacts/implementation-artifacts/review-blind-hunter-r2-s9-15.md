# Blind Hunter review — Story 9.15, round 2

Target: the fix diff `0c336f02...7edbe47f` on `feat/epic-9-reliability`, read at `7edbe47f`. The range
also holds `13325e9e` (Story 9.17). This review scopes to the 9.15 fix commit `7edbe47f` (12 files) and
the rows in `triage-9-15-r1.md`; the 9.17 hunks are out of scope.

Finding floor: the range diff is 165,850 bytes ≈ 162 kB; N = min(floor(sqrt(162) + 1), 10) =
min(13, 10) = **10**. Ten findings below.

Basis: every hunk of `7edbe47f` was read. In a clean `git archive 7edbe47f` export: `ruff format
--check` (1180 files), `ruff check`, `pytest` (7070 passed), `node --test "installer/**/test_*.mjs"`
(37 pass). The 9.15 suites alone: 137 passed. Probes ran in `/tmp` and the export was removed; no repo
file was edited.

Verdict: r1 rows 3, 4 (draft/base/merged), 5, 6, 7, 8, 9 are closed on the named paths. R1-15-1 and
R1-15-2 still have a reachable residual; R1-15-4 and R1-15-10 are partly closed. Two medium findings.

## Findings

1. **[medium] R1-15-1 is still open for `parked → claimed` and `merging → claimed` no-op pushes.**
   The new key carries `lab_loop:review_cycle` (`read_build_result_usecase.py:307` and `:671`), but
   `Run.cycles()` increments only on `(building|validating) → claimed` and `(reviewing|grading) →
   claimed` (`shared/domain/entities/run.py:52-53`). `(parked, claimed)` and `(merging, claimed)` are
   in `RUN_STATE_MOVES` and are neither (`:32`, `:44`), so a re-claim on either path keeps both counters.
   A no-op push at the head already read then reuses the earlier result's request id, exactly the R21
   stall. Probe (seeded via the real `FakeRecords.append` contract, `jsonl_record_repository.py:75-82`):
   `claim → building → result → parked → claim → no-op push` wrote no new move, no new result and
   `DM inbox 0`; with a different new base the append raises `CF104` and the loop catches it at
   `:194-197`, so the DM is never rung. The `_write` docstring (`:646-650`) claims every re-dispatch at
   the same HEAD writes its own result; the two counters do not cover these claims. Fix: key the move
   and the result by the claim record's own id/request id (unique per claim), or add a counter that
   increments on every `→ claimed`. This is the r1 row's own "a send-back no-op must still produce the
   result and ring the DM" for the remaining re-claim paths.

2. **[medium] R1-15-2 is still open when the Story worktree itself is on the side branch.**
   `_own_branch` reads `self._git.current_branch(worktree)` and accepts it when `branch_is_ours` passes
   (`read_build_result_usecase.py:267-278`); `branch_is_ours` accepts any `story/<id>-…` branch
   (`shared/domain/rules/story_worktree.py:38-46`). A Dev that switches the Story worktree to
   `story/<id>-alt` and pushes it is accepted: the probe wrote
   `runner:building:4-5:7e6d5c4b…:0:0` for the alt head, and `_pr_at_head` looked up
   `story/4-5-alt`. The real Story PR at `story/4-5-…` is never consulted, so the read waits and ends
   in the same false `blocked` the row asked to close. The r1 probe (a push of the side branch while
   the worktree stays on the Story branch) is fixed; the checked-out variant is not. Fix: compare the
   push record's branch with the branch the Story's open PR carries (or the branch `worktrees.json`
   recorded before the switch), not with `current_branch` alone.

3. **[low] R1-15-4: a closed/merged PR with no `run.pr` and no `_seen_open` is polled every tick.**
   `_settled_pr` settles only from `run.pr` or from a PR this process saw open at that head
   (`announce_setup_ready_usecase.py:143-157`). The real validating move names no `pr` (the run log of
   the 2026-12-06 journey does; only the later DM `parked` move names `pr: 80`), so after a runner
   restart with the DM not moving the run, `find_pr` answers None and `_settled_pr` answers False.
   Probe: three loops → `find_pr_calls == 3`; no settle. The comment at `:61-62` ("a restart re-reads
   and settles again in one tick") is false for that path. The row's "stop retrying a closed/merged
   PR" therefore holds only when `run.pr` is set. Fix: record the PR number on the validating move (or
   look it up by `run.pr` before `find_pr`), or cap the looks.

4. **[low] The spec and plan still state the old building-move key.**
   `spec-9-15…md:102` and `:139` say `runner:building:<story_id>:<head>`, and `plan-9-15.md:121,126`
   repeats it, while the code appends `:<lab_loop>:<review_cycle>` (`read_build_result_usecase.py:307`).
   The same spec's Verification paragraph says "the building-move and result keys carry both counters",
   so the artifact contradicts itself. The fix updated the trigger text but missed these two statements.

5. **[low] The design row for the announce is stale.**
   `designs/01-project-structure/modules.md:182` says "For a `kind: setup` Story whose every result at
   its PR head passed", and omits the idle-Validator condition and the open/non-draft/`main` checks the
   code now enforces (`announce_setup_ready_usecase.py:118-120`; `validation_passed.py:38`). The builder
   disclosed the idle omission and said a correct-course clause is needed; no clause is in this commit.
   The row is the contract a later reviewer reads.

6. **[low] R1-15-4's "test both" is unmet.**
   `test_should_stop_polling_when_the_setup_pr_is_merged`
   (`test_announce_setup_ready_usecase.py:285`) covers `MERGED` through `run.pr` only. No test covers
   `CLOSED`, and no test covers the `_seen_open` branch (`:154-156`). The probe for finding 3 is the
   missing closed/no-`pr` case.

7. **[low] The partial-validation test is a tautology.**
   `test_should_pass_on_the_recorded_results_when_no_record_names_how_many_a_validation_owes`
   (`test_validation_passed.py:96`) repeats the first all-pass test with two results. It cannot fail
   for the "two of five" case the r1 finding named, because the rule has no expected count (the
   accepted limit). It documents the limit, but it pins no behavior.

8. **[low] `live_story_dev` has no direct rule test.**
   `test_live_session.py` imports `live_dev_session`, `live_lab_dev` and `is_live`; it never imports
   `live_story_dev`. The None/story case is covered only through the delivery test
   (`test_read_build_result_usecase.py`), so the pure rule's three branches (matching story, `None`
   entry, other Story) are not pinned where the rule lives.

9. **[low] The new idempotency test would pass without the `CF104` catch.**
   `RetryRecords.records` answers `self.seen`, which `append` never updates (`FakeRecords.append`
   writes `paths`; `test_read_build_result_usecase.py:172-186`), so the second pass sees `claimed` and
   calls `_write_building`; production sees `building` and never calls it. If `_write_building` stopped
   catching `FactoryError`, `execute_loop`'s per-Story `except (FactoryError, OSError)` (`:194-197`)
   would swallow it and the assertion `(1 move, 1 result)` would still hold. The test proves no
   duplicate, not the catch the name promises.

10. **[low] No test covers a failed cost reading.**
    `_write_building` catches `(FactoryError, OSError, LookupError)` around
    `RecordRunCostCommand` (`read_build_result_usecase.py:315-321`) and logs; the R1-15-6 row and report
    say "a refusal is logged and never hides the read", but only the success path is asserted
    (`test_should_take_a_cost_reading_after_the_building_move`). A change that let the reading's
    failure escape would fail no test.

## What was checked and held

- **R1-15-3:** `live_story_dev` requires `session.story_id == story_id` (`live_session.py:74-98`);
  `_pass` uses it (`read_build_result_usecase.py:208`) and `live_dev_session` keeps the wider answer for
  the dispatch guard (`dispatch_story_usecase.py:180`, `reconcile_runs_usecase.py:101`,
  `health_digest.py:95`). The `story_id=None` test reds when the wider rule is used.
- **R1-15-4 (draft/base):** the announce requires `OPEN`, the validated head, `not is_draft`, base
  `main` (`announce_setup_ready_usecase.py:118-120`); both new tests fail on a mutant that drops the
  terms.
- **R1-15-5:** the Stop hook reads no push log for a `building` run and one for a `claimed` run
  (`execute`, `:166`); the two tests assert `0` and `1` reads.
- **R1-15-6:** the runner's building move sends `RecordRunCostCommand(story, "building", request_id)`;
  the command class and the metering handler are the same the Agent path uses.
- **R1-15-7:** `find_pr` receives the push record's branch; `test_should_do_nothing_when_the_newest_push_names_another_sha`
  holds a push at another SHA and records no lookup.
- **R1-15-9:** the once-test asserts `Ready for you to merge into main.`
- The announce fires for `parked`, `reviewing` and `claimed` (`test_should_announce_when_the_dm_moved_…`),
  the Review Cycle send-back writes a new move and result (`…send_back_push_repeats_the_head`), the
  baseline is the newest claim, and the DM item is written once.
- The AC1 happy path and AC2 happy path are unchanged: 137 Story tests and the full 7070-test suite pass.
- The `_head` reuse test (`parked` run reads no `git rev-parse`) holds; the `git HEAD` ahead of the
  push fixture holds; the recorded setup branch is read.
- Not verified: the builder's mutants were not re-run (the tests were); UAT `TC-9.15-01` is the
  leader's; the live court's behaviour under findings 1–3 needs the VM run.
