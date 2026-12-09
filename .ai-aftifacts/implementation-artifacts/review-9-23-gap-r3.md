# Review 9.23 — verification gap lens, round 3

- Story: 9.23 One blocked or deaf session, one restart, one question
- Range: `a831ee26..254bc6a6` (fix `b85442b2`, docs `254bc6a6`)
- Read at: `254bc6a6`, in a throwaway worktree at `$TMPDIR/celestia-review-gap-9-23-r3/tree`
- Lens: can each round-3 fix fail a test?
- Baseline: 188 tests pass (`test_wake_agent_handler.py` 51,
  `test_restart_on_signal_usecase.py` 43, `test_sweep_obligations_usecase.py` 48,
  `test_obligations.py` 46). Every mutant ran in that copy only; each file restored with
  `git checkout --`, then `git diff 254bc6a6` and `git status --porcelain` were empty.
- No `tests/uat/`, no VM, no planning edit, no product edit. Host was macOS; no VM was started.

## Verdict

**FAIL.** Each of the nine required round-3 fixes has a named test that goes red when the fix is
reverted. Two medium gaps remain: the M1 test pins the restart but not the key clear in the same
guard, and the reopen test pins one close only, so the newest-close choice is unpinned.

Counts: **0 high, 2 medium**.

## Required mutants

Each row reverts one round-3 fix in the copy and runs the named test.

| Fix | Reverted line | Result | Killing test |
| --- | --- | --- | --- |
| re-arm | `wake_agent_handler.py:154` `_reported.discard` removed | killed | `test_should_report_again_when_a_new_item_set_replaces_a_cleared_deaf_cycle` (:589) — `right contains one more item: 'deaf-session:po'` |
| cap reset | `restart_on_signal_usecase.py:276` `_stuck_restarts.pop` removed | killed | `test_should_give_a_recovered_session_a_second_restart_episode` (:783) — `AttributeError: 'NoneType' object has no attribute 'sessions'` |
| one marker question, rows | `sweep_obligations_usecase.py:317-320` rows reverted to `()` | killed | `test_should_name_the_overdue_rows_when_the_restart_limit_opens_the_question` (:1690) — the question is `ASMODAY has a session the runner cannot keep alive...`, no row key |
| one marker question, record | `sweep_obligations_usecase.py:307-309` `if opened:` removed | killed | `test_should_not_record_the_escalation_when_an_owner_question_is_already_open` (:1736) — 3 escalation records, expected `[]` |
| ended-agent marker | `restart_on_signal_usecase.py:181-183` marker loop removed | killed | `test_should_clear_the_restart_limit_marker_of_a_session_that_ended_mid_run` (:810) — marker still open |
| markers-read flag | `restart_on_signal_usecase.py:305` flag moved before the read | killed | `test_should_clear_the_restart_markers_after_a_health_read_fault` (:839) — `session-restart-limit:po` still open |
| liveness with an unacked item, guard | `restart_on_signal_usecase.py:187-190` guard removed | killed | `test_should_not_restart_a_dead_session_that_still_has_an_unacked_item` (:853) — a `signal-restart` step |
| liveness with an unacked item, key clear | `restart_on_signal_usecase.py:189` `_clear_deaf` removed, `continue` kept | **survived** | none — see M1: 43 restart tests pass |
| `_recover` clear | `restart_on_signal_usecase.py:278` `_clear_deaf` removed | killed | `test_should_clear_the_deaf_key_when_a_busy_session_is_working_again` (:879) — key still open |
| reopen, rule | `obligations.py:132` `row.owner in reopen` dropped | killed | `test_should_offer_the_escalation_again_when_the_owner_question_closed` (`test_obligations.py:432`) — no `escalation` action |
| reopen, sweep call | `sweep_obligations_usecase.py:163` `reopen` reverted to `frozenset()` | killed | `test_should_open_a_new_owner_question_when_the_first_is_closed_and_the_rows_stay_overdue` (:1754) — no second command |
| reopen, episode suffix | `sweep_obligations_usecase.py:341-344` close suffix removed | killed | same test — second `request_id` equals the first |
| unknown status | `wake_agent_handler.py:132` `if status is not None:` removed | killed | `test_should_keep_the_deaf_session_problem_when_the_agent_status_is_unknown` (:620) — `assert {} != {}` |

Two sub-line checks also hold: `_ask` answering `True` for an id already asked in the same pass
(`sweep_obligations_usecase.py:346-347`) is killed by
`test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items`
(:1437); `_closed_at`'s `closed is None` skip (`:230`) is reached by
`test_should_not_record_the_escalation_when_an_owner_question_is_already_open`.

## Medium findings

### M1 — The liveness test pins the restart, not the deaf key the same guard clears

- **Changed surface:** `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:189`
  — `self._clear_deaf(entry.agent_id)` inside the liveness guard (`:187-190`).
- **Impacted consumer:** the health digest's `deaf-session` row and the sweep's `_cause` for a
  registry entry whose pid is gone but which is still in `live_ids`.
- **Existing test evidence:** `test_should_not_restart_a_dead_session_that_still_has_an_unacked_item`
  (`test_restart_on_signal_usecase.py:853`) asserts only `target._stop.read() is None` (`:876`).
  Removing `:189` and keeping `continue` leaves all 43 restart tests green. The older
  `test_should_not_restart_a_session_whose_process_is_gone` (`:733`) also asserts only no stop.
- **Missing verification:** `assert health.problems() == []` after the tick, as
  `review-9-23-gap-r2.md` M1 asked for.
- **Demonstration:** with `:189` removed and that assertion added to `:876`, the test fails at
  `assert health.problems() == []`; the key is still open. The same assertion passes at the head.
  The guard itself is killed (a `signal-restart` step appears), so only the clear is unpinned.
- **Consequence:** a dead session with an unacked item keeps `deaf-session:<agent>`. The orphan
  loop skips it because the entry is still in `live_ids`, so the digest reports a session the runner
  never proved deaf, and the sweep can name `deaf-session` for an Agent that no longer runs.
- **Disposition:** `patch` — add `assert health.problems() == []` to
  `test_should_not_restart_a_dead_session_that_still_has_an_unacked_item`.

### M2 — The reopen is pinned for one close only; the newest-close choice is unpinned

- **Changed surface:** `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:232`
  — `closed[owner] = max(closed.get(owner, escalation.opened_at), escalation.opened_at)` in
  `_closed_at` (`:225-233`), which feeds the episode suffix in `_ask` (`:341-344`).
- **Impacted consumer:** a third owner question after a second close, when the same rows stay
  overdue.
- **Existing test evidence:**
  `test_should_open_a_new_owner_question_when_the_first_is_closed_and_the_rows_stay_overdue`
  (`test_sweep_obligations_usecase.py:1754`) seeds one closed question (`:1759-1773`), so `max`
  and any other pick give the same id. `test_should_offer_the_escalation_again_when_the_owner_question_closed`
  (`test_obligations.py:432`) tests the rule, not the id. Changing `:232` to `min(...)` leaves the
  committed sweep module green.
- **Missing verification:** two closed episodes for one owner, then assert the third `request_id`
  differs from both earlier ids.
- **Demonstration:** a scratch test (three sweeps, two open/close pairs) passes at the head; with
  `:232` as `min(...)`, the third `request_id` equals the second and
  `assert third.request_id not in {first.request_id, second.request_id}` fails. The scratch test
  ran only in the copy and was deleted.
- **Consequence:** the second reopen reuses a closed id. The real handler finds the earlier record
  and returns it, or raises `CF104` when the context moved, so the third question never opens. The
  round-2 high (Q1: a closed owner question never reopens) comes back on the next close, and no
  committed test fails.
- **Disposition:** `patch` — add the two-close case to `test_sweep_obligations_usecase.py`, asserting
  the third id differs from both earlier ids.

## Verification performed

- Clean targeted run in the copy at `254bc6a6`: 188 passed.
- Fifteen mutants: thirteen killed, two survived (the liveness key clear, M1; `_closed_at`'s
  `max` replaced by `min`, M2).
- Two scratch demonstrations in the copy (the M1 key assertion, the two-close reopen); both removed.
- Copy left clean: `git status --porcelain` empty, `git diff 254bc6a6` empty, `HEAD` is `254bc6a6`.
- Not verified: no full suite, no VM, no UAT. The gates in the report are the report's claim, not this
  review's.
