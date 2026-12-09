# Review 9.23 — verification gap lens, round 5 (final)

- Story: 9.23 One blocked or deaf session, one restart, one question
- Range: `f22cd4ea..f42ac561` (fix `86bcc5b2`, docs `f42ac561`)
- Read at: `f42ac561`, in a throwaway worktree at `$TMPDIR/celestia-review-gap-9-23-r5/tree`
- Lens: can each round-5 fix fail a test?
- Context: `review-9-23-gap-r4.md`, `review-9-23-blind-r4.md`, `report-9-23.md` (`## Round 5`), spec, `epics.md`.
- Baseline: 152 tests pass (`test_wake_agent_handler.py`, `test_restart_on_signal_usecase.py`,
  `test_sweep_obligations_usecase.py`). Every mutant ran in that copy only; each file restored with
  `git checkout --`, then `git diff f42ac561` and `git status --porcelain` were empty.
- No `tests/uat/`, no VM, no planning edit, no product edit. Host was macOS on AC power; no VM ran.

## Verdict

**FAIL.** Five of the six round-5 fixes have a named test that goes red when the fix is reverted. The
STARTING rule is half pinned: `_recover` is killed by the new cap test, but the `_settle` half has no
test. One medium gap remains.

Counts: **0 high, 1 medium**.

## Required mutants

Each row reverts one round-5 fix or one sub-branch in the copy and runs the named test or the whole
targeted set.

| Fix | Reverted line | Result | Killing test |
| --- | --- | --- | --- |
| STARTING rule, `_recover` | `restart_on_signal_usecase.py:312-314` `if entry.status is not SessionStatus.STARTING:` guard removed, `_clear_deaf` unconditional | killed | `test_should_hit_the_cap_on_the_second_deaf_episode_when_boot_tick_keeps_the_key` (:1006) — `AssertionError: assert 'session-restart-limit:po' in set()` at :1050 |
| STARTING rule, `_settle` | `restart_on_signal_usecase.py:238-240` STARTING early return removed | **survived** | none — 47 restart tests pass; see M1 |
| owner fallback | `sweep_obligations_usecase.py:237-239` `unparsed[owner] = escalation.id` → `continue` | killed | `test_should_reopen_the_owner_question_when_the_closed_line_holds_no_time` (:1860) — `ValueError: not enough values to unpack (expected 1, got 0)` |
| `ValueError` guard | `wake_agent_handler.py:219` `except (FactoryError, OSError, ValueError)` → `(FactoryError, OSError)` | killed | `test_should_not_write_a_second_problem_when_the_health_read_raises_a_value_error` — `ValueError: health.json is not JSON` escapes `execute` |
| proven-wake reset | `restart_on_signal_usecase.py:188-190` `_deaf_seen` diff loop removed | killed | `test_should_reset_the_restart_count_when_a_proven_wake_clears_the_deaf_key` (:931) — `AttributeError: 'NoneType' object has no attribute 'sessions'` at :958, no step |
| ack reset | `restart_on_signal_usecase.py:203` `_reset_restarts` removed from the ack branch | killed | `test_should_reset_the_restart_count_when_the_agent_acks_its_work` (:963) — `AttributeError: 'NoneType' object has no attribute 'sessions'` at :1001, no step |
| fault guard | `wake_agent_handler.py:221` `return True` → `return False` | killed | `test_should_not_write_a_second_problem_when_the_health_read_faults` — `AssertionError` at :666, `health.added` holds two `deaf-session:po` entries |

## Medium finding

### M1 — The `_settle` half of the STARTING rule is unpinned

- **Changed surface:** `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:238-240`
  — `if entry.status is SessionStatus.STARTING: self._healthy_since.pop(...); return`, the "a booting
  session is not healthy yet" half of the round-5 high fix.
- **Impacted consumer:** a session at `session_restart_cap` that was restarted and then stays
  `STARTING` for `blocked_session_restart_min`; the next IDLE tick's `_stuck_step` cap decision at
  `:279`.
- **Existing test evidence:** `test_should_hit_the_cap_on_the_second_deaf_episode_when_boot_tick_keeps_the_key`
  (`test_restart_on_signal_usecase.py:1006`) calls `_settle` on its `STARTING` tick but the next tick
  is stuck, so `_settle` is not reached again and the `_healthy_since` value is never read. Removing
  `:238-240` leaves all 47 restart tests green. No other test file constructs the use case:
  `grep -rln "RestartSessionsRequest" --include='test_*.py' runtime` names only
  `test_restart_on_signal_usecase.py`.
- **Missing verification:** a session with restart count 1, cap 1, a live `deaf-session` key and one
  waiting item; keep it `STARTING` across `blocked_session_restart_min` of ticks, then assert
  `target._stuck_restarts == {"po": 1}` (or tick IDLE and assert the limit marker instead of a second
  step).
- **Demonstration:** a scratch test built as above passed at `f42ac561` and failed with `:238-240`
  removed: `AssertionError` at `assert target._stuck_restarts == {"po": 1}`, because `_settle` reset
  the count to `{}` after a 10-minute boot. The scratch test ran only in the copy and was deleted.
- **Consequence:** a slow or hung boot longer than `blocked_session_restart_min` is read as a real
  recovery. The count resets, the cap stops binding, and the session gets another restart while the
  same deaf episode and waiting item still stand. AC 3 ("inside the Profile restart limits") and the
  cap marker fail for that boot. The `_recover` half of the fix stops the key from vanishing on
  `STARTING`; this half is what stops the boot time from being counted as healthy, and it is the half
  no test protects.
- **Disposition:** `patch` — add
  `test_should_not_count_a_lingering_boot_as_healthy_time` to
  `test_restart_on_signal_usecase.py`, built like the scratch test above (cap 1, one deaf restart,
  `STARTING` for `blocked_session_restart_min`, assert `target._stuck_restarts == {"po": 1}`).

## Verification performed

- Clean targeted run in the copy at `f42ac561`: 152 passed.
- Seven required mutants on the round-5 fix lines and sub-branches: six killed, one survived (M1).
- One scratch probe in the copy (the lingering-boot reset): passed at the head, failed under the
  `_settle` mutant, then deleted.
- Copy left clean: `git status --porcelain` empty, `git diff f42ac561` empty, `HEAD` is `f42ac561`;
  the three touched source files hash equal to their `f42ac561` blobs.
- Not verified: no full suite, no VM, no UAT. The gates in the report are the report's claim, not this
  review's.
