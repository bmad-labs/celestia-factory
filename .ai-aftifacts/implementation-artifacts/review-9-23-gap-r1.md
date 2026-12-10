# Review 9.23 — verification gap lens, round 1

- Story: 9.23 One blocked or deaf session, one restart, one question
- Range: `16bde80f..f7381f68` (build `c74a1d1b`, docs `f7381f68`)
- Read at: `f7381f68`, in a throwaway worktree under `$TMPDIR/celestia-review-gap-9-23/tree`
- Lens: is the changed behavior covered by a test that would fail if the line were wrong?
- Baseline: 267 tests in the touched modules pass. No product file changed; every mutant restored with `git checkout`.
- No `tests/uat/`, no VM, no planning edit.

## Verdict

**FAIL.** Three high gaps and six medium gaps. The named four mutants are killed; two extra mutants of the same lines survive and expose the gaps.

Counts: **3 high, 6 medium**.

## Required mutants

| Mutant | Edit | Result | Killing test |
| --- | --- | --- | --- |
| deaf clock | `wake_agent_handler.py:178-181` `_first_sent` returns `now` always | killed | `test_should_write_one_deaf_session_problem_when_the_dm_bell_stays_unproven_for_deaf_wake_min`; `test_should_keep_the_deaf_clock_when_the_last_rung_starts_the_wake_again` |
| cap | `restart_on_signal_usecase.py:198` `>=` becomes `>` | killed | `test_should_write_one_restart_limit_problem_when_the_cap_is_reached` |
| hold | `restart_on_signal_usecase.py:195-197` pause/hold guard removed | killed | `test_should_not_restart_a_stuck_session_when_the_factory_holds`; `test_should_not_restart_a_stuck_session_when_the_factory_is_paused` |
| owner key | `escalation.py:83-87` `reply_target` ignores `request_id` | killed | `test_should_send_the_reply_to_the_row_owner_when_the_escalation_is_an_obligation_escalation`; `test_should_write_the_owner_item_when_the_user_answers_an_obligation_escalation`; `test_should_read_the_owner_from_the_obligation_request_key` |

Surviving mutants (evidence for the gaps below):

| Mutant | Edit | Result |
| --- | --- | --- |
| deaf clock, item set | `_first_sent` ignores the item-set equality | 43 wake tests pass |
| cap marker | `_limit_written` guard removed | 32 restart tests pass |
| wake, empty inbox | `_forget` removed from the `not waiting` branch | 43 wake tests pass |
| restart marker | `_last_restart_at` assignment removed | 32 restart tests pass |
| one question | `_ask_limits` skip for an already-escalated owner removed | 40 sweep tests pass |
| blocked cause | `_cause` blocked branch removed | 40 sweep tests pass |
| busy recover | `_recover` call for a non-idle session removed | 32 restart tests pass |

## High findings

### H1 — A changed item set does not start a new deaf clock in any test

- **Changed surface:** `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:181` — `return started[1] if started is not None and started[0] == item_ids else now`.
- **Impacted consumer:** the `deaf-session` writer at `wake_agent_handler.py:183-197`; the runner's restart at `restart_on_signal_usecase.py:158-164`.
- **Existing test evidence:** `test_should_clear_the_deaf_clock_when_other_items_wait` (`test_wake_agent_handler.py:850`) never populates `_started`: it lands the BELL rung and changes items before `start == len(RUNGS)`. The mismatch branch is therefore never taken. `test_should_keep_the_deaf_clock_when_the_last_rung_starts_the_wake_again` exercises only the match branch.
- **Missing verification:** a test that reaches `start == len(RUNGS)` with items A, changes the waiting set to A+B, advances past `deaf_wake_min`, and asserts no `deaf-session` problem.
- **Demonstration:** mutant `deaf-clock-ignore-item-set` passes all 43 wake tests; the scratch test fails (`assert [] == ['deaf-session:po']`).
- **Consequence:** new work that arrives after a start-again cycle inherits the old clock, so the handler reports a false `deaf-session` and the runner restarts a session that is not deaf.
- **Disposition:** `patch` — extend `test_should_clear_the_deaf_clock_when_other_items_wait` to drive the full ladder first, then change the item set.

### H2 — The sweep never names `blocked-session` as a cause

- **Changed surface:** `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:363-364` (`_cause`) and `:352-353` (`_recommendation`).
- **Impacted consumer:** `OpenEscalationCommand` at `sweep_obligations_usecase.py:277-300`; the User's question for AC 4.
- **Existing test evidence:** the only `blocked-session` strings in `test_sweep_obligations_usecase.py` are the restart-limit marker text (`:1473`, `:1488`). No test builds a `BLOCKED` or `WAITING` session and asserts the cause. `test_should_name_deaf_session_as_the_cause_when_the_owner_is_deaf` covers only the deaf branch.
- **Missing verification:** a sweep test with one overdue row and a `BLOCKED` session of the same owner, asserting `The runner knows the cause: blocked-session.` and the blocked recommendation.
- **Demonstration:** mutant `blocked-cause-dropped` passes all 40 sweep tests; the scratch test fails.
- **Consequence:** a blocked owner's question ships without the cause and with the wrong recommendation, which AC 4 forbids.
- **Disposition:** `patch` — add `test_should_name_blocked_session_as_the_cause_when_the_owner_waits_on_a_prompt`.

### H3 — A restart-limit marker and an overdue row of one owner can open two questions

- **Changed surface:** `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:273-274` — `if agent in escalated: continue`.
- **Impacted consumer:** `_ask` at `:277-300`; the one-Escalation-per-owner rule (AC 4, `obligations.md` "The sweep" step 3).
- **Existing test evidence:** `test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items` has rows but no marker. `test_should_open_the_owner_escalation_when_the_restart_limit_is_reached` has a marker but no rows. No test has both.
- **Missing verification:** one sweep pass with three overdue rows and `session-restart-limit:<owner>`, asserting exactly one `OpenEscalationCommand`.
- **Demonstration:** mutant `limit-skip-for-escalated-owner-removed` passes all 40 sweep tests; the scratch test sees two commands.
- **Consequence:** the User gets two questions for one owner in the same pass, which is the failure AC 4 is written to prevent.
- **Disposition:** `patch` — add `test_should_open_one_owner_escalation_when_a_limit_marker_and_rows_share_the_owner`.

## Medium findings

### M1 — The cap test cannot see a second marker write

- **Changed surface:** `restart_on_signal_usecase.py:216-217` — `if agent in self._limit_written: return`.
- **Existing test evidence:** `test_should_write_one_restart_limit_problem_when_the_cap_is_reached` (`test_restart_on_signal_usecase.py:644`) asserts `[problem] = health.problems()`. `FakeHealth` (`modules/control/usecases/fakes.py:166-183`) stores problems in a dict keyed by the key, so a second `add` overwrites the first and the assertion still passes.
- **Missing verification:** `health.added.count("session-restart-limit:po") == 1` after two ticks at the cap.
- **Demonstration:** mutant `cap-marker-not-deduped` passes all 32 tests; the scratch assertion fails.
- **Consequence:** the real `JsonHealthProblemRepository.add` rewrites the whole file on every tick at the cap; the test would not catch the per-tick rewrite the plan's risk section forbids.
- **Disposition:** `patch` — assert the fake's `added` list, or use a fake that records every call.

### M2 — The marker's "last at" time is never asserted

- **Changed surface:** `restart_on_signal_usecase.py:210` (`_last_restart_at[agent] = now`) and `:218-222` (message).
- **Existing test evidence:** the cap test asserts `"restarted it 2 times"` and `"(blocked-session)"` only. No test asserts the timestamp.
- **Missing verification:** `"the last at 2026-11-02T09:20:00"` in the marker message.
- **Demonstration:** mutant `restart-last-at-dropped` passes all 32 tests; the scratch assertion fails.
- **Consequence:** the owner question can say `last at none` while the runner did restart the session; AC 4's "names the cause the runner knows" loses the time.
- **Disposition:** `patch` — extend the cap test with the timestamp assertion.

### M3 — Emptying the inbox does not clear a deaf problem in any test

- **Changed surface:** `wake_agent_handler.py:125-128` — `_forget` on the `not waiting` branch.
- **Existing test evidence:** `test_should_clear_the_deaf_session_problem_when_a_wake_is_proven` reaches `_done`, not the `not waiting` branch. All 43 wake tests pass with the call removed.
- **Missing verification:** a test that writes the problem with no state, acks every item, then executes and asserts the problem is gone.
- **Demonstration:** mutant `wake-no-waiting-keeps-problem` passes all 43 tests; the scratch test fails.
- **Consequence:** `registry/health.json` keeps a `deaf-session` row after the work is gone, and the runner can restart a session for a problem that no longer exists.
- **Disposition:** `patch` — add the empty-inbox case beside the proven-wake case.

### M4 — A busy session keeps a stale restart-limit marker in every test

- **Changed surface:** `restart_on_signal_usecase.py:165-166` — `_recover` for a non-idle, non-stuck session.
- **Existing test evidence:** the BUSY case in `test_should_enqueue_no_step_when_the_session_is_not_due` (`:200`) has no health marker. `test_should_clear_the_stuck_clock_and_its_marker_when_the_session_is_idle_again` covers only `IDLE`.
- **Missing verification:** a `BUSY` session with `session-restart-limit:<agent>` and an empty health list after one tick.
- **Demonstration:** mutant `busy-recover-dropped` passes all 32 tests; the scratch test fails.
- **Consequence:** a working session keeps showing the restart-limit row to the DM, contrary to the plan's deviation 5.
- **Disposition:** `patch` — add the BUSY recovery case.

### M5 — The deaf message never names a proven wake

- **Changed surface:** `wake_agent_handler.py:220-221` sets `_last_proven`; `:190` reads it.
- **Existing test evidence:** the only message assertion is `"po is idle; its wake none is still unproven after 10 minutes"` (`test_wake_agent_handler.py:365`). No test proves a wake, then lets the session go deaf again, and asserts `wake w-1`.
- **Missing verification:** a proof followed by a new unproven cycle, asserting the last proven id in the message.
- **Demonstration:** setting `_last_proven` to a constant `"none"` changes no test result; the read path is unexercised.
- **Consequence:** AC 2's "names the session and its last proven wake" can regress to `none` with every test green.
- **Disposition:** `patch` — extend the deaf test to prove one wake first.

### M6 — The changed-item `_forget` never clears `_reported` in any test

- **Changed surface:** `wake_agent_handler.py:139-142` — `_forget` when `state.item_ids != item_ids`.
- **Existing test evidence:** as in H1, `test_should_clear_the_deaf_clock_when_other_items_wait` never reaches `_started` or `_reported`, so removing this `_forget` changes nothing in the suite.
- **Missing verification:** report a problem for items A, change the set to B, and assert B can report again after `deaf_wake_min`.
- **Demonstration:** the surviving `deaf-clock-ignore-item-set` mutant and the unchanged 43-pass result show the branch is not observed.
- **Consequence:** after one report, a new item set stays silent for the life of the handler process.
- **Disposition:** `patch` — same test as H1, plus a second report assertion.

## Branch-to-test map

`none` means no test fails when the branch is inverted or dropped. Test names are in the file named by the first column.

| Site | Branch | Test that fails |
| --- | --- | --- |
| `session_environment.py:46` | survey key present | `test_should_put_the_feedback_survey_off_in_the_agent_environment_when_a_role_session_starts` |
| `runtime/settings/*.json` (7) | survey key in each `env` | `test_should_disable_the_feedback_survey_when_any_role_settings_render` (param over every template) |
| `config.py:52-54` | three timeout fields | `test_should_read_the_three_stuck_session_waits_when_timeouts_set_them`; `_obligation_waits` |
| `wake_agent_handler.py:118` | BUSY is proven | existing `_done` tests |
| `wake_agent_handler.py:122-124` | acked item proves the wake | existing ack test |
| `wake_agent_handler.py:125-128` | no waiting clears state and health | **none** (M3) |
| `wake_agent_handler.py:139-142` | changed item set clears state and health | **none** (M6) |
| `wake_agent_handler.py:145-146` | first-sent computed then reported | first deaf test |
| `wake_agent_handler.py:151-153` | start-again keeps the clock | `test_should_keep_the_deaf_clock_when_the_last_rung_starts_the_wake_again` |
| `wake_agent_handler.py:165-167` | one "no rung" log per wake | `test_should_log_reached_no_rung_once_per_wake_when_the_keys_rung_stays_shut` |
| `wake_agent_handler.py:178-179` | state carries `first_sent_at` | first deaf test |
| `wake_agent_handler.py:180-181` | `_started` match keeps clock | keep-clock test |
| `wake_agent_handler.py:181` | `_started` mismatch starts new clock | **none** (H1) |
| `wake_agent_handler.py:185-186` | one report per cycle | first deaf test |
| `wake_agent_handler.py:187-188` | report only after `deaf_wake_min` | first deaf test (message minute) |
| `wake_agent_handler.py:192-196` | health write fault logs | **none** |
| `wake_agent_handler.py:199-205` | config fault keeps default | **none** |
| `wake_agent_handler.py:209-215` | proven / empty / changed clears key | proven test only; empty and changed **none** (M3, M6) |
| `wake_agent_handler.py:220-221` | last proven wake recorded | **none** (M5) |
| `restart_limits.py:13-22` | deaf cause | `test_should_name_the_deaf_cause_when_the_idle_session_has_the_problem` |
| `restart_limits.py:22` | blocked / waiting cause | `test_should_name_the_blocked_cause_when_the_session_waits_on_a_prompt` |
| `restart_limits.py:23` | no cause | `test_should_answer_no_cause_when_the_session_is_idle_and_not_deaf` |
| `restart_limits.py:28` | due at the minute | `test_should_answer_due_at_the_minute_when_the_onset_is_old_enough` |
| `restart_on_signal_usecase.py:158-164` | cause branch | blocked and deaf restart tests |
| `restart_on_signal_usecase.py:160` | config fault skips stuck path | **none** |
| `restart_on_signal_usecase.py:192` | onset from `deaf-session.since` | `test_should_restart_a_deaf_idle_session_when_its_problem_lasts_blocked_session_restart_min` |
| `restart_on_signal_usecase.py:193-194` | not due yet | blocked restart test (first tick) |
| `restart_on_signal_usecase.py:195-197` | pause / hold | hold and pause tests |
| `restart_on_signal_usecase.py:198-200` | cap reached writes marker | cap test |
| `restart_on_signal_usecase.py:201-205` | restart-reason fault | **none** |
| `restart_on_signal_usecase.py:206` | stuck step uses `signal-restart` | blocked and deaf tests |
| `restart_on_signal_usecase.py:207-208` | only a stuck restart counts | `test_should_not_count_a_runtime_update_restart_as_a_stuck_restart` |
| `restart_on_signal_usecase.py:209` | onset resets after restart | **none** |
| `restart_on_signal_usecase.py:210` | last restart time recorded | **none** (M2) |
| `restart_on_signal_usecase.py:216-217` | one marker per cap | **none** (M1) |
| `restart_on_signal_usecase.py:224-228` | marker write fault | **none** |
| `restart_on_signal_usecase.py:233-239` | recover drops clock and marker | `test_should_clear_the_stuck_clock_and_its_marker_when_the_session_is_idle_again` |
| `restart_on_signal_usecase.py:165-166` | recover for a non-idle healthy session | **none** (M4) |
| `restart_on_signal_usecase.py:243-247` | config read fault | **none** |
| `restart_on_signal_usecase.py:251-255` | health read fault | **none** |
| `restart_on_signal_usecase.py:264-268` | control read fault | **none** |
| `sweep_obligations_usecase.py:174-179` | deaf set from health | `test_should_name_deaf_session_as_the_cause_when_the_owner_is_deaf` |
| `sweep_obligations_usecase.py:180-184` | blocked set from registry | **none** (H2) |
| `sweep_obligations_usecase.py:185-189` | login set from health | **none** (defer: 9.28 writes it) |
| `sweep_obligations_usecase.py:190-195` | limit markers | cap marker test |
| `sweep_obligations_usecase.py:245-263` | group all due rows of one owner | one-escalation test |
| `sweep_obligations_usecase.py:273-274` | marker owner already escalated | **none** (H3) |
| `sweep_obligations_usecase.py:281-285` | episode from rows or marker | one-escalation and cap-marker tests (request id) |
| `sweep_obligations_usecase.py:286-287` | one question per pass | one-escalation test |
| `sweep_obligations_usecase.py:288-300` | command fields (question, options, story) | one-escalation, deaf-cause, cap-marker tests |
| `sweep_obligations_usecase.py:369-378` | open owner question / read fault | no-second test; fault **none** |
| `sweep_obligations_usecase.py:303-310` | question names rows and cause | one-escalation and deaf-cause tests |
| `sweep_obligations_usecase.py:312-323` | context rows / marker | **none** |
| `sweep_obligations_usecase.py:346-357` | recommendation marker / deaf / blocked / login / none | marker and deaf tests; blocked and login **none** (H2, defer) |
| `sweep_obligations_usecase.py:359-367` | cause deaf / blocked / login | deaf test; blocked **none** (H2); login **none** (defer) |
| `escalation.py:83-87` | owner from request id | `test_should_read_the_owner_from_the_obligation_request_key` |
| `escalation.py:86` | empty owner falls back | **none** |
| `escalation.py:87` | non-owner falls back | same test (runner and agent cases) |
| `escalation.py:62-63` | `request_id` on the entity | `test_should_keep_the_request_id_when_the_escalation_is_rebuilt` |
| `github_watch.py:198` | reply item uses `reply_target` | `test_should_send_the_reply_to_the_row_owner_when_the_escalation_is_an_obligation_escalation` |
| `watch_github_usecase.py:176` | reader from the escalation | `test_should_write_the_owner_item_when_the_user_answers_an_obligation_escalation` |
| `watch_github_usecase.py:458-467` | `_append_item` passes `request_id` | same watch test |
| `health_digest.py:320-325` | `deaf-session` maps to its check | `test_should_report_a_deaf_session_problem_as_the_deaf_session_check` |
| `health_digest.py:326` | other keys stay `health-problem` | existing recorded-problems test |
| `runner_app.py:626-628`, `:1021` | wiring | `test_runner_app.py` builds the runner |

## Deferred, not counted

- `sweep_obligations_usecase.py:185-189`, `:356-357`, `:365-366` — `claude-login` cause. Story 9.28 writes the key; the spec says read it when present. No test is possible without a writer; defer to 9.28.
- `restart_on_signal_usecase.py:209` — onset reset after a stuck restart. The step-exists guard hides the regression; the second restart is still `blocked_session_restart_min` apart in the cap test. Low.
- Fault paths with no test: `_settings`, `_deaf_since`, `_control`, health `add`/`remove` exceptions, `_deaf_wake_min`, `_owner_question_open` read fault, `reply_target` empty owner. Each logs and keeps a safe default; no AC depends on the log. Low.

## Verification performed

- Clean targeted run at `f7381f68`: 267 passed in 0.87 s (`wake`, `restart`, `sweep`, `escalation` rules, `github_watch` rules, `watch_github`).
- Nine mutants run in the throwaway worktree; seven survived and are listed above.
- Six scratch tests were added to the copy only, run clean (6 passed), then used to kill the six surviving mutants. All product and test files restored; `git status` clean in the worktree.
- Not verified: no full suite, no VM, no UAT. The full-suite gate is the Story report's claim, not this review's.
