---
id: '9.28'
title: 'A lost Claude login pauses the Factory and asks once'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.28 A lost Claude login pauses the Factory and asks once

Source: `epics.md:2851-2868`. Requirements: FR-27, FR-39. Spine: AD-13 "Lost login"
(`ARCHITECTURE-SPINE.md:395`), AD-25 (the supervised login). Proposal:
`sprint-change-proposal-2026-12-08-journey-findings.md` section 10.2 (N4), decision D8. Design:
`designs/05-claude-code-integration/hooks.md:38` (`StopFailure` row), `designs/01-project-structure/modules.md:151`
(`HandleRateLimitUseCase`), `designs/02-factory-records/P_HEALTH.schema.json:37` (`claude-login`),
`designs/README.md` D31.

As the User,
I want a lost Claude Code login to pause the Factory and ask me to log in once,
So that turns never fail in silence while the status says "Running" (FR-27, FR-39, AD-13, AD-25; journey
2026-12-08-02, N4).

## Story

- **N4, 54 minutes of failed turns** (`tests/uat/run/2026-12-08-02/findings.md` N4). The Factory's keychain item
  `Claude Code-credentials-c1908255` was rewritten at 03:39:52; from 03:41:14 every turn failed. Runner log
  (`evidence/auth-failure-0355.txt`):
  `2026-12-08 03:41:14,308 WARNING celestia.modules.metering.usecases.handle_rate_limit_usecase: 626137ce-…: the turn failed with 'authentication_failed'; not a plan limit, so nothing pauses`.
  Session `5b1eb7da` (the OD) then failed about every 20 s until 04:35.
- `celestia auth` at 03:53 answered "Claude Code is not logged in; run `celestia login`", while `celestia
  status` answered "Running. 6 idle. Budget used today: 8 %. 3 health problems. 1 question for you."
  (`evidence/celestia-auth-status-0356.txt`). No health problem and no Escalation named the login.
- The runner already holds every part: `StopFailure` reaches `HandleRateLimitUseCase` through
  `hook.stop-failure` (`modules/guarding/usecases/report_stop_failure_usecase.py:24-35`,
  `modules/metering/metering_controller.py:27-30`); `ClaudeAuthApi.status`
  (`shared/domain/apis/claude_auth_api.py:39`) answers `loggedIn`; the rate-limit pause and release are the
  model (`handle_rate_limit_usecase.py:51-64`, `sum_meters_usecase.py:322-345`).

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | `StopFailure` `authentication_failed` and `claude auth status --json` with `loggedIn: false` | the runner pauses waking and dispatch, writes one `claude-login` health problem, and opens one Escalation that says to run `celestia login` | `epics.md:2860-2862` |
| 2 | a lost login | the first line of `celestia status` names it | `epics.md:2864-2865` |
| 3 | `celestia login --code` that ends with `loggedIn: true` | the pause ends, the Escalation closes with a comment, and the court resumes with no restart | `epics.md:2867-2868` |

## Implementation Notes

### AC 1 — `authentication_failed` reads the login and pauses

- `modules/metering/usecases/handle_rate_limit_usecase.py:51-58`: today every `request.error` other than
  `RATE_LIMIT` logs and returns. Add a branch for `AUTHENTICATION_FAILED = "authentication_failed"` before the
  log line. It reads `ClaudeAuthApi.status(config.factory.claude_code_version)` (the use case gains the
  `ClaudeAuthApi` interface; wire it in `apps/runner_app.py:1176`). `loggedIn: true` is a passing glitch: log
  and return, as today.
- `loggedIn: false`, and the Factory is not already paused for the login:
  1. `PauseFactoryCommand(SCOPE_LOGIN, REASON_LOGIN, NOTICE_LOGIN)`
     (`modules/control/commands/pause_factory_command.py:7-15`) with `SCOPE_LOGIN = "claude-login"` and
     `REASON_LOGIN = "Claude Code is not logged in; run `celestia login`."` The pause stops waking and
     dispatch exactly as the rate-limit pause does (AD-13).
  2. One health problem through `HealthProblemRepository.add("claude-login", …, now)`
     (`shared/domain/repositories/health_problem_repository.py:12`). The digest reports it as check
     `claude-login`, not as `health-problem`: `recorded_problems`
     (`shared/domain/rules/health_digest.py:310-322`) maps this key to its own check, the way it already
     skips the dependency keys.
  3. One `OpenEscalationCommand` (`modules/help/commands/open_escalation_command.py`, used the same way at
     `modules/clocks/usecases/sweep_obligations_usecase.py:166-184`): `agent_id` runner, kind `rescue`,
     question "The Factory's Claude Code login is gone. Run `celestia login`.", one option "I ran `celestia
     login`", recommendation "Run `celestia login`, open the URL it prints, then `celestia login --code
     <code>`.", default "The Factory stays paused.", `default_safe` true. Key
     `runner:claude-login:<outage start>` (the minute of the first failure), so every later failure of the
     same outage writes nothing.
- "Already paused for the login" reads `control.json` as `_paused_for_rate_limit` does
  (`sum_meters_usecase.py:337-344`), with `REASON_LOGIN`.

### AC 2 — the status names it first

`shared/domain/rules/status_summary.py:65-72` `_state_line` already appends a new pause reason to the first
line ("Paused. 6 idle. <reason>"). With `REASON_LOGIN` as the pause reason, the first line reads
`Paused. 6 idle. Claude Code is not logged in; run `celestia login`.` Pin it with a test; change code only if
`_reason_is_new` (`:75`) drops it.

### AC 3 — the login ends the pause

- On the meter pass (the same `tick` as `sum_meters_usecase.py:107` `_release_rate_limit`), while the Factory
  is paused with `REASON_LOGIN`: read `ClaudeAuthApi.status`; on `loggedIn: true`, send
  `ResumeFactoryCommand()` (`modules/control/commands/resume_factory_command.py`), remove the `claude-login`
  health problem, and close the Escalation through the close path
  (`modules/help/usecases/close_escalation_usecase.py`) with the comment "The login is back; the Factory
  resumed." One status read per tick, only while paused for the login.
- `login_coordinator.py:136-138` already answers `VERIFIED` after `celestia login --code`; the next tick then
  resumes. No session restarts: the live sessions pick up the stored credential, as run 2026-12-08-02 showed
  at 04:36 (`tests/uat/run/2026-12-08-02/log.md`, "The DM recovered with no restart once the login was back").

### Layers and keys

`ClaudeAuthApi` is a `shared/domain/apis/` interface; metering takes it by constructor. Keys: the Escalation
`runner:claude-login:<outage start>`; the health problem key `claude-login`; the pause scope `claude-login`.

### Design decisions

None open. The pause stops dispatch and waking only; an Agent that is mid-turn finishes or fails on its own.

## Pre-build probes

From proposal section 10.5, probe 4, on `factory-lab` with Claude Code 2.1.308: confirm that the
`StopFailure` hook input names the error in the field `error` with the value `authentication_failed`. The
2026-12-08-02 runner log already shows the value reaching the runner
(`tests/uat/run/2026-12-08-02/evidence/final/runner-warnings.txt`); the probe records one raw hook input
in the spec, so the field name is not an assumption (`hooks.md:38` marks `error` `[ASSUMPTION]`).

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/metering/usecases/test_handle_rate_limit_usecase.py` — **first, from the run:** `test_should_pause_and_escalate_when_session_626137ce_fails_authentication_and_auth_status_is_logged_out`, then `test_should_only_log_when_authentication_failed_but_auth_status_is_logged_in`, `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times`, `test_should_write_one_claude_login_health_problem_when_the_login_is_lost`; `shared/domain/rules/test_health_digest.py` — `test_should_report_check_claude_login_when_the_claude_login_key_is_open` |
| 2 | `shared/domain/rules/test_status_summary.py` — `test_should_name_the_lost_login_in_the_first_line_when_paused_for_the_login` |
| 3 | `modules/metering/usecases/test_sum_meters_usecase.py` — `test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again`, `test_should_not_read_auth_status_when_the_pause_is_the_users`, `test_should_keep_the_pause_when_auth_status_is_still_logged_out` |

## UAT

`tests/uat/testcases/TC-9.28-01-a-lost-claude-login-pauses-the-factory.md`. NOT RUN until the build. Its last
step needs the User (the browser sign-in).

## Verification

Round 7 head `bee4b021`, baseline `37b5ebaf`. Gates at that head, in `AGENTS.md` section 9 order:

1. `ruff format --check` — `1183 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7286 passed in 435.41s (0:07:15)`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

Earlier heads: round 6 `50a315dc` (`1183`, pass, `7283 passed`, 37), round 5 `a5b5a40a` (`1183`,
pass, `7273 passed`, 37), round 4 `13cc84b8` (`1183`, pass, `7266 passed`, 37), round 3 `a58a90d8`
(`1183`, pass, `7262 passed`, 37), round 2 `b8bc03b9` (`1183`, pass, `7265 passed`, 37), round 1
code `e8f9d909` (`1182`, pass, `7244 passed`, 37). The intermediate head `8e855762` had an unsorted
import block (`I001`); it was never a gate head, and the block is sorted.

AC 1: `test_handle_rate_limit_usecase.py` 13 passed, six added. Red before the branch: the old warning
path returned `bus.commands == []`. The app-level
`test_should_pause_escalate_and_name_the_login_when_the_stop_failure_is_an_authentication_failure`
checks `control.json`, `registry/health.json`, `escalations.jsonl`, one opened issue and the real
`control.status` first line. `test_health_digest.py` 50 passed; red was
`Problem(check='health-problem', subject='claude-login', …)`.

AC 2: `test_status_summary.py` 25 passed. The unit test is a **pin**: the first line mechanism already
names a non-default pause reason, so it is green on its first run. Its red proof is a mutation of
`_reason_is_new` to `return False`; the app-level AC1 test's `control.status` assertion is the only
behaviour red before Task 2.

AC 3: `test_sum_meters_usecase.py` 36 passed, seven added; `test_close_escalation_usecase.py` 10 passed,
four added. Red before the release: `bus.commands` lacked `ResumeFactoryCommand`. Red before
`close_resolved`: `AttributeError`. The pinned refusal of an `OPEN` record by `execute` stays green.
`test_runner_app.py` 3 passed for `-k "login or authentication"`; no session `session_id` changes
across the resume tick, which is AC3's "no restart". The 5 s auth read is unit-gated (one read while
the outage shows; zero when it does not) and was **not measured in a run**.

The pause model is one `pause_reason` (no `pause_reasons`; `control.schema.json` is unchanged), with
the writer precedence: a User pause always writes its own reason, a login or plan pause writes only
while the Factory runs or when it hands over a runner pause. A login loss takes the reason from a plan
pause, so the status names the login while the plan guard still refuses claims. The resume decision is
one table, `ControlState.resume_decision(released_reason, budget_guard, auth)`: the login back with no
guard resumes and closes with the resumed words; a plan or budget guard keeps the pause, rewrites the
reason to the guard's own, and closes with the guard words; a lost login hands a plan pause over; an
unreadable state never resumes. Both release paths call it, and the close comment is chosen from the state the tick leaves: the running
words when the Factory was already unpaused, the resumed words when this tick resumed it, the stay
words otherwise. The rate-limit reset reads the login even with no outage record, so a logged-out reset
pauses for the login instead of reporting Running. A manual resume clears the pause, and the next tick
still cleans up. The "Leave the Factory paused" choice writes a User pause; the answer matches the
known option label on word boundaries or its keep paraphrase, and a negation is no instruction (the
decision record carries no option id). The health problem and the Escalation key share one start time,
so one outage opens one Escalation; the close retry uses the recorded key even after the first close
failed. The reason values stay plain prose (`User asked`, the login sentence, the plan sentence, the
neutral budget guard sentence); the login scope is `claude-login`.

UAT: **NOT RUN.** `TC-9.28-01` needs `factory-lab` and its last scenario needs the User at the browser;
this build ran no VM. The case and the test-plan row need no edit.

Deviation: the plan's one-option Escalation cannot be recorded, because
`P_ESCALATION_OPENED.schema.json` requires `options` `minItems: 2`. The Escalation carries
``I ran `celestia login` `` and `Leave the Factory paused`; the recommendation and default are as the
plan states. The `help` close command that Z7 asks for has no design row; the proposed row is in
`report-9-28.md` under Round 2.



Reported, not edited (epic-close correct-course): `hooks.md:38` still marks `error` `[ASSUMPTION]`;
`modules.md:143` omits `escalation.opened`/`escalation.closed` from metering Writes;
`obligations.md:87` names a `claude-login` sweep cause that 9.23/AD-26 owns.

UAT: the standalone case was not run in the batched pass; the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, verdict PASS) exercises this Story's shapes. The journey's login stayed valid; the login-loss path is unit-proven only.
