# Blind review: Story 9.23 — round 4 (final)

Commit read: `f22cd4ea` (fix `b33df5f0`, docs `f22cd4ea`). Range `254bc6a6...f22cd4ea`; Story base `16bde80f`.
Lens: are the round-4 fixes right? An old finding is repeated only where its fix is wrong.
No product edit, no UAT, no VM, no planning edit.

Read in an own copy at `$TMPDIR/celestia-review-blind-9-23-r4/tree` (worktree from `f22cd4ea`).
Context read: `epics.md:2758-2780`, `spec-9-23-…md` (`## Round 4`), `report-9-23.md` (`## Round 4`),
`review-9-23-blind-r3.md`, `review-9-23-gap-r3.md`, `designs/09-story-pipeline/obligations.md:76-90`,
`designs/01-project-structure/configuration.md:113`.

Gates in the copy: `ruff format --check` on the six touched files already formatted; `ruff check` All
checks passed; `pytest` over the four touched test modules → **192 passed**.

Verdict: **FAIL**. 3 findings: 1 high, 1 medium, 1 low.

## Findings

| # | Severity | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `restart_on_signal_usecase.py:188-190`, `:307`, `:212-214` | The round-3 high is still open for the `deaf-session` cause. A non-stuck tick clears the deaf key in `_recover` (`:307`), and the new key-disappearance reset then returns the session's whole allowance: `for agent in self._deaf_seen - set(deaf_since): self._reset_restarts(agent)` (`:188-190`). A relaunched session reads `STARTING` for at least one 5 s tick, so the key goes and the count resets before the handler can rebuild it. Probe: cap 1, deaf `IDLE` → restart → one `STARTING` tick → `_stuck_restarts == {}` → the next deaf episode restarts again; no `session-restart-limit:po`, no owner question. AC 3 ("inside the Profile restart limits") and AC 4 (the cap question) fail for every deaf session. A transient `registry/health.json` read fault has the same effect, because `_health_problems()` returns `()` and `deaf_since` empties. The loop is untested: remove it and all 44 restart tests pass. `obligations.md:85`: "at most `session_restart_cap` times per session per Factory start". | Drop the key-disappearance reset. Keep `_settle`, and reset only on a `BUSY` tick (proven wake) or on the ack branch, never when `_recover` itself cleared the key. Test: cap 1, deaf `IDLE` → restart → `STARTING` tick → re-added key → second episode does not step and writes one `session-restart-limit:po`. |
| 2 | medium | `sweep_obligations_usecase.py:230`, `:232` | The crash is gone, but the episode is dropped with it: `if owner is None or escalation.closed is None or escalation.opened_at is None: continue`. The owner is then absent from `closed_at`, so it is absent from `reopen`, so rows whose prior question was written with an `escalation` record never ask again. Probe: first pass asks; seed a bad-time `escalation.opened` plus its close; rows stay overdue → the second pass commands nothing. The round-3 fix suggestion asked for "a bad-time `escalation.opened` with a close → the sweep still acts"; the new test asserts `bus.commands == []` on a store with no rows, so it pins the crash only. AC 4 ("one Escalation opens for that owner") fails after one damaged line. | Use the close record's time when the opening time does not read: `when = escalation.opened_at or _moment(escalation.closed.time)`; `continue` only when both are `None`. Test: overdue rows, a damaged opening, a valid close → the next pass opens one new question with a fresh id. |
| 3 | low | `wake_agent_handler.py:219-221` | The new `_problem_open` read catches fewer faults than the same file's other health and config reads: `except (FactoryError, OSError)`. A `UnicodeDecodeError` from `JsonHealthProblemRepository.problems` (`read_text`, a `ValueError`) escapes `execute`, although the docstring says "a read fault keeps the guard"; `_health_problems` (`restart_on_signal_usecase.py:367`) and `_deaf_wake_min` (`:227`) both catch `ValueError`. Probe: a health read that raises `ValueError` raises out of the wake command. | Catch `(FactoryError, KeyError, OSError, TypeError, ValueError)` as `_health_problems` does, so the guard stays and the next tick reads again. |

## Probes asked for

| Probe | Result |
| --- | --- |
| Three stuck episodes with brief `STARTING` ticks between | PASS for the blocked cause: cap 2, two restarts, third episode writes one `session-restart-limit:po` and no step. FAIL for the deaf cause (finding 1): cap 1 restarts a second time. |
| A real recovery | PASS. Blocked → restart; `IDLE` for `blocked_session_restart_min`; block again → the next episode steps and no limit marker. |
| A busy recovery for the same items | PASS. `BUSY` proves the wake and clears the key; the same unacked items start a fresh deaf cycle and write a second `deaf-session:po` after `deaf_wake_min`. |
| A damaged `escalation.opened` | PASS for the crash: `execute` returns, no `TypeError`. FAIL for the reopen (finding 2): the closed episode is dropped, so the overdue owner asks nothing. |
| The cap question text | PASS. One question names the rows, "The runner knows the cause: blocked-session", the recommendation carries "the runner restarted it 2 times", and the option is `celestia stop` / `celestia start`. |
| A deploy restart at the cap | PASS. `test_should_take_the_deploy_restart_at_the_cap_when_the_session_runs_an_older_sha`: a `runtime-update` step is written at the cap and no limit marker is written. |

## Fix-pin checks (mutation in the copy)

| Round-4 fix | Mutant | Result |
| --- | --- | --- |
| deaf-key rebuild | `_problem_open` block removed | killed: `test_should_rebuild_the_deaf_problem_when_the_key_is_cleared_for_the_same_items` fails. |
| cap across `STARTING` | `_settle` reset made immediate, key reset removed | killed: `test_should_hit_the_cap_when_a_starting_tick_sits_between_two_stuck_episodes` fails. |
| damaged line | `opened_at is None` skip removed | killed by the new test with `TypeError`. |
| pin M1 (gap-r3) | `_clear_deaf` removed from the liveness guard | killed: the new `assert health.problems() == []` fails. |
| pin M2 (gap-r3) | `max` changed to `min` | killed: the new newest-close test fails. |
| key-disappearance reset | the `_deaf_seen` loop removed | **survived**: all 44 restart tests pass, so the loop has no committed test and only the probes exercise it. |

## AC trace

| AC | Trace | Result |
| --- | --- | --- |
| 1 | unchanged this round | PASS |
| 2 | rebuild on an external clear and after a busy cycle works; a `ValueError` read still escapes (finding 3) | PASS with a low |
| 3 | blocked cause holds the cap; the deaf cause resets it on the relaunch itself (finding 1) | FAIL |
| 4 | blocked cap question names rows and cause; the deaf cap never binds (finding 1); a damaged opening line blocks the reopen (finding 2) | FAIL |

## Notes

- The report's claim that `_settle` resets "when the deaf key disappears (proven wake or ack)" is the
  premise behind finding 1: the key also disappears when `_recover` clears it on `STARTING`, and when
  the health file does not read.
- The report row for the rebuild test shows `['deaf-session:po']`; the committed test asserts
  `["deaf-session:po", "deaf-session:po"]`. The test is the stronger one; the row understates it.
- `blind-r2` row 4 (`_cause` reads every `state.sessions` entry with no live filter) is unchanged and
  not re-scored. Round 4 did not touch it.

## Verification performed

- Clean targeted run in the copy at `f22cd4ea`: 192 passed.
- Five fix-pin mutants: four killed, one survived (the `_deaf_seen` loop).
- Probes in `runtime/test_probe_r4.py` in the copy only: 8 probes; 3 fail as written (deaf cap ×2,
  damaged reopen), and one confirms the `ValueError` escapes. The file was not added to the repo; the
  copy is discarded after this review.
- Copy left clean: `git status --porcelain` empty, `HEAD` is `f22cd4ea`.
- Not verified: no full suite, no VM, no UAT. The report's gates are the report's claim, not this
  review's.
