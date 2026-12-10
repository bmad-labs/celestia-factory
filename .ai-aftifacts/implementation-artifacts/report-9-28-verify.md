# Verify report: Story 9.28 — A lost Claude login pauses the Factory and asks once

Verifier session `verifier-9-28`. Read-only on product code. Own exported copy:
`$TMPDIR/celestia-verify-9-28/` (from `git archive 63fe6f9d`) and
`$TMPDIR/celestia-verify-9-28-mut/` (mutants). No VM. No process left running by this session.

Branch `story/9-28-a-lost-claude-login-pauses-the-factory` at `63fe6f9d` (code `e8f9d909`), base
`37b5ebaf`. Worktree `/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-work-9-28` is clean and
at `63fe6f9d`.

## Verdict

**FAIL.** Code, tests and mutants are correct. The blocking item is the mandatory UAT: no run folder
`tests/uat/run/2026-12-09-03/` exists, and `TC-9.28-01` is `NOT RUN`. Scenarios 1-2 are agent-runnable;
only scenario 3 needs the User. AGENTS.md section 9 requires the UAT at the end of a Story when the
harness can run it.

## 1. Four gates at `63fe6f9d`

| Command | Real result |
| --- | --- |
| `ruff format --check` | `1182 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest -q` | `7244 passed, 8 warnings in 680.24s` |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` |

The report's pytest line says `6 warnings in 691.10s`; the pass count is identical. The two extra
warnings are pytest temp-directory cleanup warnings from this host, not test failures.

Targeted run on the six touched test files: `193 passed in 7.58s`. This matches the report.

## 2. Mutants in `$TMPDIR/celestia-verify-9-28-mut/`

Each mutant was applied alone, the named test run, then the file restored (sha1 equal to the clean copy).

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | Remove the `authentication_failed` branch: `if request.error == AUTHENTICATION_FAILED: return self._login_lost(...)` | `test_should_pause_and_escalate_when_session_626137ce_fails_authentication_and_auth_status_is_logged_out` | RED — `bus.commands == []`; `1 failed, 12 deselected` |
| b | Make the outage key unique per failure (`...-{len(self._health.added)}`) so every failure opens its own Escalation | `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times` | RED — the key set has 20 values; `1 failed, 12 deselected` |
| c | Skip the auth read when already paused: invert `_release_claude_login`'s gate to `if self._paused_for_login(): return False` | `test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again` | RED — no `ResumeFactoryCommand`; `1 failed, 35 deselected` |
| d | Resume without closing: delete the `close_resolved` call from `_release_claude_login` | `test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again` | RED — `github.closed == []` and no `escalation.closed` record; `1 failed, 35 deselected` |
| e | Report the key as `health-problem`: `Problem(HEALTH_PROBLEM, ...)` | `test_should_report_check_claude_login_when_the_claude_login_key_is_open` and `..._not_as_a_health_problem` | RED — both; `2 failed, 48 deselected` |

All five mutants are killed by the intended test.

## 3. AC map at `63fe6f9d`

| AC | Code | Test |
| --- | --- | --- |
| 1 | `handle_rate_limit_usecase.py:81-82` branch; `:97-135` `_login_lost`; `:119` `PauseFactoryCommand(SCOPE_LOGIN, REASON_LOGIN, NOTICE_LOGIN)`; `:120` `health.add(CLAUDE_LOGIN, ...)`; `:122-134` `OpenEscalationCommand`; `:137-145` `_outage_start`; digest `health_digest.py:41` and `:319` | `test_handle_rate_limit_usecase.py:192`, `:218`, `:248`, `:267`, `:280`; `test_health_digest.py:527`, `:541`; app-level `test_runner_app.py:1615` |
| 2 | `status_summary.py:65-72` `_state_line`; `:75-77` `_reason_is_new` (unchanged) | `test_status_summary.py:74` (pin); app-level `test_runner_app.py:1655-1657` |
| 3 | `sum_meters_usecase.py:363-393` `_release_claude_login`; `:381` `close_resolved`; `:385` `health.remove`; `:389` `ResumeFactoryCommand`; `close_escalation_usecase.py:84-118` `close_resolved` (comment `:104`, close `:114`) | `test_sum_meters_usecase.py:685`, `:716`, `:747`, `:799`; `test_close_escalation_usecase.py:171`; app-level `test_runner_app.py:1660` |

**AC 2 is a pin plus the app-level assertion.** The unit test is green at the base commit: `_state_line`
already appends any non-default `pause_reason`. It reddens only if `_reason_is_new` ignores the reason.
The behaviour-level proof is the app test's real `control.status` read: `first.startswith("Paused.")` and
`first.endswith(REASON_LOGIN)`.

AC 1 and AC 3 app-level tests use real `JsonSnapshotRepository`, `JsonHealthProblemRepository` and
`JsonlRecordRepository` files, and fake only the outside calls (`FakeGitHub`, `FakeAuth`). AC 3's "no
restart" is proved by equal registry `session_id` lists before and after the tick
(`test_runner_app.py:1717-1718`).

## 4. No new RPC method, no design edit

`git diff 37b5ebaf...63fe6f9d --stat` = 13 files, 1033 insertions, 15 deletions:

```
.ai-aftifacts/implementation-artifacts/report-9-28.md        | 158 ++++
...spec-9-28-a-lost-claude-login-pauses-the-factory...md     |  46 +-
runtime/celestia/apps/runner_app.py                          |  21 +-
runtime/celestia/apps/test_runner_app.py                     | 108 +++
runtime/celestia/modules/help/usecases/close_escalation_usecase.py | 59 +++
runtime/celestia/modules/help/usecases/test_close_escalation_usecase.py | 84 +++
runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py | 97 ++++-
runtime/celestia/modules/metering/usecases/sum_meters_usecase.py | 71 ++++
runtime/celestia/modules/metering/usecases/test_handle_rate_limit_usecase.py | 144 ++++-
runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py | 202 ++++-
runtime/celestia/shared/domain/rules/health_digest.py        |   8 +-
runtime/celestia/shared/domain/rules/test_health_digest.py   |  29 +
runtime/celestia/shared/domain/rules/test_status_summary.py  |  21 +
```

No file under `designs/`, `runtime/celestia/shared/transports/`, or any `*.schema.json` is changed.
`rpc_server.py` is not in the diff. No RPC method is added.

## 5. Two-option Escalation deviation

- `P_ESCALATION_OPENED.schema.json:32-39` and the runtime copy
  `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_ESCALATION_OPENED.schema.json:32-39`
  require `options` `minItems: 2`.
- Code: `handle_rate_limit_usecase.py:129` `options=(LOGIN_OPTION, LOGIN_KEEP)`; `:40-41`
  `` "I ran `celestia login`" `` and `"Leave the Factory paused"`.
- Default `:43`/`:131`: `"The Factory stays paused."`; `:132` `default_safe=True`; recommendation
  `:42` names `celestia login` and `celestia login --code <code>`.

The plan's one-option form cannot be recorded. The added safe option keeps the spec's intent: the
question asks the User to run `celestia login`, and the safe default leaves the Factory paused. No
design edit is needed. **Accepted deviation.**

## 6. UAT `TC-9.28-01`

- Case is committed at `63fe6f9d`:
  `tests/uat/testcases/TC-9.28-01-a-lost-claude-login-pauses-the-factory.md`.
- Test-plan row `test-plan.md:656` says `NOT RUN (scenario 3 needs the User)`.
- Tools exist: `tests/uat/harness/wait_until.sh` (mode `100755`); the case uses `$PROJECT_ROOT`,
  `$PRODUCT_ROOT`, `$FACTORY_HOME`, `$RUN_DIR`, no machine path, and every GWT line hard-breaks.
- Scenario 3 is marked **needs the User**: its text names the browser sign-in, the case header says
  `Scenario 3 needs the User`, and Cleanup keeps the URL out of `evidence/`.
- Run folder `tests/uat/run/2026-12-09-03/` **does not exist** in the worktree, the base branch, or any
  branch (`git log --all -- tests/uat/run/2026-12-09-03` is empty; `find` finds no such folder).
- Scenario 1-2 do not need the User, so the absent run is not a User blocker.

**UAT verdict: FAIL.** Not run, no evidence.

## 7. Findings

1. **Blocking: UAT not run, no run folder.** Scenarios 1-2 could run without the User. The Story cannot
   claim a PASS at the UAT level.
2. **Non-blocking: pytest warning count differs.** Report says 6 warnings, the real run gives 8; both are
   host temp-directory cleanup warnings. Pass count `7244` matches.
3. Confirmed correct: the one-per-outage key uses the health problem's `since`, so 20 failures send one
   distinct `runner:claude-login:<minute>` request id; `OpenEscalationUseCase` returns the earlier answer
   for a repeated id.
4. Confirmed correct: `close_resolved` leaves `execute`/`CLOSABLE` untouched, so an Agent still cannot
   close its own unanswered Escalation (the pinned `test_close_escalation_usecase.py:86` case stays green
   in the full run).
5. Confirmed correct: the pause is the rate-limit pause path (`PauseFactoryUseCase`), which stops claim
   and dispatch and notices every Agent.

## What was verified, and what was not

Verified: four gates with real counts, five mutants, the AC code-to-test map, the diff and changed-file
list, the schema constraint and Escalation content, the UAT case text and tooling.

Not verified: a live court run of `TC-9.28-01`; the 5 s auth read cost in a real outage; the UAT
observation of the pause, the status line, the issue comment and the no-restart resume.

## Round 3

Head `92061a96` (code `a58a90d8`), base `37b5ebaf`. Branch
`story/9-28-a-lost-claude-login-pauses-the-factory-and-asks-once`. Own copies:
`$TMPDIR/celestia-verify-9-28-r3/` (gates) and `$TMPDIR/celestia-verify-9-28-r3-mut/` (mutants). No VM.
No product edit. No process left running.

**Verdict: PASS.** The single-reason model and its writer precedence hold by test, all five mutants
are killed, no `pause_reasons` remains, and no design or schema file changed.

### Gates at `92061a96`

| Command | Real result |
| --- | --- |
| `ruff format --check` | `1183 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest -q` | `7262 passed in 656.82s` |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` |

The report's pytest line says `7262 passed in 907.68s`; the pass count matches, the duration is host
load. Targeted rule run: `6 passed, 65 deselected`.

### The four rules, by test

| Rule | Test | Result |
| --- | --- | --- |
| Login failure while a User pause is open changes nothing, but writes the problem and one Escalation | `test_handle_rate_limit_usecase.py:313` `test_should_change_nothing_when_the_factory_is_paused_for_another_reason` — no `PauseFactoryCommand`, `health.added == ["claude-login"]`, one `OpenEscalationCommand` | PASS |
| A User pause always writes its own reason | `test_pause_factory_usecase.py:178` `test_should_overwrite_a_login_reason_when_the_user_pauses_during_it` and `:156` `test_should_keep_the_user_reason_when_a_runner_pause_comes_second` | PASS |
| Recovery resumes only when the reason is the login and the budget guard is normal | `test_sum_meters_usecase.py:811` `test_should_keep_the_user_pause_when_the_login_comes_back` and `:864` `test_should_keep_the_pause_when_the_budget_guard_is_still_on` — cleanup runs, no `ResumeFactoryCommand` | PASS |
| A manual resume clears the pause and the next tick cleans up | `test_sum_meters_usecase.py:838` `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way` — unpaused, `health.removed == ["claude-login"]`, issue closed, no resume | PASS |

The app-level test `test_should_keep_the_user_pause_when_the_login_comes_back`
(`test_runner_app.py:1721`) proves the same on the real files: the pause stays `User asked`, the problem
goes, and exactly one `escalation.closed` record is written.

### Mutants in `$TMPDIR/celestia-verify-9-28-r3-mut/`

Each mutant was applied alone, the named test run, then the file restored (sha1 equal to the clean copy).

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | Login failure sends the pause even when `control.json` is paused (delete the `state.paused` guard) | `test_should_change_nothing_when_the_factory_is_paused_for_another_reason` | RED — `1 failed, 17 deselected` (`:324`) |
| b | Resume while the reason is the User's: drop `or state.pause_reason != REASON_LOGIN` | `test_should_keep_the_user_pause_when_the_login_comes_back` | RED — `1 failed, 40 deselected` (`:832`) |
| c | Resume under a plan wait: delete the `budget.guard is not BudgetGuard.NORMAL` gate | `test_should_keep_the_pause_when_the_budget_guard_is_still_on` | RED — `1 failed, 40 deselected` (`:880`) |
| d | No cleanup after a foreign release: return before the close/remove when the reason is not the login | `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way` | RED — `1 failed, 40 deselected` (`:860`) |
| e | A second pause command when the login outage already paused: add `or state.pause_reason == REASON_LOGIN` | `test_should_send_no_pause_again_when_the_login_outage_already_paused` | RED — `1 failed, 17 deselected` (`:341`) |

All five mutants are killed by the intended test.

### Contract check: one `pause_reason`, no design or schema edit

- `grep -rn "pause_reasons" runtime/` prints nothing. The two hits in the tree are prose in
  `report-9-28.md` and `spec-9-28-...md` that say the set is gone.
- `ControlState` has one `pause_reason: str | None` (`control.py:26`). `to_document` writes
  `paused`, `holds`, `updated_at`, and while paused `paused_at` plus `pause_reason` (`control.py:58-68`).
  These are the only fields `control.schema.json` allows: the schema is unchanged and has
  `additionalProperties: false`.
- Writer precedence is `pause_factory_usecase.py:68-72`: a User pause (`terms.scope == SCOPE`) always
  writes its reason; a runner pause keeps `state.pause_reason` when a pause is already open.
- `git diff 37b5ebaf...92061a96 --stat -- '*/designs/*' 'designs/*' '*.schema.json'
  'runtime/celestia/shared/transports/*'` prints nothing. No `rpc` file and no `runtime/.../schemas/`
  file is in the changed-file list. The diff is 23 files, 21 of them under `runtime/`, plus the report
  and the spec under `.ai-aftifacts/implementation-artifacts/`.

### AC map at `92061a96`

| AC | Code | Test |
| --- | --- | --- |
| 1 | `handle_rate_limit_usecase.py:81-82` branch; `:97-136` `_login_lost`; `:118-120` pause only while running; `:121` `health.add`; `:123-135` `OpenEscalationCommand`; `health_digest.py:41`, `:319` | `test_handle_rate_limit_usecase.py:192`, `:313`, `:329`; `test_health_digest.py:527`, `:538`; app `test_runner_app.py:1615` |
| 2 | `status_summary.py:65-72` `_state_line`, `:75-77` `_reason_is_new` (unchanged) | `test_status_summary.py:74` (pin); app assertion `test_runner_app.py:1655-1657` |
| 3 | `sum_meters_usecase.py:356-395` `_release_claude_login`; `:377` close; `:381` remove; `:385` reason gate; `:387` guard gate; `:391` resume; `close_escalation_usecase.py:84-118` | `test_sum_meters_usecase.py:685`, `:811`, `:838`, `:864`; `test_close_escalation_usecase.py:171`; app `test_runner_app.py:1660` (no restart at `:1718`) |

The spec's `## Verification` at `92061a96` records the four round-3 gates, the single-reason model, the
`pause_reasons` removal, the UAT `NOT RUN`, and the two-option Escalation deviation. It matches this
run, except the pytest duration.

### UAT `TC-9.28-01`

Case committed at `92061a96`: `tests/uat/testcases/TC-9.28-01-a-lost-claude-login-pauses-the-factory.md`.
Test-plan row `:656` says `NOT RUN (scenario 3 needs the User)`. Scenario 3 is marked `needs the User`
in its heading and in the Harness gate. The case uses `$PROJECT_ROOT`/`$PRODUCT_ROOT`/`$FACTORY_HOME`/
`$RUN_DIR`, no machine path, and every GWT line hard-breaks. **Ready for the UAT batch.**

### Findings

1. Non-blocking: the report's pytest duration (`907.68s`) differs from this run (`656.82s`). The pass
   count `7262` matches.
2. The `Leave the Factory paused` answer now writes a User pause
   (`record_decision_usecase.py:106-118`), so the next tick cleans up but cannot resume. This is inside
   the existing record shape and is covered by `test_record_decision_usecase.py`. It is a behaviour
   the spec's Verification should name if the batch observes it; it is not a contract change.
3. No `pause_reasons` and no design/schema edit: confirmed.

### What was verified, and what was not (Round 3)

Verified: four gates with real counts, the four precedence rules by test, five mutants, the AC map, the
single-field contract, the empty design diff, the spec Verification text, and UAT case readiness.

Not verified: a live court run of `TC-9.28-01`; the auth read cost in a real outage; the batch's UAT
observation.

## Round 4

Head `389764be` (code `13cc84b8`), base `37b5ebaf`. Branch
`story/9-28-a-lost-claude-login-pauses-the-factory-and-asks-once`. Own copies:
`$TMPDIR/celestia-verify-9-28-r4/` (gates) and `$TMPDIR/celestia-verify-9-28-r4-mut/` (mutants). No VM.
No product edit. No process left running.

**Verdict: PASS.** The four gates pass, the four mutants are killed, no `pause_reasons` and no design or
schema edit are present. Rule 3's guard clause is changed by the round-4 contract; this report names the
change and the one claim it does not prove.

### Gates at `389764be`

| Command | Real result |
| --- | --- |
| `ruff format --check` | `1183 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest -q` | `7266 passed in 485.20s` |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` |

The report's pytest line says `7266 passed in 520.50s`; the pass count matches, the duration is host
load. Targeted rule run: `8 passed, 65 deselected`; targeted app login run: `4 passed, 57 deselected`.

### Mutants in `$TMPDIR/celestia-verify-9-28-r4-mut/`

Each mutant was applied alone, the named test run, then the file restored (sha1 equal to the clean copy).

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | The rate-limit reset resumes without reading the login: delete the `if login_known:` block in `_release_rate_limit` | app `test_should_keep_the_plan_pause_as_a_login_pause_when_the_reset_arrives_logged_out` | RED — `KeyError` on `pause_reason` at `test_runner_app.py:1816`; `1 failed, 60 deselected` |
| b | The health problem's `since` uses `now` again (`health.add(..., now)`) | `test_should_take_the_outage_start_from_the_pause_when_no_problem_is_open` | RED — `test_handle_rate_limit_usecase.py:306`; `1 failed, 17 deselected` |
| c | The close comment always says "resumed" (`outcome = LOGIN_RESUMED`) | `test_should_keep_the_user_pause_when_the_login_comes_back` | RED — `test_sum_meters_usecase.py:846`; `1 failed, 42 deselected` |
| d | The login recovery leaves the stale reason: re-add a budget-guard gate before the resume | `test_should_clear_the_login_pause_when_the_budget_guard_still_holds` | RED — `test_sum_meters_usecase.py:919`; `1 failed, 42 deselected` |

All four mutants are killed by the intended test.

### The four rules, and the new ones

| Rule | Test | Result |
| --- | --- | --- |
| 1. Login failure while a User pause is open changes nothing, but writes the problem and one Escalation | `test_handle_rate_limit_usecase.py:323` `test_should_change_nothing_when_the_factory_is_paused_for_another_reason` | PASS |
| 2. A User pause always writes its own reason | `test_pause_factory_usecase.py:178` and `:156` | PASS |
| 3. Recovery resumes when the reason is the login; a foreign reason keeps the pause | `test_sum_meters_usecase.py:695`, `:821`, `:903` | PASS in the round-4 form below |
| 4. A manual resume clears the pause and the next tick cleans up | `test_sum_meters_usecase.py:851` `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way` | PASS |
| New: a rate-limit reset with the login lost hands the plan pause to the login reason and does not resume | unit `test_sum_meters_usecase.py:877`; app `test_runner_app.py:1780` | PASS |
| New: one time source for the key (`health.since == started`) | `test_handle_rate_limit_usecase.py:286` (two failures 11 minutes apart, one key) | PASS |
| New: the close comment says which one happened | `test_sum_meters_usecase.py:821` (`LOGIN_STILL_PAUSED`), `:695` (`LOGIN_RESUMED`) | PASS |
| New: the close retry uses the recorded Escalation key | `test_sum_meters_usecase.py:966` | PASS |

**Rule 3 changed in round 4.** Round 3 resumed only when the budget guard was `NORMAL`. Round 4 resumes
when the reason is the login whatever the guard, and delegates the plan stop to the claim rule; the
spec says "a budget guard still stops claims on its own". The app-level AC 1 status assertion is
`test_runner_app.py:1659-1661`:

```python
first = status["data"]["summary"].splitlines()[0]
assert first.startswith("Paused.")
assert first.endswith(REASON_LOGIN)
```

The new handover assertion is `test_runner_app.py:1816-1819`:

```python
assert store.read("control.json")["pause_reason"] == REASON_LOGIN
first = status["data"]["summary"].splitlines()[0]
assert first.startswith("Paused.")
assert first.endswith(REASON_LOGIN)
```

The app test uses the real bus, the real `control.json` and the real `control.status`; only GitHub and
auth are fake.

### Contract: one `pause_reason`, no design or schema edit

- `grep -rn "pause_reasons" runtime/` prints nothing.
- `git diff 37b5ebaf...389764be --stat -- '*/designs/*' 'designs/*' '*.schema.json'
  'runtime/celestia/shared/transports/*'` prints nothing. No `rpc` file and no
  `runtime/.../schemas/` file is in the changed-file list.
- The diff is 24 files: 22 under `runtime/`, plus `report-9-28.md` and the spec under
  `.ai-aftifacts/implementation-artifacts/`. `control.json` keeps its one `pause_reason`, and
  `control.schema.json` (with `additionalProperties: false`) is untouched.
- `replace_existing` is a field of the in-process `PauseFactoryCommand` only; it is not a record
  field. A User pause is never replaced: the writer checks `state.pause_reason != DEFAULT_PAUSE_REASON`
  (`pause_factory_usecase.py:71-76`).

### AC map at `389764be`

| AC | Code | Test |
| --- | --- | --- |
| 1 | `handle_rate_limit_usecase.py:81-82` branch; `:97-136` `_login_lost`; `:121` `health.add(..., started)`; `:123-135` `OpenEscalationCommand`; `health_digest.py:41`, `:319` | `test_handle_rate_limit_usecase.py:192`, `:323`, `:286`; `test_health_digest.py:527`, `:538`; app `test_runner_app.py:1619` |
| 2 | `status_summary.py:65-72` `_state_line`, `:75-77` `_reason_is_new` (unchanged) | `test_status_summary.py:74` (pin); app `test_runner_app.py:1659-1661`, `:1817-1819` |
| 3 | `sum_meters_usecase.py:346-377` rate-limit handover; `:381-413` login release (close `:399`, remove `:403`, resume `:409`), `close_escalation_usecase.py:84-118` | `test_sum_meters_usecase.py:695`, `:821`, `:851`, `:877`, `:903`, `:966`; `test_close_escalation_usecase.py:171`; app `test_runner_app.py:1664`, `:1725`, `:1780` |

The spec's `## Verification` at `389764be` records the four round-4 gates, the single `pause_reason`
model, the handover, the one time source, the two close texts and the stale-reason fix. It matches this
run, except the pytest duration.

### UAT `TC-9.28-01`

Case committed at `389764be`; test-plan row `:656` says `NOT RUN (scenario 3 needs the User)`. Scenario 3
is marked `needs the User` in its heading and the Harness gate. **Ready for the batch.**

### Findings

1. **Rule 3's guard clause is deliberately superseded.** `test_should_clear_the_login_pause_when_the_budget_guard_still_holds`
   seeds `guard: "rate-limited"` with `rate_limited_until` two hours ahead and expects
   `ResumeFactoryCommand`. The spec explains the delegation: "a budget guard still stops claims on its
   own". The claim path (`can_claim.py:155` → `claim_refusal`) refuses on plan-window shares, not on the
   `guard` field; with no `five_hour`/`seven_day` data the share is 0 and a claim is allowed. If a
   rate-limited guard can exist without window data, the delegation does not hold. This is a leader
   decision to confirm, not a gate failure in this round.
2. Non-blocking: the report's pytest duration (`520.50s`) differs from this run (`485.20s`); the pass
   count `7266` matches.
3. The `RecordDecisionUseCase` keep-paused matcher now accepts the option inside a longer answer
   (`record_decision_usecase.py:116`). The runner-only Escalation is unchanged in shape.

### What was verified, and what was not (Round 4)

Verified: four gates with real counts, four mutants, the round-3 rules in their round-4 form, the new
handover and time-source tests, the app-level status assertion, the single-field contract, the empty
design/schema diff, the AC map, the spec Verification, and UAT case readiness.

Not verified: a live court run of `TC-9.28-01`; whether the claim rule really stops a claim in the
exact `guard: rate-limited` / no-window edge of finding 1; the auth read cost in a real outage.

## Round 5

Head `8e855762` (code `a5b5a40a`), base `37b5ebaf`. Branch
`story/9-28-a-lost-claude-login-pauses-the-factory-and-asks-once`. Own copies:
`$TMPDIR/celestia-verify-9-28-r5/` (gates) and `$TMPDIR/celestia-verify-9-28-r5-mut/` (mutants). No VM.
No product edit. No process left running.

**Verdict: FAIL.** Gate 2 (`ruff check`) fails at this head: one `I001` import-sort error in
`runtime/celestia/apps/test_runner_app.py`. Every functional check passed: three other gates, four
mutants, both release call sites, the live app-level assertions, the contract and the AC map.

### Gates at `8e855762`

| Command | Real result |
| --- | --- |
| `ruff format --check` | `1183 files already formatted` |
| `ruff check` | **FAIL** — `I001 [*] Import block is un-sorted or un-formatted`, `runtime/celestia/apps/test_runner_app.py:1`, `1 fixable with --fix` |
| `pytest -q` | `7273 passed in 445.24s` |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` |

`ruff check --fix --diff` shows the one move: `from celestia.shared.domain.entities.control import
LOGIN_RESUMED` sits before the `celestia.modules.publishing...` block and belongs after the
`celestia.shared.domain.entities.budget` import. The spec's `## Verification` says
`ruff check — All checks passed!`; that is wrong for this head. The pytest count `7273` matches the
report (`425.64s` there; duration is host load).

### Mutants in `$TMPDIR/celestia-verify-9-28-r5-mut/`

Each mutant was applied alone, the named test run, then the file restored (sha1 equal to the clean copy).

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | The reset resumes without reading the login: drop the `decision.relabel_login` / `decision.resume` checks in `_release_rate_limit` and send `ResumeFactoryCommand` | app `test_should_pause_for_the_login_when_the_tick_resets_a_plan_wait_logged_out` | RED — `KeyError` at `test_runner_app.py:1904`; `1 failed, 62 deselected` |
| b | `resume_decision` resumes under a plan/budget guard: `if budget_guard is BudgetGuard.NORMAL` → `if True` | `test_should_keep_the_login_pause_when_the_budget_guard_still_holds` | RED — `test_sum_meters_usecase.py:1002`; `1 failed, 45 deselected` |
| c | The comment always says resumed: the foreign-reason branch returns `LOGIN_RESUMED` | `test_should_keep_the_user_pause_when_the_login_comes_back` | RED — `test_sum_meters_usecase.py:849`; `1 failed, 45 deselected` |
| d | The keep-paused decision writes no User pause: `self._bus.execute(PauseFactoryCommand())` → `return` | `test_should_write_a_user_pause_when_the_answer_wraps_the_keep_option` | RED — `ValueError` at `test_record_decision_usecase.py:392`; `1 failed, 15 deselected` |

All four mutants are killed by the intended test.

### Both releases call the one function

`ControlState.resume_decision(released_reason, budget_guard, auth)` is `control.py:92-116`; the table
returns `ResumeDecision(resume, cleanup, relabel_login, outcome)`.

- Rate-limit reset, `sum_meters_usecase.py:369`:
  `decision = state.resume_decision(RATE_LIMIT_REASON, budget.guard, login_status)`
- Login recovery, `sum_meters_usecase.py:403`:
  `state.resume_decision(REASON_LOGIN, budget.guard, login_status)`

`grep -rn "ResumeFactoryCommand()" runtime/celestia --include='*.py' | grep -v test` returns only
`sum_meters_usecase.py:378` and `:420`, both after their `decision`. No release path decides a resume
alone; the early returns only decide whether the path applies. `resume_factory_usecase.py` is the
User's own `control.resume` handler, not a release.

### The app-level status and claim assertions are live

`test_should_keep_the_login_pause_when_the_tick_sees_the_login_back_under_a_plan_wait`
(`test_runner_app.py:1824`) seeds real `control.json` and `budget.json` through
`JsonSnapshotRepository`, fires the real `tick`, then reads the files back and calls the real
`control.status`. Its assertions (`:1864-1868`):

```python
budget = Budget.from_document(store.read("budget.json"))
assert claim_refusal(budget, paused=control["paused"]) is not None
lines = status["data"]["summary"].splitlines()
assert lines[0].endswith(REASON_LOGIN)
assert "Guard on: rate limited" in lines[1]
```

The claim check is the product rule `claim_refusal` on the persisted budget, not a unit stub. The
status is the real first and second lines. `test_should_pause_for_the_login_when_the_tick_resets_a_plan_wait_logged_out`
(`:1871`) asserts the real first line starts `Paused.` and ends `REASON_LOGIN` (`:1905-1907`).

### Contract: one `pause_reason`, no design or schema edit

- `grep -rn "pause_reasons" runtime/` prints nothing.
- `git diff 37b5ebaf...8e855762 --stat -- '*/designs/*' 'designs/*' '*.schema.json'
  'runtime/celestia/shared/transports/*'` prints nothing. No `rpc` or runtime schema file is in the
  changed list.
- The diff is 24 files: 22 under `runtime/`, plus `report-9-28.md` and the spec under
  `.ai-aftifacts/implementation-artifacts/`. `control.schema.json` (`additionalProperties: false`) is
  untouched, and `control.json` keeps its one `pause_reason`.
- `ResumeDecision` is an in-process value object; no record field is added.

### AC map at `8e855762`

| AC | Code | Test |
| --- | --- | --- |
| 1 | `handle_rate_limit_usecase.py:81-82` branch; `:97-136` `_login_lost`; `:121` health at `started`; `:123-135` Escalation; `health_digest.py:41`, `:319` | `test_handle_rate_limit_usecase.py:192`, `:323`, `:286`; `test_health_digest.py:527`, `:538`; app `test_runner_app.py:1621` |
| 2 | `status_summary.py:65-72` `_state_line`, `:75-77` `_reason_is_new` (unchanged) | `test_status_summary.py:74` (pin); app `test_runner_app.py:1661-1663`, `:1819-1821` |
| 3 | `control.py:92-116` `resume_decision`; `sum_meters_usecase.py:348-382` reset; `:384-424` login; call sites `:369`, `:403`; `close_escalation_usecase.py:84-118` | `test_sum_meters_usecase.py:698`, `:824`, `:976`, `:950`, `:925`; app `test_runner_app.py:1666`, `:1727`, `:1782`, `:1824`, `:1871` |

The spec's `## Verification` records the round-5 gates, the one table, both call sites and the
keep-paused matcher. Its four gate rows match this run except gate 2: it claims `All checks passed!`,
but `ruff check` fails with one `I001`. The rest of the AC text matches.

### UAT `TC-9.28-01`

Case committed at `8e855762`; test-plan row `:656` says `NOT RUN (scenario 3 needs the User)`. Scenario 3
is marked `needs the User` in its heading and the Harness gate. **Ready for the batch.**

### Findings

1. **Blocking gate 2.** `ruff check` reports `I001` at `runtime/celestia/apps/test_runner_app.py:1`.
   One import move fixes it (`--fix --diff` shown above). The spec and report say the gate passed;
   they did not run it on this tree, or ran it before the import was added.
2. Non-blocking: pytest duration differs (`425.64s` report, `445.24s` here); the pass count `7273`
   matches.
3. The round-4 finding is fixed: `resume_decision` now returns no resume under `RATE_LIMITED` or a
   spend guard, and the app test asserts the real `claim_refusal` is set. The claim-guard edge named
   in Round 4 is now covered by the live assertion.

### What was verified, and what was not (Round 5)

Verified: all four gates with real counts (gate 2 red), four mutants, both release call sites, the live
app-level claim and status assertions, the single `pause_reason` contract, the empty design/schema
diff, the AC map, the spec Verification, and UAT case readiness.

Not verified: a live court run of `TC-9.28-01`; the auth read cost in a real outage.

## Round 6

Head `aecbb1f0` (code `50a315dc`), base `37b5ebaf`. Branch
`story/9-28-a-lost-claude-login-pauses-the-factory-and-asks-once`. Own copies:
`$TMPDIR/celestia-verify-9-28-r6/` (gates) and `$TMPDIR/celestia-verify-9-28-r6-mut/` (mutants). No VM.
No product edit. No process left running.

**Verdict: PASS.** The round-5 `I001` is gone, all four gates pass, the four mutants are killed, the
app-level status and claim assertions are live, the close text follows the final state, and the
contract is clean.

### Gates at `aecbb1f0`

| Command | Real result |
| --- | --- |
| `ruff format --check` | `1183 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest -q` | `7283 passed in 443.91s` |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` |

The earlier `I001` at `runtime/celestia/apps/test_runner_app.py:1` is resolved. The report says
`7283 passed in 437.10s`; the count matches, the duration is host load.

### Mutants in `$TMPDIR/celestia-verify-9-28-r6-mut/`

Each mutant was applied alone, the named test run, then the file restored (sha1 equal to the clean copy).

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | The comment is chosen before the resume writes: `outcome = decision.outcome`, dropping `resumed_before` | `test_should_say_the_factory_resumed_when_an_earlier_release_resumed_this_tick` | RED — `test_sum_meters_usecase.py:1043`; `1 failed, 46 deselected` |
| b | A held guard keeps the login reason: `relabel_reason=None` in `resume_decision` | `test_should_keep_the_login_pause_when_the_budget_guard_still_holds` | RED — `test_sum_meters_usecase.py:1005`; `1 failed, 46 deselected` |
| c | A login loss under a plan pause leaves the plan reason: delete the `elif state.pause_reason not in (...)` block in `_login_lost` | `test_should_relabel_a_plan_pause_to_the_login_when_the_login_is_lost` | RED — `test_handle_rate_limit_usecase.py:320`; `1 failed, 18 deselected` |
| d | The option match accepts a negation: substring match instead of exact label | `test_should_write_no_user_pause_when_the_answer_negates_the_keep_option` | RED — `test_record_decision_usecase.py:436`; `1 failed, 17 deselected` |

All four mutants are killed by the intended test.

### App-level assertions

`test_should_name_the_login_over_a_plan_pause_and_keep_the_plan_guard`
(`test_runner_app.py:1910`) seeds real files, fires the real `hook.stop-failure`, then reads the real
`control.status` (`:1953-1957`):

```python
assert store.read("control.json")["pause_reason"] == REASON_LOGIN
budget = Budget.from_document(store.read("budget.json"))
assert claim_refusal(budget, paused=False) == PLAN_LIMIT
first = status["data"]["summary"].splitlines()[0]
assert first.endswith(REASON_LOGIN)
```

`PLAN_LIMIT` is `CF409` (`budget_guard.py:15`), so the plan guard still refuses a claim while the
status first line names the login. The close text follows the final state:
`test_should_say_the_factory_resumed_when_an_earlier_release_resumed_this_tick` asserts
`LOGIN_RESUMED` when the rate-limit release resumed in the same tick (`test_sum_meters_usecase.py:1018`),
and the held-guard test asserts `LOGIN_STAYS_PAUSED_PLAN` (`:979`). The guard table is pinned in
`test_control.py:130`; the four close literals in `test_control.py:150`.

### Contract: one `pause_reason`, no design or schema edit

- `grep -rn "pause_reasons" runtime/` prints nothing.
- `git diff 37b5ebaf...aecbb1f0 --stat -- '*/designs/*' 'designs/*' '*.schema.json'
  'runtime/celestia/shared/transports/*'` prints nothing. No `rpc` or runtime schema file is changed.
- The diff is 25 files: 23 under `runtime/`, plus `report-9-28.md` and the spec under
  `.ai-aftifacts/implementation-artifacts/`. `control.schema.json` (`additionalProperties: false`) is
  untouched; `control.json` keeps one `pause_reason`.
- `ResumeDecision.relabel_reason` and `PLAN_PAUSE_REASON`/`BUDGET_PAUSE_REASON` are in-process values;
  no record field is added.

### AC map at `aecbb1f0`

| AC | Code | Test |
| --- | --- | --- |
| 1 | `handle_rate_limit_usecase.py:86-87` branch; `:102-146` `_login_lost`, incl. `:126-130` plan-to-login relabel; `:131` health at `started`; `:133-145` Escalation; `health_digest.py:41`, `:319` | `test_handle_rate_limit_usecase.py:192`, `:310`, `:341`; `test_health_digest.py:527`; app `test_runner_app.py:1621`, `:1910` |
| 2 | `status_summary.py:65-72` `_state_line`, `:75-77` `_reason_is_new` (unchanged) | `test_status_summary.py:74` (pin); app `test_runner_app.py:1821`, `:1957` |
| 3 | `control.py:99-127` `resume_decision`; `sum_meters_usecase.py:354-388` reset; `:390-440` login; call sites `:375`, `:411`; `close_escalation_usecase.py:84-118` | `test_sum_meters_usecase.py:701`, `:827`, `:953`, `:979`, `:1018`; `test_control.py:130`, `:150`; app `test_runner_app.py:1666`, `:1727`, `:1782`, `:1871`, `:1910` |

The spec's `## Verification` records the round-6 gates (`7283`), the exact-label keep-paused rule, the
final-state comment and the login-over-plan reason. It acknowledges the round-5 `I001`. It matches this
run, except the pytest duration.

### UAT `TC-9.28-01`

Case committed at `aecbb1f0`; test-plan row `:656` says `NOT RUN (scenario 3 needs the User)`. Scenario 3
is marked `needs the User` in its heading and the Harness gate. **Ready for the batch.**

### Findings

1. No blocking finding. The round-5 `I001` is fixed and the earlier round-4 guard edge is now covered:
   a held guard relabels the pause to the plan/budget reason, and the app test proves `CF409` with the
   login on the first status line.
2. Non-blocking: pytest duration differs (`437.10s` report, `443.91s` here); the pass count `7283`
   matches.
3. The keep-paused choice is now the exact option label (case/spacing normalized). A paraphrase or a
   negation writes no pause. This is narrower than round 5 and matches the round-6 contract.

### What was verified, and what was not (Round 6)

Verified: four gates with real counts, four mutants, both release call sites, the live app-level status
and `CF409` claim assertions, the final-state close text, the single `pause_reason` contract, the empty
design/schema diff, the AC map, the spec Verification count, and UAT case readiness.

Not verified: a live court run of `TC-9.28-01`; the auth read cost in a real outage.
