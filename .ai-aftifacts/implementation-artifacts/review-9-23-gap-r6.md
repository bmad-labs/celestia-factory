# Review 9.23 — verification gap lens, round 6 (final)

- Story: 9.23 One blocked or deaf session, one restart, one question
- Range: `f42ac561..b87875b5` (fix `7d1a776d`, docs `b87875b5`)
- Read at: `b87875b5`, in a throwaway worktree at `$TMPDIR/celestia-review-gap-9-23-r6/tree`
- Lens: can each round-6 fix fail a test?
- Context: `review-9-23-blind-r5.md`, `report-9-23.md` (`## Round 6`), spec, `epics.md`.
- Baseline: 156 tests pass (`test_wake_agent_handler.py`, `test_restart_on_signal_usecase.py`,
  `test_sweep_obligations_usecase.py`). Every mutant ran in that copy only; each file restored with
  `git checkout --`; final `git status --porcelain` empty, `git diff b87875b5` empty, `HEAD` is
  `b87875b5`.
- No `tests/uat/`, no VM, no planning edit, no product edit outside the copy.

## Verdict

**FAIL.** All five round-6 fixes have a named test that goes red when the fix is reverted. One
sub-branch is not pinned: the wake handler's keep-the-key rule is tested for `waiting` only, not for
`blocked`, which is the J6 status.

Counts: **0 high, 1 medium**.

## Required mutants

Each row reverts one round-6 fix in the copy and runs the named test or the module.

| Fix | Reverted line | Result | Killing test |
| --- | --- | --- | --- |
| stuck-status rule (handler) | `wake_agent_handler.py:130-133` — `_forget` restored for a known non-idle status | killed | `test_should_keep_the_deaf_session_problem_when_the_session_waits_on_a_prompt` (`:541`) — `AssertionError: assert 'deaf-session:po' in {}` at `:551` |
| fault rule | `restart_on_signal_usecase.py:166-168` early return removed and `_health_problems` (`:372-378`) returns `()` | killed | `test_should_not_count_a_health_read_fault_as_a_recovery` (`:1113`) — `AssertionError: assert 'session-restart-limit:po' in set()` at `:1143` |
| newest-close-by-order | `sweep_obligations_usecase.py:232-240` restored to `newest` + `unparsed` + `setdefault` | killed | `test_should_use_the_damaged_close_when_it_is_the_newest` (`:1865`) — `AssertionError: ...endswith(':01a26000-…:escalation')` at `:1935`; the id ends `20261206T023100` |
| boot tick | `restart_on_signal_usecase.py:313-316` — `_stuck_since.pop` moved back out of the `STARTING` guard | killed | `test_should_keep_the_stuck_clock_across_a_boot_tick` (`:1080`) — `assert Shutdown(...mode=RESTART) is None` at `:1109` |
| `_settle` pin | `restart_on_signal_usecase.py:241-243` early return removed | killed | `test_should_not_count_a_lingering_boot_as_healthy_time` (`:1056`) — `AssertionError: assert {} == {'po': 1}` at `:1076` |

## Medium finding

### M1 — The handler's keep-the-key rule is pinned for `waiting`, not for `blocked`

- **Changed surface:** `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:130-133`
  — `if status != SessionStatus.IDLE:` now keeps the deaf key for every non-idle status. The removed
  code was `if status is not None: self._forget(...)`.
- **Impacted consumer:** the doorbell wake of an owner that sits on a pane prompt (`BLOCKED`, J6 and N5),
  reached from the sweep's ring (`sweep_obligations_usecase.py:278`). The key's absence is read next
  tick by `for agent in self._deaf_seen - set(deaf_since): self._reset_restarts(agent)`
  (`restart_on_signal_usecase.py:191-193`).
- **Existing test evidence:** `test_should_keep_the_deaf_session_problem_when_the_session_waits_on_a_prompt`
  (`test_wake_agent_handler.py:541`) builds `_handler(agents=FakeAgents("waiting"), health=health)` and
  asserts `"deaf-session:po" in health.open` and `health.removed == []`. No test in the module uses
  `FakeAgents("blocked")`: the statuses I found are `busy`, `idle`, `waiting`, and the default `None`
  (`test_should_keep_the_deaf_session_problem_when_the_agent_status_is_unknown`, `:693`).
- **Missing verification:** the same assertions with `FakeAgents("blocked")`, or a
  `pytest.mark.parametrize` over `("waiting", "blocked")`.
- **Demonstration:** mutant `if status == SessionStatus.BLOCKED: self._forget(entry.agent_id)` inside
  `wake_agent_handler.py:130-133` leaves all **54** handler tests green, because the one keep-the-key
  test never sets `blocked`. A copy-only probe (`runtime/test_probe_gap_r6.py`, deleted after the run)
  built the real handler over a shared `FakeHealth`: cap 1, one deaf restart, `FakeAgents("blocked")`,
  then one restart tick. At the head the key stayed and `_stuck_restarts == {"po": 1}`. Under the
  mutant the key was gone and `_stuck_restarts == {}` — the `_deaf_seen` line reset the spent count.
- **Consequence:** a regression that forgives the key for a blocked owner returns the whole restart
  allowance on the next tick. The session alternates idle-deaf and blocked, is restarted for ever, the
  cap marker is never written, and AC 3 ("inside the Profile restart limits") and AC 4 ("a restart
  limit reached") fail for that owner. This is the exact round-5 finding 1(a) path, now narrowed to
  one status. The committed behaviour at `b87875b5` is correct; only the test is narrower than the
  rule.
- **Disposition:** `patch` — add
  `test_should_keep_the_deaf_session_problem_when_the_session_is_blocked`, built like `:541` with
  `FakeAgents("blocked")`.

## Notes

- The round-6 test `test_should_keep_the_stuck_clock_across_a_boot_tick` pins "no second attempt two
  minutes after a boot". It does not assert that the second attempt happens once
  `blocked_session_restart_min` passes with a cap of 2; `test_should_hit_the_cap_when_a_starting_tick_sits_between_two_stuck_episodes`
  and `test_should_hit_the_cap_on_the_second_deaf_episode_when_boot_tick_keeps_the_key` stop at the cap
  marker instead. I did not file this: a mutant that never lets `stuck_due` turn true again is not a
  plausible edit of this diff, and the two direction tests that exist kill the reverted guards.
- `_health_problems` catches `(FactoryError, KeyError, OSError, ValueError)`; the test raises
  `OSError` (`FlakyHealth`, `test_restart_on_signal_usecase.py:850-861`). A mutant that keeps only
  `OSError` survives the module. This is not a gap: the real repository
  (`json_health_problem_repository.py:21-36`) raises only `OSError` from `read_text`; a corrupt file
  returns `[]` inside it. Under the narrower mutant an escaped `FactoryError` still leaves key, clock
  and count unchanged, because it raises before the first mutation.
- `test_should_keep_the_deaf_session_problem_when_the_session_waits_on_a_prompt` also asserts
  `health.removed == []`, so it kills a remove-then-add rebuild and not only a bare forget.

## Verification performed

- Clean targeted run in the copy at `b87875b5`: 156 passed (again after the last restore: 156 passed).
- Five required mutants on the five round-6 fixes: all killed (table above).
- Two extra mutants: narrowed `blocked` forget (survived, M1); narrowed exception tuple (survived,
  not a gap — see Notes).
- One combined probe in the copy: passed at the head, failed under the `blocked` mutant, then deleted.
- Copy left clean: `git status --porcelain` empty, `git diff b87875b5` empty, `HEAD` is `b87875b5`;
  the three touched source files restored to their `b87875b5` blobs.
- Not verified: no full suite, no VM, no UAT. The gates in `report-9-23.md` are the report's claim,
  not this review's.
