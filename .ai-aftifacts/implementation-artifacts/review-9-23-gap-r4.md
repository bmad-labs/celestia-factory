# Review 9.23 — verification gap lens, round 4

- Story: 9.23 One blocked or deaf session, one restart, one question
- Range: `254bc6a6..f22cd4ea` (fix `b33df5f0`, docs `f22cd4ea`)
- Read at: `f22cd4ea`, in a throwaway worktree at `$TMPDIR/celestia-review-gap-9-23-r4/tree`
- Lens: can each round-4 fix fail a test?
- Baseline: 192 tests pass (`test_wake_agent_handler.py` 52,
  `test_restart_on_signal_usecase.py` 44, `test_sweep_obligations_usecase.py` 50,
  `test_obligations.py` 46). Every mutant ran in that copy only; each file restored with
  `git checkout --`, then `git diff f22cd4ea` and `git status --porcelain` were empty.
- No `tests/uat/`, no VM, no planning edit, no product edit. Host was macOS; no VM was started.

## Verdict

**FAIL.** Each of the five round-4 fixes has a named test that goes red when its main line is
reverted. Three medium gaps remain: the count-reset rule is unpinned on its proven-wake path and on
its ack path, and the new health-read fault guard is unpinned.

Counts: **0 high, 3 medium**.

## Required mutants

Each row reverts one round-4 fix or one sub-branch in the copy and runs the named test or the whole
targeted set.

| Fix | Reverted line | Result | Killing test |
| --- | --- | --- | --- |
| count reset, immediate | `restart_on_signal_usecase.py:236-238` `_settle` replaced by an unconditional `_reset_restarts` | killed | `test_should_hit_the_cap_when_a_starting_tick_sits_between_two_stuck_episodes` (:878) — `assert target._stop.read() is None` fails, a third episode restarts |
| count reset, `_recover` | `restart_on_signal_usecase.py:305` `_stuck_restarts.pop` restored in `_recover` | killed | same test (:878) — the `STARTING` tick resets the count and the cap does not bind |
| count reset, stale healthy clock | `restart_on_signal_usecase.py:206` `_healthy_since.pop` removed | killed | same test (:878) — the second `STARTING` tick reuses the first clock and resets |
| key rebuild | `wake_agent_handler.py:199-202` reverted to `if entry.agent_id in self._reported: return` | killed | `test_should_rebuild_the_deaf_problem_when_the_key_is_cleared_for_the_same_items` (:620) — `['deaf-session:po']` only |
| `None` guard | `sweep_obligations_usecase.py:230` `or escalation.opened_at is None` dropped | killed | `test_should_ignore_a_damaged_escalation_line_when_the_owner_episode_is_read` (:1754) — `TypeError: '>' not supported between instances of 'NoneType' and 'NoneType'` at `:232` |
| pin 1 | `restart_on_signal_usecase.py:197` `_clear_deaf` removed from the not-live branch | killed | `test_should_not_restart_a_dead_session_that_still_has_an_unacked_item` (:931) — `assert health.problems() == []` |
| pin 2 | `sweep_obligations_usecase.py:232` `max(...)` changed to `min(...)` | killed | `test_should_use_the_newest_close_when_a_second_episode_ends` (:1795) — `third.request_id not in ids` |
| count reset, proven wake | `restart_on_signal_usecase.py:188-190` `_deaf_seen` reset loop removed | **survived** | none — 44 restart tests pass; see M1 |
| count reset, ack | `restart_on_signal_usecase.py:203` `_reset_restarts` removed from the ack branch | **survived** | none — 44 restart tests pass; see M2 |
| health-read fault guard | `wake_agent_handler.py:221` `return True` changed to `return False` | **survived** | none — 52 handler tests pass; see M3 |

## Medium findings

### M1 — The proven-wake reset of the restart count is unpinned

- **Changed surface:** `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:188-190`
  — `for agent in self._deaf_seen - set(deaf_since): self._reset_restarts(agent)`, the
  "deaf key disappeared" half of the round-4 reset rule.
- **Impacted consumer:** a session at `session_restart_cap` whose `deaf-session:<agent>` key a
  proven wake cleared while the same work still waits; the next stuck episode's `_stuck_step`
  decision at `:274`.
- **Existing test evidence:** the new cap test (`test_restart_on_signal_usecase.py:878`) exercises
  the `STARTING` and healthy-time paths only; it seeds no `deaf-session` key that later disappears.
  `test_should_clear_the_deaf_problem_when_a_wake_is_proven` (`test_wake_agent_handler.py:368`) asserts
  the key is removed but never runs `RestartOnSignalUseCase`. Removing `:188-190` leaves all 44
  restart tests green.
- **Missing verification:** a session with a restart count at the cap, a live `deaf-session` key and
  one waiting item; remove the key (the proven-wake state), tick, and assert `_stuck_restarts == {}`.
- **Demonstration:** a scratch test in the copy passes at the head and fails with `:188-190` removed:
  `AssertionError` at `assert target._stuck_restarts == {}`, because the count stays `{'po': 1}`.
  The scratch test ran only in the copy and was deleted.
- **Consequence:** an Agent whose wake is finally proven, but which stays blocked, keeps its old
  count. At the cap the runner writes `session-restart-limit:<agent>` and opens the owner question
  instead of giving the session the new allowance. The round-2 second-episode rule silently stops
  applying after any proven wake.
- **Disposition:** `patch` — add
  `test_should_reset_the_restart_count_when_the_deaf_key_disappears` to
  `test_restart_on_signal_usecase.py`, built like the scratch test above (one waiting item, cap 1,
  one restart, `health.remove`, assert `target._stuck_restarts == {}`).

### M2 — The ack reset of the restart count is unpinned

- **Changed surface:** `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:203`
  — `self._reset_restarts(entry.agent_id)` in the ack branch (`:199-203`).
- **Impacted consumer:** the same `_stuck_step` cap decision (`:274`) on the tick where the Agent
  acks its last item and the deaf key is cleared.
- **Existing test evidence:** `test_should_clear_the_deaf_problem_when_the_agent_acked_every_item`
  (`test_restart_on_signal_usecase.py:703`) asserts `health.problems() == []` only; it never holds a
  restart count, rock bottom zero. Removing `:203` leaves all 44 restart tests green because the next
  tick's `_deaf_seen` loop would reset the count later.
- **Missing verification:** a restart count at the cap, a `deaf-session` key and one waiting item; on
  the next tick the Agent acks every item and the clock passes `blocked_session_restart_min`; assert
  no `session-restart-limit` problem opens.
- **Demonstration:** a scratch test in the copy passes at the head and fails with `:203` removed:
  `assert [p for p in health.problems() if p.key.startswith("session-restart-limit")] == []` sees
  `session-restart-limit:po`. The scratch test ran only in the copy and was deleted.
- **Consequence:** on the ack tick the session is still `blocked-session`; without the reset
  `_stuck_step` reaches `_write_limit` and the owner is asked about a session that just answered.
  The next tick resets the count, but the marker and question are already out.
- **Disposition:** `patch` — add `test_should_not_open_the_limit_when_the_agent_acks` to
  `test_restart_on_signal_usecase.py`, asserting the empty `session-restart-limit` list on the ack
  tick.

### M3 — The health-read fault guard in the deaf rebuild is unpinned

- **Changed surface:** `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:219-221`
  — the `except (FactoryError, OSError)` arm of `_problem_open` returning `True`.
- **Impacted consumer:** `_report_deaf` at `:199-202`, which keeps `_reported` and skips the write on
  a read fault; the health digest and the restart use case read the key's `since`.
- **Existing test evidence:** no handler test makes `health.problems()` raise. `FlakyHealth`
  (`test_restart_on_signal_usecase.py:850`) is a restart test double, not used by the handler tests.
  Changing `:221` to `return False` leaves all 52 handler tests green.
- **Missing verification:** report one deaf problem, make `health.problems()` raise once on the next
  tick, and assert `health.added == ["deaf-session:po"]`.
- **Demonstration:** a scratch test in the copy passes at the head and fails with `:221` set to
  `return False`: `health.added` holds two `deaf-session:po` entries. The scratch test ran only in the
  copy and was deleted.
- **Consequence:** one transient health-file fault makes the handler treat the open key as cleared
  and write it again with a fresh `since`. The restart use case reads that `since` as the deaf onset,
  so the stuck restart waits another `blocked_session_restart_min`, and the digest reports a newly
  deaf session.
- **Disposition:** `patch` — add `test_should_keep_the_deaf_guard_when_the_health_read_faults` to
  `test_wake_agent_handler.py`, with a `FakeHealth` whose `problems()` raises once.

## Verification performed

- Clean targeted run in the copy at `f22cd4ea`: 192 passed.
- Seven required mutants on the fix lines: seven killed (the table above).
- Three mutants on stated sub-branches: three survived (M1, M2, M3).
- Three scratch demonstrations in the copy (the proven-wake reset, the ack-tick limit, the fault
  guard); each passed at the head, failed under its mutant, and was deleted.
- Copy left clean: `git status --porcelain` empty, `git diff f22cd4ea` empty, `HEAD` is `f22cd4ea`.
- Not verified: no full suite, no VM, no UAT. The gates in the report are the report's claim, not this
  review's.
