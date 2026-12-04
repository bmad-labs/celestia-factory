# Review — Verification Gap Finder, Round 2, Story 9.4

- Object: `git diff 52d9c01f..470d9b84` on `feat/9-4-setup-story-reaches-main` (head `470d9b84`).
  Context range `48d90174..470d9b84`.
- Story: `epics.md:2298-2322`; AC1–AC5; AD-23, AD-7, AD-6.
- Lens: verification gaps only. Every test below was read at the reviewed commit.
- Round-1 rows: not re-reported unless the new test is still weak (U5 and U7 are called out).
- Gates run at `470d9b84`: `pytest -q` **6230 passed, 0 failed, 502.22 s**; `pytest --collect-only -q`
  collects **6230**. No skip and no deselection.

## Answers to the checks

1. **Do the 15 test changes fail when their fix is reverted?** There are 14 new test functions and one
   modified test (`test_should_write_the_result_when_a_setup_branch_and_pr_hold_head`, `snapshots=`
   added). The 12 tests that pin a code change in this commit all fail when that code is reverted:
   retry (U1), quick-flow (U4), third file (U7), unreadable history (U9), worktree reuse (U6), duplicate
   slug (U5), grade base (U3), recorded setup branch ×2 (U9), own spec ×2 (U2), `branch_is_ours` (U9).
   The other two (`test_should_use_a_distinct_escalation_id…`, `test_should_add_the_story_worktree…a_fix_story…`)
   pin behaviour already in `52d9c01f`; they fail under the mutation they target (constant request id;
   `fix` treated as setup), so they are valid guards, not regression tests of this commit.
   The 15th change is the modified pre-existing happy-path test at
   `test_read_build_result_usecase.py:1438`. It does **not** fail when the reader code is reverted: its
   branch is the recorded one, which the old “any `setup/*`” rule also accepts. It fails only when its
   own `snapshots=` injection is removed under the new rule. The new refusal test at `:1484` is the one
   that fails on revert.
2. **AC3's retry test and the canonical `request sync-staging` id:** no. The retry test calls
   `retry.execute(SyncStagingCommand())` at `test_sync_staging_handler.py:1513`. The canonical action is
   `ExecuteRequestUseCase` action `sync-staging` (`execute_request_usecase.py:409-420`). See L1.
3. **AC2 push accepts the recorded setup branch, not any setup branch:** yes.
   `test_should_push_the_recorded_setup_branch_when_a_setup_storys_worktree_owns_it`
   (`test_push_own_branch_usecase.py:214`) accepts the recorded branch, and
   `test_should_refuse_cf206_when_a_setup_worktree_pushes_another_setup_branch` (`:232`) expects `CF206`
   for `setup/other-workflow` against a record that says `setup/ci-workflow`. The pair fails if push
   accepts any `setup/*`.
4. **AC5 feature Story path and PR base:** path yes — `test_should_add_the_story_worktree_from_the_claim_sha_when_a_story_is_claimed`
   (`test_dispatch_story_usecase.py:185`, default `kind="feature"`); `fix` is added by the new test at
   `:999`. PR base yes, indirectly — `_grade_base` maps every non-`main` base to `staging`
   (`execute_request_usecase.py:657`), the story-PR shape refuses `base_branch="main"`
   (`test_execute_request_usecase.py:4517`), and the diverged-staging setup test bounds the new branch.
   No gap found.
5. **Is the record's count 6230?** The full suite at `470d9b84` passed **6230** with 0 failed, so
   `report-build-9-4.md:82` is accurate. The Story record's own gate table still says 6216
   (`spec-9-4-a-setup-story-reaches-main.md:121`); see Other findings.
6. **Is the UAT label honest?** It does not overclaim: `NOT RUN` in the plan row, the spec, the case and
   the report. The case's `Control YES` / `Observation YES` harness gate contradicts the plan's
   `BLOCKED` legend for a live-turn case; see Other findings.

## Findings

### M1 — The only production wiring of the snapshot store into the build-result read has no test

- **Severity:** medium.
- **Changed surface:** `runtime/celestia/apps/runner_app.py:747`
  `            snapshots=snapshots,` passed to `ReadBuildResultUseCase`. The reader treats a missing store
  as “no record”: `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:348-349`
  `if self._snapshots is None:` / `return None`, which makes
  `:328` `if not branch_is_ours(story_id, branch, self._recorded_setup_branch(worktree)):` refuse every
  `setup/` branch.
- **Impacted consumer:** the runner loop entry `delivery.build-result` (`test_runner_app.py:368` and
  `:479`), which builds the one production `ReadBuildResultUseCase` at `runner_app.py:735`. A grep for
  `ReadBuildResultUseCase(` returns only `runner_app.py:735` and the two test constructors at
  `test_read_build_result_usecase.py:231` and `:1176`.
- **Existing test evidence:** the three setup read tests inject the store directly — the modified
  `test_should_write_the_result_when_a_setup_branch_and_pr_hold_head`
  (`test_read_build_result_usecase.py:1438`) and the new
  `test_should_write_the_result_when_a_recorded_setup_branch_matches_the_worktree` (`:1466`) and
  `test_should_write_no_result_when_a_setup_branch_is_not_the_recorded_one` (`:1484`) pass
  `snapshots=_setup_snapshots(...)`. `_case` defaults `snapshots=None` (`:226`). No `test_runner_app`
  test drives a build result for a setup worktree: grep `setup` in `test_runner_app.py` finds no test;
  the nearest is `test_should_answer_the_worktree_list…` (`:1762`), which only reads the list.
- **Missing verification:** a runner-level check that the built `delivery.build-result` entry writes one
  `run.build-result` for a `kind: setup` worktree whose `worktrees.json` entry names
  `setup/<slug>`.
- **Demonstration:** delete `snapshots=snapshots,` from `runner_app.py:747`. Every test still passes,
  because the use-case tests construct the reader with the store themselves. In production the reader
  then sees `self._snapshots is None`, `_recorded_setup_branch` answers `None`, and `_pr_at_head`
  returns `False` for every setup branch: the Story stays `building` and no result reaches the App
  Validator. The suite stays green.
- **Consequence:** a future edit of the composition root silently turns AC3's build-result proof off
  for setup Stories only.
- **Disposition:** `patch` — in `test_runner_app.py`, seed `home.factory_root/worktrees.json` with a
  `kind: setup` entry, seed a `building` run on that worktree with an open PR at HEAD, run the built
  `delivery.build-result` entry, and assert one `run.build-result`.

### L1 — AC3's retry test bypasses the canonical `request sync-staging` action

- **Severity:** low.
- **Changed surface:** `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:1513`
  `    retry.execute(SyncStagingCommand())`. The documented retry is the DM action:
  `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:415`
  `        self._bus.execute(SyncStagingCommand())`, answered with
  `f"sync-staging:{head}"` (`:419`).
- **Impacted consumer:** the Delivery Manager's `celestia request sync-staging` after the `CF609`
  Escalation recommends it.
- **Existing test evidence:** `test_should_run_the_sync_again_when_the_delivery_manager_requests_sync_staging`
  (`test_execute_request_usecase.py:5773`) crosses the canonical boundary, but its `_world()` has
  `main == staging` and no refusal; it checks the action id and the request-done record only. The new
  retry test never constructs a request. Round-1 F8 (a refused request records `request.done`) is still
  open and was not in the triage.
- **Missing verification:** a refused sync, then `ExecuteRequestUseCase` with action `sync-staging`, then
  one `request.done` **and** the `done` commit on `staging`.
- **Demonstration:** `_sync_staging` could answer a success record after the bus raises (the docstring
  promises the `CF` code), or the action could route to a different command after a conflict; both tests
  pass while the DM reads success from a refused retry. The handler-level retry test still passes.
- **Consequence:** the one user-facing retry can look successful when it did not sync.
- **Disposition:** `patch` — drive the retry test through `ExecuteRequestUseCase` with
  `_sync_request()` instead of calling the handler, and assert the `done` commit and the request record.

### L2 — The duplicate-slug test uses two identical titles, so a title-equality check passes

- **Severity:** low.
- **Changed surface:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:166`
  `if other.id != story.id and other.kind == SETUP and slug_of(other.title) == slug`.
- **Impacted consumer:** the `setup/<slug>` branch identity (AD-7). The realistic collision is two
  **different** titles that slugify the same, e.g. `slug_of("Set up CI!") == slug_of("Set up CI") ==
  "set-up-ci"` (verified by running the rule).
- **Existing test evidence:** `test_should_refuse_a_second_setup_story_when_two_titles_share_one_slug`
  (`test_dispatch_story_usecase.py:984-985`) creates both Stories with `_story(...)`, whose default title
  is the same `TITLE`; it never exercises `slug_of` on two different titles.
- **Missing verification:** a second Setup Story whose title differs but whose slug equals the first.
- **Demonstration:** replace `slug_of(other.title) == slug` with `other.title == story.title`. The new
  test still passes because both titles are identical; two differently punctuated titles still share
  `setup/<slug>`, the exact defect U5 fixed.
- **Consequence:** the shared-branch collision ships for the realistic input.
- **Disposition:** `patch` — give the second Story a title such as `"Set up CI!"` against `"Set up CI"`
  and assert `CF610`.

### L3 — The unreadable `worktrees.json` path has no test

- **Severity:** low.
- **Changed surface:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:352`
  `        except FactoryError, OSError:` around
  `:351` `            document = self._snapshots.read(WORKTREES)`.
- **Impacted consumer:** `_pr_at_head` at `:328`, called from `execute_loop` (`:289`) and `_ring_late`
  (`:379`). Neither call site wraps the read in its own `try`.
- **Existing test evidence:** both new read tests use `FakeSnapshots` with a valid document; no test
  makes `read` raise. `FakeSnapshots.read` (`modules/observing/usecases/fakes.py:111`) always returns a
  dict copy.
- **Missing verification:** a `worktrees.json` read that raises `OSError` or `FactoryError` yields “no
  setup record”, writes no result, and does not raise out of `execute_loop`.
- **Demonstration:** remove the `try` (or drop `OSError`) and the suite stays green; a corrupt or
  unreadable `worktrees.json` then raises through the loop instead of waiting.
- **Consequence:** one unreadable snapshot file can stop the build-result loop instead of one Story
  waiting.
- **Disposition:** `patch` — add a snapshot fake whose `read` raises, call `execute_loop`, and assert no
  result and no exception.

## Other findings

- **Record count disagrees with itself.** The Story record still says
  `.ai-aftifacts/implementation-artifacts/spec-9-4-a-setup-story-reaches-main.md:121`
  `| 3 | pytest | 6216 passed, 0 failed |`, while
  `report-build-9-4.md:82` says `pytest 6230`. The measured suite at `470d9b84` is **6230 passed**, so
  the report is right and the spec is stale. The spec's AC-to-test table also does not list the new
  retry, quick-flow, third-file, duplicate-slug, reuse or grade-base tests.
- **The third-file test's push assertion is vacuous.** `test_sync_staging_handler.py:1571`
  `    assert git.pushes == []` sits after a direct `target._done_on(...)` call (`:1565`); `_done_on`
  contains no push, so the line cannot observe a push. The raise is real; the "no push" claim is not
  observed at the caller. One `execute(SyncStagingCommand())` with the stray file would assert both.
- **Duplicated helper.** The 16-line `recorded_setup_branch` exists at
  `modules/github_writes/usecases/own_branch.py:49-67` and again at
  `modules/delivery/usecases/read_build_result_usecase.py:343-360` (same `WORKTREES` constant, same
  loop). The two copies can drift; a shared rule would keep one answer.
- **UAT label.** `NOT RUN` is honest in that no text claims PASS: `tests/uat/test-plan.md:631`, the
  spec's Verification section, the case header and the report all say NOT RUN. But the case's harness
  gate says `Control YES` / `Observation YES`
  (`tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md:14`), while the plan legend reserves
  `BLOCKED` for a case that needs a live Claude Code turn at the User's cost (`test-plan.md:300`). This
  is round-1 F10; it was not triaged and is unchanged.
