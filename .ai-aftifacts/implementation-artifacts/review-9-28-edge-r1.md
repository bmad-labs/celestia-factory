# Review 9.28, edge-case hunter, round 1

Scope: `37b5ebaf...63fe6f9d` (product diff `e8f9d909`), product code and its tests. Lens: forgotten
corner cases. Skill: `bmad-code-review`, `review-prompts/edge-case-hunter.md`.

Read at `63fe6f9d` in a worktree at `$TMPDIR/celestia-review-edge-9-28/repo`. No VM, no UAT, no
planning artifact edited, nothing left running. Probes: `$TMPDIR/celestia-review-edge-9-28/probe_edges.py`,
10 probes, all pass against the head. The six touched test files pass: `193 passed in 7.54s`.
`ruff format --check` and `ruff check` pass on the touched folders.

Context read: `epics.md:2851-2868`, `spec-9-28-…md`, `plan-9-28.md`, `report-9-28.md`, probe 4
(`probe-report-2026-12-08-epic-9-followup.md:277-324`), AD-13, AD-25, `designs/05-claude-code-integration/hooks.md:38`,
`P_HEALTH.schema.json:37`, `sum_meters_usecase.py`, `handle_rate_limit_usecase.py`,
`close_escalation_usecase.py`, `open_escalation_usecase.py`, `pause_factory_usecase.py`,
`resume_factory_usecase.py`, `control.py`, `json_health_problem_repository.py`, `status_summary.py`,
`timings.py`, `hook_app.py`, `runner_rpc_api.py`, `claude_auth_api.py`, `timers.py`.

Verdict: **FAIL**. Three medium findings. No high. The main path and every AC work; the medium
findings are cleanup and ownership gaps that leave a wrong status or override a User pause.

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 3 |
| low | 4 |

## Hunt list

| # | Corner | Result | Test |
| --- | --- | --- | --- |
| 1 | `StopFailure` with `error` absent | Handled. `ReportStopFailureRequest.from_hook_input:22-23` raises `INPUT_INVALID`; `hook_io.answer` catches it and `guarding_module.refused` answers `allow` for `stop-failure` (`guarding_module.py:29-30,58-63`). | none direct |
| 2 | `StopFailure` with another `error` value | Handled. Falls to the generic warning (`handle_rate_limit_usecase.py:83-89`); probe 4 shows a network failure is `server_error`. | `test_should_pause_nothing_when_the_turn_failed_for_another_reason` |
| 3 | `claude auth status` printing non-JSON | Handled. `claude_auth_api.py:77-85` raises `CF999`; `_login_lost:102` and the release `:374` catch `FactoryError`. | `test_should_raise_cf999_when_auth_status_does_not_answer[not-json]` |
| 4 | Slow auth read inside the 5 s hook | Handled. `HOOK_ANSWER_TIMEOUT = 2 s` (`timings.py:71`); the hook answers `allow` and exits, the runner handler continues for up to `CLAUDE_AUTH_STATUS_TIMEOUT = 10 s` (`timings.py:104`). The hook is report-only. The same read blocks the shared tick worker for up to 10 s while paused; the Factory is paused, so the delay is bounded. | none |
| 5 | Pause already held for the rate limit | Handled per plan Q1(a) and Risk 1: the sticky reason stays `rate-limit`, the health problem and Escalation are still written, and the rate-limit release can later resume while the login is lost (the next failure re-pauses). AC2's first line does not name the login in that edge; the report's "Decisions applied" records it. | none |
| 6 | Pause held by the User, then released | **E1**, **E2**. A login lost during a User pause is never relabelled, so a release (User or rate-limit) strands the cleanup; a User pause taken on top of the login pause is cleared by the release. | `test_should_not_read_auth_status_when_the_pause_is_the_users` pins the zero-read, not these states |
| 7 | Outage key when the clock crosses the minute | Handled with the real store: `JsonHealthProblemRepository.add` keeps the first `since` (`:37-40`), so `_outage_start` returns the first minute at `09:13`. Probe H. | none (see E7) |
| 8 | Two failures in the same minute | Handled: one `since`, one key, one `escalation.opened`. Probe H. | `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times` |
| 9 | The health problem removed twice | Handled: `JsonHealthProblemRepository.remove` writes only when the key is present (`:44-48`); a retried release is a no-op. | none direct |
| 10 | `celestia status` with no sessions | Handled: `status_summary.py:69` answers `"Paused. No Agent runs yet. <reason>"`. | `test_status_summary.py:146-147`; `test_get_status_usecase.py:167-168` |
| 11 | A resume while an Agent is mid-turn | Handled: `ResumeFactoryUseCase` writes the state, holds `caffeinate`, and rings one notice per session; no restart and no keystroke. The app test compares `session_id`s before and after. | `test_should_resume_without_a_restart_when_the_tick_sees_the_login_back` |
| 12 | The Escalation answered before the login returns | **E6** for the already-closed case; an answered-but-not-closed Escalation is completed with one close record, which is the intended runner-closes-what-it-opened rule. | none |
| 13 | A login that returns between the pause and the next tick | Handled: the next tick reads the login, closes, removes and resumes. | `test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again` |
| 14 | `SumMetersUseCase` constructor change, every caller | Handled: two construction sites only, `apps/runner_app.py:1179` and the unit test; `_metering_controller` has one caller. | app-level tests |
| 15 | Health-store error on the failure path | **E3**. A failed `problems()` skips the pause; a failed `add()` pauses with no Escalation. | none |

## Findings

### E1 (medium) — the cleanup runs only while the pause reason is the login

`runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:370`

```python
        if not self._paused_for_login():
            return False
```

Input: the `claude-login` health problem and its Escalation are open, `control.json` is not paused
with `REASON_LOGIN`, and `claude auth status` answers `loggedIn: true`. Two real paths reach it:

1. The pause was taken during a User pause, so `ControlState.to_document` kept `"User asked"`
   (`control.py:63`); the User later resumes.
2. The pause was taken during a rate-limit pause, so the reason stayed `rate-limit`; the reset
   releases it (`_release_rate_limit`).

Observed with probe A: `result.resumed is False`, `health.removed == []`, no `ResumeFactoryCommand`,
and the Escalation log still holds only `escalation.opened`. The status then reads "Running. …
1 health problem. 1 question for you." while turns succeed, until the 24 h health archive and
forever for the issue. The Story's AC1/AC3 state is left half-applied.

Fix: gate the read on "paused for the login **or** the `claude-login` problem is open"; when logged
in, always close and remove, and send `ResumeFactoryCommand` only when `_paused_for_login()` is true.
That also gives E4 a retry.

Test: none.

### E2 (medium) — a User pause on top of the login pause is cleared by the login release

`runtime/celestia/shared/domain/entities/control.py:63`, `modules/control/usecases/pause_factory_usecase.py:68-69`

```python
            document["pause_reason"] = self.pause_reason or pause_reason
```

Input: the Factory is paused for the login; the User runs `celestia pause` (the pause use case has
no "already paused" guard) at `09:20`; the login returns.

Observed with probe J: `pause_reason` is still `"Claude Code is not logged in; run \`celestia login\`."`,
`paused_at` moved to `09:20`, and the next tick sends `ResumeFactoryCommand` — the runner clears the
User's pause. `_paused_for_login` cannot tell the two pauses apart because the file holds one reason
and no owner.

Fix: make a User pause write `"User asked"` even over a runner reason (then `_paused_for_login` is
false and E1 cleans the problem without resuming), or carry a pause owner/scope in `control.json`.
The second is a design change; the first is a small code change and keeps the User's intent.

Test: none.

### E3 (medium) — a health-store error aborts the "pause and ask" path

`runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:139` and `:120`;
`modules/metering/usecases/sum_meters_usecase.py:406`

```python
        started = self._outage_start(now)          # calls self._health.problems()
...
        self._health.add(CLAUDE_LOGIN, REASON_LOGIN, now)
        self._bus.execute(OpenEscalationCommand(...))
```

Input: `registry/health.json` cannot be read (`read_text` raises `OSError`; the repository catches only
`FileNotFoundError`, `:24`) or cannot be written. Probe F: `HandleRateLimitUseCase.execute` raises
`OSError` before any command, so the lost login pauses nothing — the N4 failure again. Probe G: the
pause is sent, `add` raises, and the `OpenEscalationCommand` is never sent; every later failure hits
the same point, so the Factory stays paused with no question. The same unguarded read at `:406`
makes the release tick entry fail after three runs.

Fix: catch `OSError` around `problems()` and fall back to `_control()`/`now`; wrap `add` in a
try/except that logs and continues to the Escalation. Never let the health file decide whether the
login is announced.

Test: none.

### E4 (low) — a failed close or remove at release is never retried

`runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:380-387`

```python
        try:
            self._close_escalation.close_resolved(key, f"{key}:closed", LOGIN_RESUMED)
        except (FactoryError, OSError) as error:
            logger.warning("the login Escalation did not close; the Factory resumes anyway: %r", error)
        try:
            self._health.remove(CLAUDE_LOGIN)
```

Input: a GitHub error at `close_resolved`, or an `OSError` at `remove`, then a successful resume.
Probes B and C: the resume is sent, the Escalation stays `escalation.opened` / the health problem
stays, and the next tick (unpaused) never retries. Plan Risk 3 accepts "resume anyway" but not
"never retried". The issue stays open and the status keeps one false problem for 24 h.

Fix: on a close failure, keep the health problem (do not remove it) and skip the resume, or mark the
tick so the E1 gate retries; at minimum remove the problem only after a successful close.

Test: none.

### E5 (low) — a second outage in the same minute reuses a closed Escalation

`runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:125`,
`modules/help/usecases/open_escalation_usecase.py:59-61`

```python
                request_id=f"{OUTAGE_KEY}{started:{DIGEST}}",   # DIGEST = "%Y-%m-%dT%H:%M"
...
        earlier = self._records.find_by_request_id(ESCALATION_LOG, request.request_id)
        if earlier is not None:
            return self._answer_again(earlier, request, ask)
```

Input: outage A starts at `09:12:10`, the User logs in, the release closes it; the credential fails
again at `09:12:52`. Probe D: `OpenEscalationUseCase` returns the earlier, already-closed Escalation
and `github.opened == []`; no second question. The Factory is paused with a health problem and the
User is not asked, until the minute changes.

Fix: include seconds (or a per-outage sequence) in `DIGEST`, or check the earlier Escalation's status
and mint a suffixed key when it is closed.

Test: none.

### E6 (low) — `close_resolved` writes a second close after the DM already closed

`runtime/celestia/modules/help/usecases/close_escalation_usecase.py:96-99,104-117`

```python
        opened = self._records.find_by_request_id(ESCALATION_LOG, opened_request_id)
        if opened is None:
            return None
        escalation = Escalation.of(opened)   # no answer/closed records, no status check
```

Input: the User answers, the DM records `escalation.answered` and closes the issue with its own
`escalation.closed`; then the login returns and the tick calls `close_resolved`. Probe E: a second
`escalation.closed` record and one more issue comment, and `github.closed` gets 57 again. If the
runner closes after an answer but before the DM does, the DM's later `execute` sees `CLOSED` and
raises `STATE_MOVE_INVALID` (`:71-76`).

Fix: resolve the Escalation through `escalations_from(records)` (as `execute` does) and return the
presenter when `closed` is already set; leave the answered-but-open case to the runner as today.

Test: none.

### E7 (low) — the test fake drops `since`, so the outage key is not tested across a minute

`runtime/celestia/modules/control/usecases/fakes.py:177-179` vs
`shared/files/repositories/json_health_problem_repository.py:38-42`

```python
    def add(self, key, message, now):
        self.added.append(key)
        self.open[key] = HealthProblem(key, message, now)   # real store keeps the first `since`
```

Input: a unit test that adds the `claude-login` problem at `09:12:59` and calls `execute` at
`09:13:01`. Probe H shows the real store returns `09:12`; the fake returns `09:13`, which moves the
key. `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times` uses one fixed `now`,
so it cannot see this. The product is right today; the test cannot prove it stays right.

Fix: keep the first `since` in `FakeHealth.add`, and add a two-minute unit test for the key.

Test: none.

## Notes

- `CloseEscalationUseCase` is one instance shared by the meter pass and `HelpController`
  (`runner_app.py:716,747`); no caller is missed.
- The only `SumMetersUseCase` and `HandleRateLimitUseCase` construction sites are the composition
  root and the unit tests.
- `ruff` accepts the PEP 758 `except OSError, ValueError:` forms at `sum_meters_usecase.py:411` and
  `claude_auth_api.py:73`; they are valid on Python 3.14, not a defect.
