# Blind review: Story 9.23 — round 6 (final)

Commit read: `b87875b5` (fix `7d1a776d`, docs `b87875b5`). Range `f42ac561...b87875b5`; Story base `16bde80f`.
Lens: are the round-6 fixes right? An old finding is repeated only where its fix is wrong or incomplete.
No product edit, no UAT, no VM, no planning edit.

Read in an own copy at `$TMPDIR/celestia-review-blind-9-23-r6/tree` (worktree from `b87875b5`; removed after the
review). Context read: `epics.md:2758-2780`, `spec-9-23-…md` (`## Round 6`), `report-9-23.md` (`## Round 6`),
`review-9-23-blind-r5.md`, `designs/09-story-pipeline/obligations.md:74-92` ("at most `session_restart_cap`
times per session per Factory start"), `designs/README.md` (D31), `designs/01-project-structure/configuration.md`.

Gates in the copy: `pytest` over the four touched test modules → **179 passed**. `ruff format --check` and
`ruff check` were not re-run (no change from round 5 on the imported files); the report's gate claim is not
this review's evidence.

Verdict: **FAIL**. 3 findings: 1 high, 1 medium, 1 low. Four of the five round-6 fixes are right and each one
kills its mutant. The reset gate is still incomplete: the cap re-arms without a wake proof when new work
arrives.

## Findings

| # | Severity | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `wake_agent_handler.py:141-144`; `restart_on_signal_usecase.py:191-193` | The round-5 reset rule is still not "a proven wake or an ack". The handler clears the deaf key when the in-flight wake's item set changes (`if state is not None and state.item_ids != item_ids:` → `self._forget(entry.agent_id)`, `:143-144`), and that is every new item that arrives while the wake is unproven. The restart use case then reads the missing key as a recovery: `for agent in self._deaf_seen - set(deaf_since):` → `self._reset_restarts(agent)` (`:191-193`). Probe: cap 1, one deaf restart, then one new `inbox.item` and one handler call → `_stuck_restarts == {}` after the next tick, and a second `signal-restart` step at cap 1. A court keeps adding items to a stuck owner (the sweep re-rings an overdue row, `overdue_actions`, `rering_cap` 2; another Agent sends a message), so the session is restarted again each time the set grows and `_ask_limits` is never reached. AC 3 and AC 4 fail for that owner, and the design caps restarts "per session per Factory start", not per item set. | Reset only on a proven wake: beside the ack branch (`:202-206`) add `if entry.status is SessionStatus.BUSY: self._reset_restarts(entry.agent_id)`, and delete the `_deaf_seen` loop at `:191-193`. `_settle` already re-arms after a long healthy stretch, and the ack branch keeps an empty inbox. Add a test: cap 1, one deaf restart, a new item while the wake is unproven, one tick → no second step and `session-restart-limit:po` written. |
| 2 | medium | `restart_on_signal_usecase.py:405` | The restart notice's id is `f"runner:notice:restart:{entry.session_id}"`, and a resumed session keeps its id, so the second restart of one session cannot write a usable notice. Probe: cap 2, first step `signal-restart`, then one `runtime-update` step on the same entry → one notice in `agents/po/inbox.jsonl` and `WARNING … request id runner:notice:restart:<sid> was used with different input` (`send_notice` swallows `CF104`, `notices.py:36-37`); the step still runs. With the same cause the fields are equal, `append` returns the first record, and its time is before the resumed `session.started`, so `is_stale_shutdown` hides it from the Agent (`read_inbox_usecase.py:59-68`). Either way the second restart sends SIGTERM with no save notice, and the stop order force-ends after its save wait. The line predates the Story (1.17); the Story's cap makes a second restart of one session normal, and round 6 added one. | Make the id name the session run: `f"runner:notice:restart:{entry.session_id}:{entry.started_at:%Y%m%dT%H%M%S}"`. A retry of the same step keeps the same id; a resumed session gets a new one. Pin it in `test_notices.py`: two restarts of one session id write two notices, and the second is not stale for the resumed start. |
| 3 | low | `report-9-23.md` `## Round 6`, the second High row (line 176) | The row says the test shows "the older parsed segment wins and the id does not end with the damaged id". The test asserts the opposite: `assert command.request_id.endswith(f":{damaged.id}:escalation")` (`test_sweep_obligations_usecase.py:1935`). The sentence describes the round-5 mutant's output, not the green result, so a later reader cannot tell which way the fix runs. | Reword: "red on mutant: the older parsed segment wins and the id ends with the older segment; green: it ends with the damaged record id". |

## Probes asked for

| Probe | Result |
| --- | --- |
| cap 1 with a waiting tick between episodes | PASS. One restart, then `WAITING`; at +10 the limit marker is written and no step exists. |
| a health read fault mid-episode | PASS. `ValueError` on the read changes no key, clock or count; at +10 the cap marker is written and no step exists. |
| a blocked tick | PASS. `BLOCKED` keeps the key, and the cap binds at +10. |
| a newer damaged close | PASS. Log order `[older-damaged, older-parsed, damaged-newest]`; the next question's id ends `:<damaged id>:escalation`. |
| a boot tick then an idle tick | PASS. The `STARTING` tick keeps `_stuck_since`; the `IDLE` tick two minutes later writes no step (`_stuck_restarts == {"po": 1}`). |
| a deploy restart at the cap | PASS after the wait. At +10 the step is `runtime-update`, the count stays 1 and no marker changes. At +1 the deploy waits for the stuck wait (note 1). |
| alternating blocked/idle for an hour | PASS. 60 ticks, one restart, one marker, no step. |
| **a new item while the wake is unproven (extra)** | **FAIL (finding 1).** Key removed, count `{}`, second step at cap 1. |
| **a second restart of one session (extra)** | **FAIL (finding 2).** One notice, one `CF104` warning, step written. |

Probes ran in `runtime/test_probe_r6.py` in the copy only: 7 pass, 2 fail as written. The file was not added
to the repo; the copy is removed after this review.

## Fix-pin checks (mutation in the copy)

| Round-6 fix | Mutant | Result |
| --- | --- | --- |
| blocked/waiting keeps the deaf key | `_forget` restored on a non-idle status | killed: `test_should_keep_the_deaf_session_problem_when_the_session_waits_on_a_prompt`. |
| a health fault is not a recovery | `_health_problems` returns `()` | killed: `test_should_not_count_a_health_read_fault_as_a_recovery`. |
| boot keeps the stuck clock | `_stuck_since.pop` moved before the `STARTING` guard | killed: `test_should_keep_the_stuck_clock_across_a_boot_tick`. |
| `_settle` `STARTING` guard | early return removed | killed: `test_should_not_count_a_lingering_boot_as_healthy_time`. |
| damaged newest close | round-5 `_closed_at` restored | killed: `test_should_use_the_damaged_close_when_it_is_the_newest`. |
| the reset gate itself | a new item set is not tested | **no pin**: finding 1 survives every test. |
| the second restart notice | no test reaches two restarts of one id | **no pin**: finding 2 survives. |

## AC trace

| AC | Trace | Result |
| --- | --- | --- |
| 1 | unchanged this round | PASS |
| 2 | one problem per cycle; the key survives `blocked`, `waiting`, a boot and a health fault (probes) | PASS |
| 3 | the cap binds through waiting, blocked, boot, idle alternation and a health fault (probes) but re-arms on a new item set (finding 1) | FAIL |
| 4 | the damaged newest close now reopens the owner (probe); the limit question is never reached for an owner that keeps receiving items (finding 1) | FAIL |

## Notes

1. A stuck session's deploy restart waits for `blocked_session_restart_min`: `_stuck_step` returns on
   `stuck_due` (`:272-273`) before it reads `restart_reason` (`:278`). Round 5 did not score it and this round
   did not change it; "the deploy outranks the cap" still holds, only after the wait.
2. `_recover` still clears the deaf key on `BUSY`; the handler proves a wake on `BUSY` too, so that reset is a
   real recovery. Round 6 did not change it and it is not re-scored.
3. `blind-r2` row 4 (`_cause` reads every `state.sessions` entry with no live filter) is unchanged and not
   re-scored.
4. `_clear_deaf` catches `(FactoryError, OSError)` only, but `remove` cannot raise `ValueError` (the repository
   swallows a corrupt file and rewrites it, `json_health_problem_repository.py:32-36`), so the round-5 note
   about an escaping `remove` does not hold.

## Verification performed

- Targeted run in the copy at `b87875b5`: 179 passed (the four touched test modules).
- Five mutants on the five round-6 fix lines: five killed. Two behaviours have no pin (findings 1 and 2).
- Probes in `runtime/test_probe_r6.py` in the copy only: 9 probes; 2 fail as written (findings 1, 2).
- Copy left clean and removed: `git worktree remove` after the probes.
- Not verified: full suite, installer tests, VM, UAT. The report's gates are the report's claim, not this
  review's.
