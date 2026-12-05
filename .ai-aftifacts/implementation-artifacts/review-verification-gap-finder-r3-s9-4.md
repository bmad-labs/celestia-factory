# Review — Verification Gap Finder, Round 3, Story 9.4

- Object: `git diff 470d9b84..4cfa0bbd` on `feat/9-4-setup-story-reaches-main` (head `4cfa0bbd`).
  Context range `48d90174..4cfa0bbd`.
- Lens: verification gaps only. Every test below was read at `4cfa0bbd`.
- The prompt names `triage-9-4-r2.md`; no such file exists at `4cfa0bbd`. The round-2 source used here is
  `.ai-aftifacts/implementation-artifacts/review-verification-gap-finder-r2-s9-4.md` (M1, L1, L2, L3)
  plus `report-verify-9-4-r2.md` (F1–F4). A fixed row is not re-reported unless its new test is weak.
- Method: read every changed production path and its tests, then ran each new test in a detached export
  of `4cfa0bbd`, reverted the fix for that test, and ran it again. The export was clean after every run.

## Gates and counts

- `pytest --collect-only -q` at `4cfa0bbd`: **6241 tests collected**. This matches
  `report-build-9-4.md:103-104` ("pytest 6241 passed … 11 new tests, from 6230"). The arithmetic is 13
  new test functions minus 2 renamed ones = +11.
- The 13 new/changed test functions all pass at head: `13 passed in 25.18s`.

## Revert matrix for the new tests

One fix reverted per run.

| # | Test | Reverted fix | Result |
| --- | --- | --- | --- |
| 1 | `test_runner_app.py:1611` inject snapshot store | drop `snapshots=snapshots,` from the runner | RED |
| 2 | `test_sync_staging_handler.py:1660` no-colon subject | `mentions_story` accepts only `<id>:` | **GREEN (gap V1)** |
| 3 | `test_sync_staging_handler.py:1681` plan title changed | drop the `_branch_content_merged` fallback | RED |
| 4 | `test_sync_staging_handler.py:1707` old subject, no merge | whole-history range (`None..head`) | RED |
| 5 | `test_sync_staging_handler.py:1733` malformed `worktrees.json` | `load_worktrees` stops catching `ValueError` | RED |
| 6 | `test_dispatch_story_usecase.py:990` duplicate recorded branch | skip `_check_setup_branch` | RED |
| 7 | `test_dispatch_story_usecase.py:1029` malformed `worktrees.json` | `load_worktrees` stops catching `ValueError` | RED |
| 8 | `test_execute_request_usecase.py:5818` setup grade base `main` | force `base_name = STAGING_BRANCH` | RED |
| 9 | `test_execute_request_usecase.py:5867` DM `sync-staging` retry | remove `SYNC_STAGING` from `BUILT_ACTIONS` | RED |
| 10 | `test_read_build_result_usecase.py:1502` missing record waits | return `False` instead of `None` | RED |
| 11 | `test_read_build_result_usecase.py:1523` malformed record keeps pass | `load_worktrees` stops catching `ValueError` | RED |
| 12 | `test_github_writes.py:255` setup worktree, story branch | restore the old "story branch wins" rule | RED |
| 13 | `test_push_own_branch_usecase.py:252` setup push, story branch | restore the old "story branch wins" rule | RED |

**12 of 13 red; #2 is green.** That is the one test that does not fail when its fix is reverted.

## Answers to the six checks

1. **Do the 11 new tests fail on revert?** No. 10 of the 11 net-new tests red; the no-colon subject test
   (#2) stays green. The two renamed tests (#6, #8) and the two X1 rule/push tests (#12, #13) also red.
2. **Setup-branch gate test: real record and `story/` push?** Yes.
   `test_should_refuse_cf206_when_a_setup_worktree_pushes_a_story_branch`
   (`test_push_own_branch_usecase.py:252`) builds the record at `:198` with
   `"kind": "setup", "branch": "setup/ci-workflow"`, pushes `story/0-1-login`, and expects `CF206`.
   The rule test at `test_github_writes.py:255` covers the same rule directly. Both red on revert.
3. **Identity test with a `4-2 …` title?** Only one test uses the space form:
   `test_sync_staging_handler.py:1662`
   `origin, first = _setup_origin(tmp_path, subject="4-2 Set the stack commands (#7)", sprint_text=_sprint())`.
   It does not prove the match (V1). No test covers the documented boundary
   `setup_worktree.py:64` "`4-20 …` is another Story".
4. **Canonical retry test: `celestia request sync-staging`?** Yes at the repo's unit boundary.
   `test_should_write_the_setup_done_when_the_delivery_manager_requests_sync_staging`
   (`test_execute_request_usecase.py:5867`) drives `ExecuteRequestUseCase` with
   `_sync_request()` → action `"sync-staging"` (`:5770-5771`), the use case behind the CLI command, not
   the handler. It asserts `CF609` → accepted → `status: done` on `staging`. Red when the action is
   unbuilt (matrix #9). No gap.
5. **Record count 6,241?** The measured count is 6241, and `report-build-9-4.md:103` says 6241. The
   Story record still says 6216 (`spec-9-4-a-setup-story-reaches-main.md:123`) and its AC-to-test table
   still lists only the pre-fix tests. X8's "counts and test list are corrected" is only half done; see
   R1.
6. **UAT label honest?** The status word is honest — `tests/uat/test-plan.md:631`,
   `TC-9.4-01…md:7` and the build report all say `NOT RUN`, and no text claims PASS. The case's harness
   gate is not honest under the plan's own legend (`test-plan.md:300` makes a live-turn case
   `BLOCKED`), and the gate says `Control YES` / `Observation YES` (`TC-9.4-01…md:14`); see U1.

## Findings

### V1 — The no-colon subject test passes when the subject match is reverted (medium)

- **file:line:** `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:1660`
  and `:1673-1675`
  `snapshots=FakeSnapshots(` / `{"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}`.
- **Changed surface:** `runtime/celestia/shared/domain/rules/setup_worktree.py:66`
  `return subject.startswith((f"{story_id}:", f"{story_id} "))`.
- **Gap:** the test gives the handler both a `4-2 ` subject **and** a `setup/stack` record. In
  `_write_setup_done` (`sync_staging_handler.py:271-278`) the subject is false with the revert, but
  `_branch_content_merged` is still true because `main` holds the branch's `config/stack.toml`. The
  `done` is written by the fallback, so the assertion passes. The space-form subject is therefore
  unverified anywhere: grep for `4-2 Set` in `runtime/celestia/**/test_*.py` returns this one test only,
  and grep for `4-20` returns none.
- **Demonstration:** change `mentions_story` to `subject.startswith(f"{story_id}:")`; the named test
  **passes** (measured). Change the test to drop `"worktrees.json": _setup_record()`; the test then
  passes at head and **fails** with that mutation (measured).
- **Consequence:** a regression that drops the space form — or that matches `4-20` for Story `4-2` —
  ships green. The documented canonical title (`github.md:74`) can stop matching.
- **Smallest closing test:** remove `worktrees.json` from the snapshots in this test so only the
  subject can prove the merge, then keep `status: done`. Add one table row for
  `mentions_story("4-20 title", "4-2") is False`.

### V2 — The `_branch_content_merged` read-fault guard has no test (medium)

- **file:line:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:306`
  `        except (FactoryError, OSError) as error:`, and `:281` `def _branch_content_merged`.
- **Changed surface:** the docstring promises "a read fault answers False and the next sync or the
  request retry reads again" (`:285-288`). The guard wraps `ref_sha`, `merge_base`, `changed_paths` and
  `file_at`.
- **Existing test evidence:** the four new sync tests use real git repos
  (`_setup_origin`, `_merge_setup_to_main`) and never make a git read raise. Mutation: replace the
  `except (FactoryError, OSError)` at `:306` with `except ZeroDivisionError`; the five setup sync tests
  still report `5 passed, 65 deselected` (measured). No other test reaches this method (grep for
  `_branch_content_merged` in `test_*.py`: none).
- **Gap:** a `FactoryError`/`OSError` from a git read during the content proof is unverified. Removing
  the guard — or narrowing it — is not caught by any test.
- **Demonstration:** with the guard removed, a transient `ref_sha`/`merge_base` fault raises out of
  `_write_setup_done` after the merge has already happened; `_merge_and_push` refuses and the one push
  never runs. The suite stays green.
- **Consequence:** one unreadable git object refuses a sync the design says should wait and retry.
- **Smallest closing test:** in `test_sync_staging_handler.py`, use a `RecordingGit` whose
  `merge_base(..., "refs/remotes/origin/setup/stack")` raises `FactoryError`, with a worktrees record and
  no subject match; assert `staging` still pushes once and the spec stays `ready-for-dev` (no raise).

### V3 — The `load_worktrees` `OSError` branch is unverified (low)

- **file:line:** `runtime/celestia/shared/domain/rules/setup_worktree.py:26`
  `    except (OSError, ValueError) as error:`.
- **Existing test evidence:** every malformed-file test injects `error=ValueError("torn")`
  (`test_sync_staging_handler.py:1742`, `test_dispatch_story_usecase.py:1035`,
  `test_read_build_result_usecase.py:1530`). No test raises `OSError` (permissions, directory in place of
  the file). Narrowing the catch to `ValueError` leaves all of them green.
- **Gap:** the "unreadable file" half of "absent, unreadable or malformed" has no test.
- **Demonstration:** replace `(OSError, ValueError)` with `ValueError`; the suite stays green, and an
  `OSError` read then stops the sync/dispatch/loop path the design says must wait.
- **Consequence:** a locked or replaced `worktrees.json` can raise out of the guard instead of waiting.
- **Smallest closing test:** one case per caller is not needed; add one to
  `test_read_build_result_usecase.py` beside `:1523` with `NamedSnapshots({}, error=OSError("locked"))`
  and assert no result and one warning. This closes the shared helper for all three callers.

### R1 — X8's count and test-list correction did not reach the Story record (low)

- **file:line:** `.ai-aftifacts/implementation-artifacts/spec-9-4-a-setup-story-reaches-main.md:123`
  `| 3 | pytest | 6216 passed, 0 failed |`, and the `## AC to test` table at `:53-71`.
- **Gap:** the measured suite is 6241 (collect-only, this review), and `report-build-9-4.md:103` says
  6241. The record still says 6216 and its AC-to-test table still names only pre-fix tests; none of the
  13 new functions from round 2 or round 3 are listed. X8's own text claims "the counts and test list
  are corrected" (`report-build-9-4.md:101`), which the record contradicts.
- **Consequence:** the handoff record tells a reader the suite size and coverage are older than they are.
- **Smallest closing change:** set line 123 to `6241 passed, 0 failed` and add the new test names to the
  AC-to-test rows. This is a record edit, not a test.

### U1 — The UAT status word is honest, the harness gate is not (low)

- **file:line:** `tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md:14`
  `**Harness gate**: Control YES — the agent drives the real `celestia` CLI, the runner socket and the court. Observation YES`.
- **Gap:** the plan's legend (`tests/uat/test-plan.md:300`) gives `BLOCKED` to a case that "needs a live
  Claude Code turn at the User's cost". This case needs a real Dev turn and the User's merge, yet it is
  labelled `NOT RUN` (`test-plan.md:631`, case `:7`). `NOT RUN` means "runnable, not yet run"; the case
  is not runnable without the court. No text claims PASS, so the status word does not overclaim a result,
  but the category and the `Control YES` / `Observation YES` gate overclaim readiness.
- **Consequence:** a reader can schedule this case expecting it to run like a local case.
- **Smallest closing change:** mark the case and its plan row `BLOCKED` with the live-turn reason, or
  change the gate to name the missing live court.

## Other findings (not verification gaps)

- **The round-2 M1 test is white-box.** `test_should_inject_the_snapshot_store_into_the_build_result_read`
  (`test_runner_app.py:1611-1620`) asserts
  `isinstance(controller._read_build_result._snapshots, JsonSnapshotRepository)` through
  `target.server._methods["hook.stop"].__self__`. It does red when the kwarg is dropped (matrix #1), so it
  closes the reported regression, but it does not drive a setup worktree through the runner's
  `delivery.build-result` entry. A future composition-root change that keeps a non-`None` store of the
  wrong shape is caught; a behaviour change in the read is not.
- **The duplicate-slug test's revert reds through another error.** With `_check_setup_branch` removed,
  `test_dispatch_story_usecase.py:990` fails on `CF604` ("the work clone has no `origin/main`") before
  reaching a successful dispatch. The test still reds, but the red does not observe the `CF610` path it
  names; the assertion on `PLAN_INVALID` is what makes the check visible at head.
- **`_branch_content_merged` can false-negative after a later edit.** It compares the branch tip to
  `main` at every changed path (`sync_staging_handler.py:299-304`). If another commit edits one of those
  paths after the merge, the comparison fails. The subject path can still prove the merge, so this is a
  behaviour risk, not a verification gap.

## Verdict

The round closes M1, L1, L2, L3 and X1–X7. X8 is half done: the retry test and the shared helper are in
place, the count is right in the build report but not in the Story record, and the record's test list is
stale. One new test (V1) does not fail when its fix is reverted, and one new guard (V2) has no test at
all. No product code was edited by this review.
