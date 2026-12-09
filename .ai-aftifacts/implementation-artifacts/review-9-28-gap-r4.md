# Story 9.28 — Verification Gap Finder, round 4 (final)

Head read: `389764be` (`docs(9-28): record round 4 and the reset handover`). Range:
`92061a96...389764be`; code commits `5ce794b4` and `13cc84b8`. Model deepseek-v4.1-flash,
medium effort, fresh context. Read-only on product code: no product file edited, no commit, no
push, no VM, no `tests/uat/` edit, no planning edit.

Copy: `$TMPDIR/celestia-review-gap-9-28-r4/clean` (detached worktree at `389764be`). Mutants ran
there only and were restored after each run.

## Verdict

**FAIL.** High 0. Medium 1. Low 2.

Each of the four round-4 fixes fails a test when reverted. One sub-branch of fix 1 has no test:
the hold when the login state cannot be read at the rate-limit reset. Two low rows name a
defensive guard and a cost claim with no test.

## The four round-4 fixes, reverted

Baseline on the clean copy: 88 passed across `test_handle_rate_limit_usecase.py`,
`test_sum_meters_usecase.py`, `test_pause_factory_usecase.py`,
`test_record_decision_usecase.py`. The two rate-reset tests also pass alone.

| Fix | Revert (mutant) | Test | Result |
| --- | --- | --- | --- |
| 1. Plan pause hands over to the login at the reset (`sum_meters_usecase.py:365-373`) | Delete the `if login_known:` block, restoring the round-3 resume | `test_should_hand_the_plan_pause_to_the_lost_login_when_the_reset_arrives` (`test_sum_meters_usecase.py:877`); `test_should_keep_the_plan_pause_as_a_login_pause_when_the_reset_arrives_logged_out` (`test_runner_app.py:1780`) | RED: 2 failed. App: `KeyError: 'pause_reason'` at `test_runner_app.py:1816` (the Factory resumed) |
| 1b. The handover replaces the plan reason (`sum_meters_usecase.py:371`) | Drop `replace_existing=True` | same two tests | RED: 2 failed. App: `assert 'The plan rat...or the reset.' == 'Claude Code ...estia login`.'` at `:1816` |
| 2. One time source for the key (`handle_rate_limit_usecase.py:121`) | `self._health.add(..., started)` → `..., now` | `test_should_take_the_outage_start_from_the_pause_when_no_problem_is_open` (`test_handle_rate_limit_usecase.py:286`) | RED: 1 failed. Keys `{09:05, 09:12}`; expected `{09:05}` |
| 3. The close comment says what happened (`sum_meters_usecase.py:397`) | `outcome = LOGIN_RESUMED if paused_login else LOGIN_STILL_PAUSED` → `outcome = LOGIN_RESUMED` | `test_should_keep_the_user_pause_when_the_login_comes_back` (`test_sum_meters_usecase.py:821`) | RED: 1 failed at `:846`; `[(57, False)] != [(57, True)]` for `LOGIN_STILL_PAUSED` |
| 4a. The login recovery clears the pause while a guard holds (`sum_meters_usecase.py:406`) | Put the `budget.guard is not BudgetGuard.NORMAL` gate back before the resume | `test_should_clear_the_login_pause_when_the_budget_guard_still_holds` (`test_sum_meters_usecase.py:903`) | RED: 1 failed at `:919`; `[] == [ResumeFactoryCommand()]` |
| 4b. The keep option is matched inside the words (`record_decision_usecase.py:116-117`) | Restore the exact-sentence comparison | `test_should_write_a_user_pause_when_the_answer_wraps_the_keep_option` (`test_record_decision_usecase.py:373`) | RED: 1 failed at `:392`; `ValueError: not enough values to unpack (expected 1, got 0)` |

Also re-ran the close-retry pin committed in `5ce794b4`: drop `self._open_login_request_id() or`
from `sum_meters_usecase.py:396`; `test_should_close_the_escalation_by_its_recorded_key_when_the_first_close_failed`
(`:966`) reddens at `:991` with `([], []) == ([], [57])`.

## Requested checks

- **The rate-limit test asserts the status line, not only a command list.** The app test reads the
  real status through `control.status` and asserts three things:
  `test_runner_app.py:1816` `pause_reason == REASON_LOGIN`, `:1818` `first.startswith("Paused.")`,
  `:1819` `first.endswith(REASON_LOGIN)`. A status-only mutant
  (`status_summary.py:77` `_reason_is_new` → `return False`) reddens that test at `:1819` with
  `'Paused. No Agent runs yet.'.endswith(...)` → False. The status assertion is live.
- **The one-key test varies the failure minute.** `NOW` is `09:12:30`
  (`test_handle_rate_limit_usecase.py:30`); the second target runs at `09:40` (`:297`); the pause
  started at `09:05` (`:290`). The revert in row 2 produces the two keys `09:05` and `09:12`, so the
  varied minute is what catches it. The report says "eleven minutes apart"; the real gap is 28
  minutes. The test does what the report claims; the prose duration is wrong.

## Findings

| # | Severity | One line |
| --- | --- | --- |
| M1 | Medium | The unreadable-auth hold at the rate-limit reset has no test; a mutant that resumes on `None` passes 61 tests |
| L1 | Low | The `DEFAULT_PAUSE_REASON` guard on `replace_existing` has no test; dropping it passes 271 tests |
| L2 | Low | "One auth read per tick" is pinned on the login path only; a second read on the rate path passes 61 tests |

### M1 — the unreadable auth hold at the rate-limit reset has no test

- **Changed surface:** `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:366-368`
  `if login_status is None:` → log and `return False`. This is the new hold when
  `claude auth status` cannot be read as the plan wait ends.
- **Impacted consumer or site:** `_release_rate_limit` (`sum_meters_usecase.py:346`), reached from
  the meter tick at `sum_meters_usecase.py:129` when `budget.json` says `rate-limited`, the reset
  has passed, and `control.json` holds the rate-limit reason.
- **Existing test evidence:** `test_should_keep_the_pause_when_the_auth_status_does_not_read`
  (`test_sum_meters_usecase.py:777`) seeds a login pause and no ended rate limit, so
  `_release_rate_limit` returns at `:355`. The only other auth-error test
  (`test_handle_rate_limit_usecase.py:238`) is the StopFailure path. No test in the repo seeds
  `guard: rate-limited` together with `FakeAuth(error=...)`; `grep -rn "FakeAuth(error"` finds only
  those two tests, and neither reaches `:366`.
- **Missing verification:** a test with `budget.json` `guard: rate-limited`,
  `rate_limited_until` in the past, `control.json` paused with `RATE_LIMIT_REASON`, and
  `FakeAuth(error=FactoryError(ErrorCode.UNKNOWN))`. It asserts no `ResumeFactoryCommand` and a
  pause that stays (or hands to the login reason).
- **Demonstration:** replace `:366-368` with `if login_status is not None and not
  login_status.logged_in:` so `None` falls through to the resume. All 61 tests in the two metering
  files pass. No test fails.
- **Consequence:** if the auth read fails on the one tick where the plan pause ends while the login
  is in fact lost, the Factory resumes. Every turn then fails and `celestia status` says
  `Running.` — the N4 symptom this Story removes. This is the same H1 path, reached through the
  unreadable branch instead of the `logged_in: false` branch.
- **Disposition:** `patch` — add
  `test_should_hold_the_plan_pause_when_the_login_state_does_not_read_at_the_reset` beside
  `test_sum_meters_usecase.py:877`, using the same `_login_control(reason=RATE_LIMIT_REASON)` and
  `_budget_document(...)` setup with `FakeAuth(error=FactoryError(ErrorCode.UNKNOWN))`; assert
  `not any(isinstance(command, ResumeFactoryCommand) ...)` and the pause still holds.

### L1 — the User-reason guard on `replace_existing` is untested

- **Changed surface:** `runtime/celestia/modules/control/usecases/pause_factory_usecase.py:74-75`
  `or terms.replace_existing and state.pause_reason != DEFAULT_PAUSE_REASON`.
- **Impacted consumer or site:** the pause writer, entered through `PauseFactoryHandler:18`.
- **Existing test evidence:** `test_pause_factory_usecase.py` has the User-versus-runner cases
  (`:156`, `:178`) but none constructs `PauseTerms(..., replace_existing=True)` over a User pause.
  Dropping `and state.pause_reason != DEFAULT_PAUSE_REASON` passes all 271 tests in
  `modules/control` and `test_sum_meters_usecase.py`.
- **Missing verification:** a unit case with `pause_reason == "User asked"` and
  `PauseTerms("claude-login", ..., replace_existing=True)`; assert the reason stays `User asked`.
- **Demonstration:** the mutant passes 271 tests, so a future caller that sets `replace_existing`
  while a User pause is open would overwrite the User's reason and no test would fail.
- **Consequence:** no current production caller reaches it (`sum_meters_usecase.py:371` is guarded
  by `state.pause_reason == RATE_LIMIT_REASON`). The rule is defensive and its docstring claims it;
  the clause is unpinned.
- **Disposition:** `patch` — one unit case beside `:178`, or accept it as defensive and say so.

### L2 — the one-read claim is pinned on the login path only

- **Changed surface:** `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:415-423`
  `_login_state` is the single auth read of the tick.
- **Impacted consumer or site:** the rate-reset path at `:129` → `_release_rate_limit`.
- **Existing test evidence:** `test_should_read_the_auth_status_once_when_one_tick_runs_paused_for_the_login`
  (`test_sum_meters_usecase.py:797`) covers the login pause only. A mutant that reads the auth a
  second time inside `_release_rate_limit` passes all 61 metering tests.
- **Missing verification:** an `auth.statuses == 1` assertion in the handover test at `:877`.
- **Demonstration:** the second read passes 61 tests; the cost claim is unverified on the rate path.
- **Consequence:** one extra `claude auth` call on the single reset tick. Cost only; no wrong state.
- **Disposition:** `defer` — add the count to the handover test if the thread is touched again.

## Restore evidence

Every mutant was reverted with `git checkout -- <path>` before the next one. Final state of the
copy:

- `git status --porcelain` → no lines.
- `git diff --stat 389764be` → no lines.
- `git rev-parse HEAD` → `389764be958fb70826521ea2b420d4016f2394ef`.
- `test_should_hand_the_plan_pause...` and the app handover test → 2 passed after restore.

No product file outside the copy was touched. No VM. No UAT run. No planning edit.

## What was verified, and what was not

Verified: the four fix reverts with the named red test, the `replace_existing` and status-line
sub-mutants, the close-retry pin, the one-key minute variation, the M1 mutant, and the clean
restore.

Not verified: the four repo gates and the full suite at `389764be` (the verifier owns them); the
live UAT `TC-9.28-01`.
