# Review 9.23 — verification gap lens, round 2

- Story: 9.23 One blocked or deaf session, one restart, one question
- Range: `f7381f68..a831ee26` (fix `52bf46e0`, docs `a831ee26`)
- Read at: `a831ee26`, in a throwaway worktree at `$TMPDIR/celestia-review-gap-9-23-r2/tree`
- Lens: can each N-row fail a test?
- Baseline: 133 tests pass (`test_wake_agent_handler.py` 49, `test_restart_on_signal_usecase.py` 38,
  `test_sweep_obligations_usecase.py` 46). Every mutant ran in that copy only; each file restored
  with `git checkout --`, then `git diff a831ee26` showed no change.
- No `tests/uat/`, no VM, no planning edit, no product edit.

## Verdict

**FAIL.** Seven of the eight required rows have a test that kills the reverted fix. N7 has none: its
named test passes with the fix removed, and no other test in the repo fails.

Counts: **0 high, 2 medium**.

## Required mutants

Each row reverts the round 2 fix in the copy and runs the named test.

| Row | Reverted line | Result | Killing test |
| --- | --- | --- | --- |
| N1 ack | `restart_on_signal_usecase.py:177-180` ack branch removed | killed | `test_should_clear_the_deaf_problem_when_the_agent_acked_every_item` (:698) — restart enqueued, `_stop.read()` not `None` |
| N1 no entry | `restart_on_signal_usecase.py:166-169` orphan-key loop removed | killed | `test_should_clear_the_deaf_problem_of_a_session_that_has_no_registry_entry` (:720) — `health.problems()` still holds the key |
| N1 non-idle | `wake_agent_handler.py:132` `_forget` on the non-idle branch removed | killed | `test_should_clear_the_deaf_session_problem_when_the_session_is_no_longer_idle` (:538) — `assert health.open == {}` |
| N1 session end | `wake_agent_handler.py:108` `_forget` on the no-entry branch removed | killed | `test_should_clear_the_deaf_session_problem_when_the_session_ended` (:551) |
| N2 clock | `wake_agent_handler.py:147-150` first-attempt seeding removed | killed | `test_should_write_one_deaf_session_problem_when_no_rung_ever_lands` (:564) — `[] != ['deaf-session:po']` |
| N2 log | `:171-172` per-agent item set replaced by the old per-wake-id set | killed | same test — `assert 5 == 1` "reached no rung" |
| N3 | `sweep_obligations_usecase.py:278-281` per-owner `try` removed | killed | `test_should_go_on_with_the_next_marker_when_one_owner_open_fails` — `FactoryError` leaves `execute` |
| N4 | `:256` `state.overdue` reverted to `state.escalating` | killed | `test_should_name_every_overdue_row_when_one_is_not_due_to_escalate` — row B absent from the question |
| N5 (extra) | `restart_on_signal_usecase.py:101` `_clear_restart_limits()` call removed | killed | `test_should_clear_a_stale_restart_limit_marker_when_the_runner_starts` (:745) |
| N6 | `:230-235` cap check moved back above `restart_reason` | killed | `test_should_take_the_deploy_restart_at_the_cap_when_the_session_runs_an_older_sha` (:759) — `_stop.read()` is `None` |
| N7 | `:173-176` liveness guard removed | **survived** | none — see M1 |
| N8 (extra) | `:379-386` `_cause` reverted to deaf-first | killed | `test_should_name_blocked_session_as_the_cause_when_a_waiting_session_has_a_deaf_key` |
| N10 | `:311` `options=self._options(cause, marker)` reverted | killed | `test_should_offer_a_hand_restart_and_name_the_display_when_the_limit_is_reached` — options say "Ring the owner again" |
| N10 | `:362` `self._limit_text(display, marker)` reverted to `marker.message` | killed | same test — recommendation starts `delivery-manager`, not `ASMODAY` |
| N12 | `:295-297` episode reduced to the row-key prefix | killed | `test_should_open_a_new_owner_escalation_when_the_first_is_closed` — request id differs from the asserted episode |

Round 1 mediums re-checked against the committed cap test:

| Old gap | Reverted line | Result | Killing test |
| --- | --- | --- | --- |
| M1 cap dedupe | `:243-244` `if agent in self._limit_written: return` removed | killed | cap test — `assert 2 == 1` on `health.added` |
| M2 last-at | `:236` `_last_restart_at[agent] = now` removed | killed | cap test — `"the last at none"` |

## Medium findings

### M1 — The N7 test is green because the ack branch hides the dead process

- **Changed surface:** `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:173-176`
  — `if not self._live(entry): self._clear_deaf(entry.agent_id); continue`.
- **Impacted consumer:** the restart tick at `:181` (`stuck_cause`) for a registry entry whose pid is
  gone; the `deaf-session` key and the restart cap at `:230`.
- **Existing test evidence:** `test_should_not_restart_a_session_whose_process_is_gone`
  (`test_restart_on_signal_usecase.py:733-742`) builds `_deaf_health()` and
  `_target([_session(status=SessionStatus.IDLE)], commands={})`. The pid is truly dead: pid `4321` is
  absent from `FakeProcess.commands`, so `command_of` answers `None` (`fakes.py:72-73`) and
  `FakeLocks()` holds nothing, so `is_live` is False. But `_target` passes `records=None`, so the inbox
  is empty, `unacked()` answers `[]`, and the ack branch at `:177-180` clears the key and pops
  `deaf_since` first. `stuck_cause` then answers `None`, `_recover` runs, and the tick enqueues nothing
  — with or without the liveness guard. The whole sessions tree passes with `:173-176` removed:
  **366 passed**. `is_live` itself has rule tests (`test_live_session.py`), but the call site has none,
  and `RestartOnSignalUseCase` is constructed only by this test module.
- **Missing verification:** a dead session that still has one unacked item, so the ack branch cannot
  fire and the liveness guard is the only thing that stops the restart.
- **Demonstration:** with the guard removed, a scratch test that adds one `inbox.item` and the same
  `_deaf_health()` fails at `assert target._stop.read() is None` — a `Shutdown` is written for a
  session whose process is gone. With the guard in place the same test passes. The scratch test ran
  only in the copy and was deleted.
- **Consequence:** the N7 regression ships uncaught. A session that ended itself while its inbox still
  holds an unacked item is restarted as `signal-restart`, spends one of the two cap slots, and the
  second occurrence writes the false `session-restart-limit` question — the exact failure N7 names.
- **Disposition:** `patch` — extend `test_should_not_restart_a_session_whose_process_is_gone` with one
  `inbox.item` in a `FakeRecords`, and assert both `_stop.read() is None` and that the deaf key is gone.

### M2 — `_recover` never clears a deaf key in any test

- **Changed surface:** `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:263`
  — `self._clear_deaf(agent)` inside `_recover` (`:258`).
- **Impacted consumer:** the digest's `deaf-session` check (`recorded_problems` maps the key to the
  deaf check) and the owner question's `_cause` for a session that is idle with a stale key
  (`sweep_obligations_usecase.py:379-386`).
- **Existing test evidence:** the branch is reachable: a `BUSY` session with a `deaf-session` key gives
  `stuck_cause` `None` (`restart_limits.py:13-21` covers `IDLE`, `BLOCKED`, `WAITING` only) and
  `restart_reason` `None`, so the tick calls `_recover`. The only `BUSY` test,
  `test_should_clear_the_restart_limit_marker_when_a_busy_session_is_working_again` (:678), seeds
  `session-restart-limit:po` only, never a deaf key. Removing `:263` leaves 505 tests in
  `modules/sessions/` and `modules/clocks/` green.
- **Missing verification:** a `BUSY` session with `deaf-session:po` and an empty health list after one
  tick.
- **Demonstration:** the mutant `_recover-keeps-deaf-key` (line `:263` deleted) passes all 505 tests;
  no test asserts the key's removal on this path.
- **Consequence:** a working Agent keeps a `deaf-session` row. The DM's digest reports a session the
  runner never proved deaf, and if that Agent later goes `IDLE` with new unacked work the question
  names `deaf-session` from a key the Agent answered long ago.
- **Disposition:** `patch` — add the `BUSY` + deaf-key case beside the existing `BUSY` marker test,
  asserting `health.problems() == []`.

## The three named checks

| Claim from the report | Verdict |
| --- | --- |
| "the ack test really has no unacked item" | True. The test appends one `inbox.item` and one `inbox.acked` naming it; `unacked()` over those records answers `[]` (checked directly through `rules.inbox.unacked`). The test therefore exercises the empty-inbox branch, and removing it turns the test red. |
| "the dead-pid test uses a dead pid" | True, and it is not enough. Pid `4321` is missing from `FakeProcess.commands` and `FakeLocks()` is unheld, so `is_live` is False. The dead pid is real; the empty inbox makes the guard unobservable (M1). |
| "the cap test asserts the deploy restart still happens" | True. `[step] = target._stop.read().sessions` and `assert step.end_reason == "runtime-update"` (`test_restart_on_signal_usecase.py:778-779`), plus `assert health.added.count("session-restart-limit:po") == 0`. Reordering the cap above `restart_reason` makes `_stop.read()` `None` and the test errors. |

## Verification performed

- Clean targeted run in the copy at `a831ee26`: 133 passed.
- Seventeen mutants: fifteen required rows plus the two round 1 mediums. Sixteen killed, one survived
  (N7). An eighteenth checked M2 below and survived.
- Two scratch demonstrations in the copy (the N7 unacked-item case, the `unacked` check); both removed.
- Copy left clean: `git status --porcelain` empty, `git diff a831ee26 --stat` empty, `HEAD` is `a831ee26`.
- Not verified: no full suite, no VM, no UAT. The gates in the report are the report's claim, not this
  review's.
