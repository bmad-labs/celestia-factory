# Verification gap review: Story 9.23 — round 7 (final)

Commit read: `fe94ef08`. Range `b87875b5...fe94ef08`. Story base `16bde80f`.
Lens: can each round-7 fix fail a test? Read-only review. No product edit, no UAT, no VM, no planning edit.

Read in an own copy at `$TMPDIR/celestia-review-gap-9-23-r7/tree`, a detached worktree from `fe94ef08`; removed after the
review. The three fixes named for this round are the ones the report records under `## Round 8` and commit
`741127fc`: the `BUSY` reset, the deleted `_deaf_seen`, and the run-keyed notice. The report `## Round 7` commit
`d8189842` adds the blocked-key pin only.

Verdict: **FAIL**. 3 fixes, 3 pins, 0 high, 1 medium. Each named fix dies under its revert. The medium is a
regression that the deletion also made, and no test covers it.

## Fix-pin checks (mutation in the copy)

| Fix | Mutant | Red, as run | Result |
| --- | --- | --- | --- |
| `BUSY` reset, `restart_on_signal_usecase.py:211-213` | the three lines removed | `test_should_reset_the_restart_count_when_a_proven_wake_shows_the_agent_busy`: `AttributeError: 'NoneType' object has no attribute 'sessions'` at `:959` (no second step) | killed |
| the deleted `_deaf_seen`, old `:191-193` | field and difference loop restored | `test_should_not_restart_again_when_a_new_item_clears_the_deaf_key`: `assert Shutdown(...) is None` at `:1191` | killed |
| run-keyed notice, `:404` | id back to `runner:notice:restart:{session_id}` | `test_should_write_a_notice_for_each_restart_of_one_session`: `assert 1 == 2` at `:1225` | killed |

Also checked, because the fix comment says "only this status resets" and the tests only show the positive case:

| Rule | Mutant | Red | Result |
| --- | --- | --- | --- |
| only `BUSY` resets | reset moved out of the `BUSY` guard, for every non-idle status | 4 tests fail: `test_should_hit_the_cap_when_a_starting_tick_sits_between_two_stuck_episodes`, `test_should_hit_the_cap_on_the_second_deaf_episode_when_boot_tick_keeps_the_key`, `test_should_not_count_a_lingering_boot_as_healthy_time`, `test_should_keep_the_stuck_clock_across_a_boot_tick` | killed |
| blocked keeps the key (report `## Round 7`) | `_forget` restored in the non-idle branch, `wake_agent_handler.py:130-133` | 3 tests fail: `test_should_keep_the_deaf_key_when_the_session_is_blocked` and the two waiting/unknown tests | killed |

## Finding

### Medium — an ended session's restart count and stuck clock pass to the next session

- **Changed surface:** the deletion of the `_deaf_seen` difference loop, which was at
  `restart_on_signal_usecase.py:191-193` in `b87875b5` and is absent at `fe94ef08`. The resets that remain are
  the `BUSY` status (`:211-213`), the ack (`:196-200`), and healthy time (`:243`).
- **Impacted consumer or site:** the key cleanup for an ended session at `restart_on_signal_usecase.py:182-185`
  (or the dead-entry branch at `:192-195`) runs `self._clear_deaf(agent)` and drops the key, so the next entry
  with that id does not inherit the *state*. The count and the clock are keyed by `agent_id` only (`:95`
  `_stuck_restarts`, `:94` `_stuck_since`), and no reset runs on either path. A launch after an ended session
  (`launch_session_handler.py:376-385` writes a new `started_at` and possibly a new `session_id`) therefore
  inherits both.
- **Existing test evidence:**
  - `test_should_clear_the_restart_limit_marker_of_a_session_that_ended_mid_run` (`test_restart_on_signal_usecase.py:817`)
    clears the health marker only. It asserts `health.problems() == []`; it never starts a new session and never
    checks a step.
  - `test_should_not_restart_again_when_a_new_item_clears_the_deaf_key` (`:1147`) removes the key with the same
    live session. It does not end the session.
  - A symbol search of the module shows no test that changes `session_id`: the only ids are `SESSION` at `:169`
    and `:652`. No test in the module asserts `_stuck_restarts` across an ended session.
- **Missing verification:** a test that uses `session_restart_cap=1`, restarts a deaf session once, ends it,
  runs a tick with no entry, starts a new `session_id` for the same agent in `BLOCKED` (or deaf), and asserts a
  `signal-restart` step exists and `session-restart-limit:po` is absent.
- **Demonstration:** a probe in the copy, at `fe94ef08`, with cap 1: restart 1, then registry empty, one empty
  tick, then a new session id (`0…0`, pid 9999) that is blocked and deaf. Result:
  `target._stuck_restarts == {'po': 1}`, `session-restart-limit:po` open, `_stop.read()` is `None`. With the
  `_deaf_seen` loop restored, the same probe passes and writes the step. The new session gets no restart at all.
- **Consequence:** a fresh session that is blocked or deaf before it shows `BUSY` (or reads healthy for
  `blocked_session_restart_min`) is escalated with zero restarts. AC 3 says the restarted Agent reads its inbox
  and decides; for this session the runner never restarts it, and the owner's court can freeze until the User
  answers. This contradicts `09-story-pipeline/obligations.md:85` ("at most `session_restart_cap` times per
  session per Factory start"): a new session is not the session that spent the cap.
- **Disposition:** `patch` — at `:182-185`, reset the count and the clock when the key of an ended session is
  dropped (or key `_stuck_restarts` by `session_id`); add
  `test_should_not_let_a_new_session_inherit_the_restart_count_of_an_ended_one` to
  `test_restart_on_signal_usecase.py`.

## Notes

1. The run-keyed notice test asserts two notices and two ids, but not that a retry of one step keeps one id.
   The code is deterministic (`entry.started_at`), so this is not a missed regression of this fix.
2. The `BUSY` reset test uses one unacked item, so a mutant that skips the reset while work waits also dies.
3. `_recover` still clears the key on `BUSY`; the handler proves a wake on `BUSY` too. Unchanged and not scored.
4. The deleted loop also covered a key dropped while the session stayed live and not acked. That is the
   behaviour the round-8 new-item test now forbids; the ended-session path is the part it lost.

## Verification performed

- Copy at `fe94ef08`; `pytest` over `test_restart_on_signal_usecase.py` and `test_wake_agent_handler.py`:
  **107 passed**. The four named tests: **4 passed**.
- Five mutants: the three named fixes, the over-broad `BUSY` rule, and the blocked-key guard: **five killed**.
- Probe `runtime/test_probe_gap_r7.py` in the copy only: **fails at `fe94ef08`**; **passes with the
  `_deaf_seen` loop restored**. File removed; no probe added to the repo.
- Restored: both product files hash to the `fe94ef08` blobs
  (`7c16356f…` and `6b9159f9…`); `git diff fe94ef08` empty; worktree removed; nothing left running.
- Not verified: full suite, installer tests, VM, UAT. The report's gate claims are not this review's evidence.
