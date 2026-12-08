# Review 9.28 — verification gaps, round 1

Lens: is this covered by tests? Read at `63fe6f9d` (implementation `e8f9d909`, docs `63fe6f9d`).
Own copy: `$TMPDIR/celestia-review-gap-9-28/` from `git archive 63fe6f9d`. No VM, no product edit,
no planning edit. Baseline targeted run: 193 passed. All five mutated files restored, sha1 equal to
`git show 63fe6f9d:<path>`.

## Branch coverage — "which test fails if the line is wrong?"

| Branch | `file:line` | Killing test | Verdict |
| --- | --- | --- | --- |
| `authentication_failed` dispatches to the login path | `handle_rate_limit_usecase.py:81` | `test_should_pause_and_escalate_when_session_626137ce_fails_authentication_and_auth_status_is_logged_out` (`test_handle_rate_limit_usecase.py:192`) | covered |
| non-rate-limit, non-auth warning stays | `handle_rate_limit_usecase.py:83` | `test_should_pause_nothing_when_the_turn_failed_for_another_reason` (`:139`) | covered |
| auth read `FactoryError` arm | `handle_rate_limit_usecase.py:102` | `test_should_pause_nothing_when_the_auth_status_does_not_read` (`:234`) | covered for `FactoryError`; `OSError`/`ValueError` none |
| `loggedIn: true` does not pause | `handle_rate_limit_usecase.py:110` | `test_should_only_log_when_authentication_failed_but_auth_status_is_logged_in` (`:218`) | covered |
| pause skipped when already paused for the login | `handle_rate_limit_usecase.py:118` | `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times` (`:248`) | covered |
| pause sent during another pause reason | `handle_rate_limit_usecase.py:119` | `test_should_pause_again_when_the_factory_is_paused_for_another_reason` (`:280`) | covered |
| one `claude-login` health problem | `handle_rate_limit_usecase.py:120` | `test_should_write_one_claude_login_health_problem_when_the_login_is_lost` (`:267`) | covered |
| Escalation fields, exact question/option/recommendation/default | `handle_rate_limit_usecase.py:121-134` | `test_should_pause_and_escalate_...` (`:204-213`) | covered; the string literals come from imported constants (same shape as F2/F3) |
| outage key stable across failures | `handle_rate_limit_usecase.py:125` | `test_should_open_one_escalation_...` (`:262-263`) | **false pass** (F1) |
| outage start from health `since` | `handle_rate_limit_usecase.py:139-141` | `test_should_open_one_escalation_...` (`:262-263`) | **false pass** (F6) |
| outage start from `paused_at` | `handle_rate_limit_usecase.py:143-144` | none | untested (F6) |
| `_paused_for_login` reads `control.json` | `handle_rate_limit_usecase.py:147-150` | `:248` (already paused) and `:280` (other reason) | covered |
| `control.json` unreadable | `handle_rate_limit_usecase.py:155-157` | none | untested (F7) |
| resume gate reads only while paused for login | `sum_meters_usecase.py:370` | `test_should_not_read_auth_status_when_the_pause_is_the_users` (`test_sum_meters_usecase.py:716`) | covered |
| auth read error arm | `sum_meters_usecase.py:374` | `test_should_keep_the_pause_when_the_auth_status_does_not_read` (`:767`) | covered for `FactoryError` only (F7) |
| still logged out keeps the pause | `sum_meters_usecase.py:377` | `test_should_keep_the_pause_when_auth_status_is_still_logged_out` (`:747`) | covered |
| close key + close call | `sum_meters_usecase.py:379-381` | `test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again` (`:685`) | covered |
| close failure resumes anyway | `sum_meters_usecase.py:382-383` | none | untested (F4) |
| health removal failure resumes anyway | `sum_meters_usecase.py:386-387` | none | untested (F4) |
| resume command failure retries next tick | `sum_meters_usecase.py:390-392` | none | untested (existing shape) |
| one auth read per tick | `sum_meters_usecase.py:373` | `test_should_read_the_auth_status_once_when_one_tick_runs_paused_for_the_login` (`:787`) | covered |
| no restart on resume | `sum_meters_usecase.py:389` | `test_should_resume_without_a_restart_command_when_the_login_is_back` (`:799`) | covered |
| `close_resolved` retry hits `_closed_again` | `close_escalation_usecase.py:93-95` | `test_should_answer_the_first_close_when_the_cause_cleared_twice` (`test_close_escalation_usecase.py:197`) | covered |
| no opening record returns `None` | `close_escalation_usecase.py:96-98` | `test_should_close_nothing_when_no_escalation_holds_the_opening_request_id` (`:239`) | covered |
| agent-opened record refused | `close_escalation_usecase.py:100-103` | `test_should_refuse_an_escalation_an_agent_opened_...` (`:219`) | covered |
| comment + close + `escalation.closed` | `close_escalation_usecase.py:104-118` | `test_should_close_an_open_runner_escalation_with_a_comment_...` (`:171`) | covered |
| `_closed_again` `CF104` guard (kind/agent/escalation_id/outcome) | `close_escalation_usecase.py:124-135` | none | untested (F5) |
| digest names the `claude-login` check | `health_digest.py:319` | `test_should_report_check_claude_login_...` (`test_health_digest.py:527`) and `..._not_as_a_health_problem` (`:538`) | covered |
| status first line names the login (AC 2 pin) | `status_summary.py:65-77` | `test_should_name_the_lost_login_in_the_first_line_...` (`test_status_summary.py:74`) | covered |
| app-level AC 1 and AC 2 assertion | `runner_app.py:716-737,1165-1192` | `test_should_pause_escalate_and_name_the_login_...` (`test_runner_app.py:1615`) | covered |
| app-level AC 3, no restart | `runner_app.py:1165-1192` | `test_should_resume_without_a_restart_when_the_tick_sees_the_login_back` (`:1660`) | covered |

## Mutants (own, in the copy)

| Id | Mutation | Result | Killing test |
| --- | --- | --- | --- |
| M1 | Pause reason replaced by the rate-limit reason (`handle:119`) | KILLED | `test_should_pause_and_escalate_...`, `test_should_pause_again_when_...` |
| M2 | Digest always reports `health-problem` (`health_digest.py:319`) | KILLED | `test_should_report_check_claude_login_...`, `..._not_as_a_health_problem` |
| M3 | Resume no longer removes the health problem (`sum:385`) | KILLED | `test_should_resume_and_close_the_escalation_...` |
| M4 | Auth gate ignores the pause reason (`sum:402`) | KILLED | `test_should_not_read_auth_status_when_the_pause_is_the_users` and 4 rate-limit tests |
| M5 | `_closed_again` drops the outcome check (`close:130`) | SURVIVED | none |
| M6 | Failed close raises instead of resuming (`sum:383`) | SURVIVED | none |
| M7 | `_outage_start` drops the health-problem loop (`handle:139-141`) | SURVIVED | none |
| M8 | Auth read catches only `FactoryError` (`handle:102`) | SURVIVED | none |
| M9 | `_reason_is_new` always false (`status_summary.py:75-77`) | KILLED | `test_should_name_the_lost_login_in_the_first_line_...` |
| M10 | Escalation key uses the call time, not the outage start (`handle:125`) | SURVIVED | none |
| M11 | `SCOPE_LOGIN` literal changed to `"login"` (`handle:32`) | SURVIVED | none |
| M12 | `REASON_LOGIN` literal loses its full stop (`handle:33`) | SURVIVED | none |

## Findings

### F1 — the one-per-outage test passes when the key is the call time

- **Severity:** Medium (false-passing test).
- **Changed surface:** the Escalation request id `f"{OUTAGE_KEY}{started:{DIGEST}}"`, `handle_rate_limit_usecase.py:125`.
- **Impacted consumer:** `OpenEscalationCommand` dedupes by request id (`modules/help/usecases/open_escalation_usecase.py:59`); a per-call key opens one Escalation per failed turn.
- **Existing test evidence:** `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times` (`test_handle_rate_limit_usecase.py:248-264`) calls `execute` 20 times, but `_target` fixes the clock with `now=lambda: NOW` (`:65`), so every call would build the same key from `now` too.
- **Missing verification:** the clock never moves between the 20 calls; nothing asserts the key equals the *first* failure's minute.
- **Demonstration:** M10, `request_id=f"{OUTAGE_KEY}{now:{DIGEST}}"`, keeps all 193 tests green. In production `now` advances, so 20 failures across two minutes open two Escalations — the rule the story exists for.
- **Consequence:** the idempotence guarantee ships unverified; the regression passes review.
- **Disposition:** patch — make `now` advance one minute per call (or return `NOW + timedelta(minutes=i)`), keep the seeded health `since` at the first minute, assert every `OpenEscalationCommand` carries that one key.

### F2 — the pause scope's literal value is not pinned

- **Severity:** Medium (false-passing test).
- **Changed surface:** `SCOPE_LOGIN = "claude-login"` (`handle_rate_limit_usecase.py:32`), consumed by `PauseFactoryCommand` and turned into the notice request id at `pause_factory_usecase.py:71`.
- **Impacted consumer:** the notice id `runner:notice:{scope}:{minute}` (`pause_factory_usecase.py:71`), which dedupes notices (`control/usecases/notices.py:14-32`).
- **Existing test evidence:** `test_handle_rate_limit_usecase.py:203` and `:292` assert `command.scope == SCOPE_LOGIN`. The expectation imports the same constant from the module under test, so a wrong literal moves both sides together. No test reads the notice id or the literal; `grep` for `notice:claude-login` and `scope.*claude-login` in `runtime/**/test_*.py` finds nothing.
- **Missing verification:** an assertion with the literal `"claude-login"`.
- **Demonstration:** M11, `SCOPE_LOGIN = "login"`, keeps all 193 tests green. If a later edit copied the rate-limit scope, a login pause in the same minute as a rate-limit pause would reuse its notice request id, and `send_notice` would drop the second notice and its wake.
- **Consequence:** the exact scope the spec and design name (`spec:100`) is unenforced; the notice-dedupe collision is invisible to tests.
- **Disposition:** patch — assert the literal on the pause command in the AC 1 unit test, or assert the notice request id in the app-level AC 1 test.

### F3 — the pause reason's exact text is not pinned

- **Severity:** Medium (false-passing test).
- **Changed surface:** `REASON_LOGIN = "Claude Code is not logged in; run \`celestia login\`."` (`handle_rate_limit_usecase.py:33`), written to `control.json` and read as the status first line.
- **Impacted consumer:** `control.status` first line (`status_summary.py:65-72`), where AC 2 requires that exact sentence.
- **Existing test evidence:** every assertion compares to the imported constant: `test_handle_rate_limit_usecase.py:203` (reason), `:277` (health message), `test_runner_app.py:1646` (`control["pause_reason"] == REASON_LOGIN`), `:1657` (`first.endswith(REASON_LOGIN)`). The AC 2 pin (`test_status_summary.py:74-92`) hard-codes the sentence but passes its own literal into `summarize`; it never reads `REASON_LOGIN`.
- **Missing verification:** one assertion that the constant equals the required sentence, or that `control.json` holds the literal.
- **Demonstration:** M12, `REASON_LOGIN` without its full stop, keeps all tests green. The status line then shows the drifted sentence and AC 2's wording is unmet while the tests pass.
- **Consequence:** the pause reason and the AC 2 first line can drift from the approved sentence undetected.
- **Disposition:** patch — assert `control["pause_reason"] == "Claude Code is not logged in; run \`celestia login\`."` (literal) in the app-level AC 1 test, and `first == "Paused. 6 idle. <literal>"` in the status pin.

### F4 — the "resume anyway when GitHub fails" path has no test

- **Severity:** Medium (claimed behavior, no coverage).
- **Changed surface:** `sum_meters_usecase.py:380-387` — a `FactoryError`/`OSError` from `close_resolved` or `health.remove` logs and the code continues to `ResumeFactoryCommand`.
- **Impacted consumer:** the meter pass at `sum_meters_usecase.py:124` (release call); the planned guarantee is in `plan-9-28.md:250-252` and `report-9-28.md` ("A failed close or removal logs and the resume still happens").
- **Existing test evidence:** `test_should_resume_and_close_the_escalation_...` (`test_sum_meters_usecase.py:685`) uses `FakeGitHub`, whose `close_issue` never raises; no test replaces `close_escalation` with a failing stub. `FakeHealth.remove` never raises. `grep` for a raising close fake in the touched tests finds none.
- **Missing verification:** a test where `close_resolved` raises and the pass still sends `ResumeFactoryCommand` and removes the health problem.
- **Demonstration:** M6 replaces the warning with `raise`; all 193 tests stay green. In production one GitHub hiccup would skip the resume and keep the Factory paused after the login returned — the exact failure the try/except exists to stop. The release order (close → remove → resume) is also unpinned: no test observes the order, only that all three happened.
- **Consequence:** the documented failure-tolerance of AC 3 is unverified.
- **Disposition:** patch — pass a `close_escalation` stub that raises `FactoryError`, assert `ResumeFactoryCommand` is still the only control command and `health.removed == ["claude-login"]`.

### F5 — `close_resolved`'s retry guard has no test

- **Severity:** Medium (new branch, no coverage).
- **Changed surface:** `_closed_again` validation at `close_escalation_usecase.py:124-135` — `kind`, `agent`, `escalation_id`, `outcome`, and the missing `opened` record must raise `CF104` (`REQUEST_ID_REUSED`).
- **Impacted consumer:** `SumMetersUseCase._release_claude_login`, which reuses `<open key>:closed` on every tick until the resume sticks (`sum_meters_usecase.py:381`).
- **Existing test evidence:** `test_should_answer_the_first_close_when_the_cause_cleared_twice` (`test_close_escalation_usecase.py:197-216`) only replays an identical call. No test reuses the close request id with another outcome, agent or opening id; `grep REQUEST_ID_REUSED` in the touched tests finds only harness tests for `execute`.
- **Missing verification:** a second `close_resolved` with the same request id and a different `outcome` raises `REQUEST_ID_REUSED`, writes no second comment and no record.
- **Demonstration:** M5 removes the outcome clause; all tests stay green. A caller that reuses the id with a changed outcome receives the earlier presenter and a false success.
- **Consequence:** the runner-only close path's idempotence contract is half-pinned (happy retry only); a reuse with different input is silently accepted.
- **Disposition:** patch — add `test_should_refuse_a_reused_close_request_id_with_another_outcome_when_the_cause_cleared_twice`.

### F6 — the handler's outage-start precedence is not tested

- **Severity:** Medium (false-passing test across two copies).
- **Changed surface:** `_outage_start` in `handle_rate_limit_usecase.py:137-145`: health `since` → login `paused_at` → `now`. The `sum_meters_usecase.py:404-415` twin is pinned (its resume test seeds `paused_at` 09:00 and health `since` 09:12), the handler's is not.
- **Impacted consumer:** the open key at `handle_rate_limit_usecase.py:125` must equal the close key at `sum_meters_usecase.py:379`; `plan-9-28.md:167-169` and Q2 (`:465-469`) claim the health `since` keeps the key stable across a manual resume.
- **Existing test evidence:** `test_should_open_one_escalation_...` (`test_handle_rate_limit_usecase.py:252-253`) seeds `paused_at="2026-11-02T09:12:00Z"` and health `since=NOW` (09:12:30) — the same minute, so removing the health loop yields the same key. No test seeds a login pause without a health problem, so `:143-144` is never executed.
- **Missing verification:** a fixture where `paused_at` and the health `since` fall in different minutes, asserting the key uses the health `since`; and one paused-for-login case with no health problem, asserting the `paused_at` fallback.
- **Demonstration:** M7 deletes the health loop from the handler; all tests stay green. After a manual resume while still logged out (Q2), the next failure re-pauses at a new `paused_at` while the health `since` survives; the mutated handler would open a second Escalation, contradicting Q2, and the sum-side close key would no longer match it.
- **Consequence:** the two copies can diverge; an Escalation opens twice or never closes, and no test fails.
- **Disposition:** patch — in `test_should_open_one_escalation_...`, set `paused_at` one minute before the health `since` and assert the key carries the health minute; add a paused-for-login case with `FakeHealth()` empty asserting the `paused_at` minute.

### F7 — the `OSError`/`ValueError` arms of the auth read are unexercised

- **Severity:** Low.
- **Changed surface:** `except (FactoryError, OSError, ValueError)` at `handle_rate_limit_usecase.py:102` and `sum_meters_usecase.py:374`; `_control`'s `except (OSError, ValueError)` at `handle_rate_limit_usecase.py:155`.
- **Impacted consumer:** the "never pause on a guess" rule (`spec:56`) for a config or status read that fails with a non-`FactoryError`.
- **Existing test evidence:** both login tests pass `FakeAuth(error=FactoryError(...))` (`test_handle:238`, `test_sum:774`); `FakeAuth.error` is typed `FactoryError | None` (`modules/auth/usecases/fakes.py:36`), so `OSError`/`ValueError` cannot be expressed today.
- **Missing verification:** one call with `OSError` (or `ValueError`) from the auth read or the config load, asserting no pause and no raise.
- **Demonstration:** M8 narrows the handler's tuple to `FactoryError`; all tests stay green. A `ValueError` from the config load would then escape the hook handler instead of logging and returning.
- **Consequence:** a defensive arm added by this Story is dead code under test.
- **Disposition:** defer — the same tuple is used elsewhere in the module (`handle_rate_limit_usecase.py:183`, `sum_meters_usecase.py:294`) and the window is narrow; widen `FakeAuth.error` and cover it when the fakes next change.

## Counts

- Files read: 13 changed files plus `pause_factory_usecase.py`, `notices.py`, `fakes.py`.
- Mutants: 12 run, 5 killed, 7 survived (M5-M8, and the F1-F3 probes M10-M12).
- Findings: 0 high, 6 medium, 1 low.
- No test was observed to be skipped or excluded from the normal pytest path.

**Verdict: FAIL** — six medium verification gaps. The implementation matches the spec on every branch read; the tests do not close F1-F6.
