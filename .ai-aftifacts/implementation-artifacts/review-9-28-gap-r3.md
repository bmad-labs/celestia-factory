# Story 9.28 — Verification Gap Review, round 3 (final)

Head: `92061a96` (range `dbaa1278...92061a96`). Lens: can each round-3 rule fail a test?
Model: deepseek-v4.1-flash, medium. Copy: `$TMPDIR/celestia-review-gap-9-28-r3` (detached
worktree), restored clean after every mutant.

## Verdict

FAIL. High 0. Medium 1. Low 0.

The four round-3 rules each die under a revert. Five of the six round-2 pin groups hold. One pin has
no test: the tick that closes a login Escalation whose `claude-login` problem is already gone. A
mutant that drops the open-record lookup passes all 298 tests in the touched modules.

## The four rules, reverted

Baseline on the clean copy, `92061a96`: 298 passed across
`test_handle_rate_limit_usecase.py`, `test_sum_meters_usecase.py`, `control/`,
`test_close_escalation_usecase.py`.

| Rule | Revert (mutant) | Result | Test that reddens |
| --- | --- | --- | --- |
| 1. Login failure pauses only while nothing is paused (`handle_rate_limit_usecase.py:119`) | `if state is None or not state.paused:` → `if state is None or state.pause_reason != REASON_LOGIN:` | 1 failed, 17 passed | `test_should_change_nothing_when_the_factory_is_paused_for_another_reason` (`test_handle_rate_limit_usecase.py:313`) |
| 2a. A runner pause keeps the reason already open (`pause_factory_usecase.py:69-71`) | `reason = terms.reason` (the pre-round-3 overwrite) | 2 failed, 10 passed | `test_should_keep_the_user_reason_when_a_runner_pause_comes_second` (`:156`), `test_should_keep_the_plan_reason_when_the_login_pauses_second` (`:213`) |
| 2b. A User pause always writes its own reason | drop `terms.scope == SCOPE or` | 1 failed, 11 passed | `test_should_overwrite_a_login_reason_when_the_user_pauses_during_it` (`:178`) |
| 3a. Login recovery resumes only when the pause is the login (`sum_meters_usecase.py:385`) | drop `or state.pause_reason != REASON_LOGIN` | 1 failed, 40 passed | `test_should_keep_the_user_pause_when_the_login_comes_back` (`test_sum_meters_usecase.py:811`) |
| 3b. Login recovery resumes only under `BudgetGuard.NORMAL` (`:387-389`) | delete the guard check | 1 failed, 40 passed | `test_should_keep_the_pause_when_the_budget_guard_is_still_on` (`:864`) |
| 4a. Cleanup runs whatever ended the pause (`:397-404`) | `_login_outage_open` reads the pause only | 2 failed, 39 passed | `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way` (`:838`) |
| 4b. `ResumeFactoryCommand` clears the pause (`resume_factory_usecase.py:50`) | `state = read_control(...)` (no clear) | 1 failed, 3 passed | `test_should_clear_the_pause_and_keep_the_holds_when_resume_runs` (`test_resume_factory_usecase.py:40`) |

Rule 2 is two clauses and both are pinned. Rule 4 is two clauses and both are pinned.

## Round-2 pins, re-checked under the single field

| Pin | Mutant | Result |
| --- | --- | --- |
| Outage key `runner:claude-login:<start>` (`handle_rate_limit_usecase.py:126`) | key by `now` instead of `started` | 3 failed: `:248` 20-failure, `:270` and `:286` precedence |
| Scope and reason literals (`:32-33`) | `SCOPE_LOGIN = "login"`, shorter reason | 1 failed: `:358` |
| Close failure does not block the resume (`sum_meters_usecase.py:376-378`) | remove the try/except | 2 failed: `:885`, `:911` |
| Remove failure does not block the resume (`:379-381`) | remove the try/except | covered by `:911` in the same mutant |
| `CF104` on a reused close id, retry idempotent (`close_escalation_usecase.py:135-140`) | drop the outcome comparison | 1 failed: `test_should_refuse_a_close_request_id_reused_with_another_outcome` (`test_close_escalation_usecase.py:255`) |
| Rate-limit twin of the login precedence (`sum_meters_usecase.py:344`) | drop `state.pause_reason != RATE_LIMIT_REASON` | 1 failed: `test_should_leave_a_user_pause_alone_when_the_rate_limit_reset_has_passed` (`:488`) |
| Escalation found by its opening record (`:375`) | drop `self._open_login_request_id() or` | **41 passed — no test fails** |

## Findings

### Medium — the retry that closes a login Escalation after its health problem is gone is untested

- **Changed surface:** `sum_meters_usecase.py:375`
  `key = self._open_login_request_id() or f"{OUTAGE_KEY}{self._outage_start(now):{DIGEST}}"`. The
  open-record lookup is what lets the next tick close a login Escalation when the `claude-login`
  problem has already been removed and the pause is gone or is another reason.
- **Impacted consumer or site:** `_release_claude_login` on the meter tick, reached from
  `tests/uat`-free unit path `sum_meters_usecase.py:357`; in production every tick that sees the open
  escalation at `_login_outage_open()` (`:397-404`).
- **Existing test evidence:** none of the tests that open a login Escalation cover a second tick.
  `grep -rln "claude-login" --include="test_*.py" runtime tests` finds seven files. Every test that
  seeds `_open_login_escalation` (`test_sum_meters_usecase.py:685`, `:811`, `:838`, `:885`) also seeds
  the health problem, so the fallback key from `_outage_start` equals the opening key and the mutant
  is invisible. `test_should_resume_anyway_when_the_escalation_does_not_close` (`:885`) fails the
  close once and asserts one tick only: it never checks that the next tick closes issue 57.
  `test_runner_app.py` has no retry case.
- **Missing verification:** a two-tick assertion: tick 1 closes with a GitHub failure, the problem is
  removed, the pause is cleared; tick 2 with a healthy GitHub closes issue 57 exactly once and posts
  the comment once.
- **Demonstration:** replace `:375` with the fallback key only. All 41 tests in
  `test_sum_meters_usecase.py` pass. A scratch two-tick test I wrote in the copy passes on
  `92061a96` (`github.closed == [57]`) and fails on the mutant (`[] == [57]`), because
  `_outage_start` returns `now` or the pause minute, which differs from the opening minute
  `runner:claude-login:2026-11-02T09:12`.
- **Consequence:** if the first close fails (GitHub down) or a manual resume clears the pause before
  the tick, and the health problem goes with it, the Escalation is never closed. `_login_outage_open`
  keeps answering true, so each tick retries a key that no record holds: the comment is never
  posted, the issue stays open, and the Factory pays one `claude auth` read per tick for the life of
  the repo. No test catches it.
- **Disposition:** `patch` — add
  `test_should_close_the_escalation_on_the_next_tick_when_the_first_close_failed` to
  `test_sum_meters_usecase.py`, beside `:885`, using the existing `_target`, `_open_login_escalation`
  and `FakeGitHub(close_error=...)` helpers.

## Restore evidence

Each mutant was reverted with `git checkout -- <path>` before the next one. Final state of the copy:
`git status --short` empty, `git rev-parse HEAD` = `92061a9688cd6a28a7adfd437354e05c37eb0abe`,
`git diff --stat 92061a96` empty. No product file outside the copy was touched. No UAT run, no VM,
no planning edit.
