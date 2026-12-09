# Blind review: Story 9.23 — round 5 (final)

Commit read: `f42ac561` (fix `86bcc5b2`, docs `f42ac561`). Range `f22cd4ea...f42ac561`; Story base `16bde80f`.
Lens: does the deaf cap bind now, without new holes? An old finding is repeated only where its fix is wrong.
No product edit, no UAT, no VM, no planning edit.

Read in an own copy at `$TMPDIR/celestia-review-blind-9-23-r5/tree` (worktree from `f42ac561`).
Context read: `epics.md:2758-2780`, `spec-9-23-…md`, `report-9-23.md` (`## Round 5`),
`review-9-23-blind-r4.md`, `review-9-23-gap-r4.md`, `designs/09-story-pipeline/obligations.md:76-90`,
`designs/README.md` (D31), `designs/01-project-structure/configuration.md`.

Gates in the copy: `ruff format --check` on the six touched files → already formatted; `ruff check` → All
checks passed; `pytest` over the four touched test modules → **198 passed**.

Verdict: **FAIL**. 4 findings: 2 high, 1 medium, 1 low.

## Findings

| # | Severity | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `restart_on_signal_usecase.py:188-190`, `:370-376`, `:329`; `wake_agent_handler.py:130-134` | The cap still resets whenever the deaf key disappears, and the key disappears for two reasons that are not a wake or an ack. (a) A `blocked`/`waiting` session is "not deaf", so the handler's `_forget` removes the key (`wake_agent_handler.py:134`), and the next tick's `for agent in self._deaf_seen - set(deaf_since): self._reset_restarts(agent)` (`:188-190`) returns the whole allowance. Probe: cap 1, one deaf restart, the handler sees the same session `blocked` (reachable from the sweep's ring, `sweep_obligations_usecase.py:278`) → `_stuck_restarts == {}`. The session is then restarted at cap 1 a second time. A session that alternates `idle`-deaf and `blocked` is restarted for ever, so `_ask_limits` never asks, and AC 3 ("inside the Profile restart limits") and AC 4 ("a restart limit reached") fail for that owner. (b) A health read fault makes `_health_problems` return `()` (`:373-376`), `deaf_since` empties, the same line resets every seen agent, and the tick's `_recover` then calls `_clear_deaf`, which deletes the key; the handler rebuilds it with a fresh `since`. Probe: cap 1, one restart, one tick whose `problems()` raises `ValueError` → `_stuck_restarts == {}` and `deaf-session:po` gone. A raising `remove` also escapes `_clear_deaf`'s `except (FactoryError, OSError)` (`:329`), so the timer entry fails and the rest of that pass is skipped (`timers.py:64` catches it). This is the round-4 prescription not followed: "reset only on a `BUSY` tick (proven wake) or on the ack branch". | Reset only a proven wake: add `if entry.status is SessionStatus.BUSY: self._reset_restarts(entry.agent_id)` beside the ack branch (`:203`) and delete the `_deaf_seen` loop; keep `_settle` for the long-healthy path. Make `_health_problems` return `None` on a fault and have `_add_due` return `record` for that tick (as `_sessions` does at `:178`), so a fault neither resets nor clears. Re-point the pin `test_should_reset_the_restart_count_when_a_proven_wake_clears_the_deaf_key` from "the key is removed by hand" to "the session reads `BUSY`". |
| 2 | high | `sweep_obligations_usecase.py:233-246`, `:352-359` | The damaged-close fallback is masked by an older parsed close. `unparsed[owner] = escalation.id` keeps the damaged line, but `closed.setdefault(owner, segment)` (`:246`) never overrides a parsed entry, so for an owner whose last two episodes are [valid, damaged] `closed` is the valid episode's segment. The episode id then repeats (`:352-359`), and `OpenEscalationUseCase.execute` finds the earlier record by that id (`open_escalation_usecase.py:61`) and returns it or raises `CF104` (`:121-129`): no new question. Every later pass repeats the same id, so the owner is never asked again. Probe: valid episode at 08:00, damaged newest close after it → the new command's id ends `20261210T080000:escalation` instead of `<damaged.id>:escalation`. The committed test `test_should_reopen_the_owner_question_when_the_closed_line_holds_no_time` passes only because no earlier parsed close exists. AC 4 fails permanently after one damaged tail line, which is the normal state after the owner's first question. | Take the last closed escalation per owner in log order (`escalations_from` is oldest first) and use its parsed segment or its record id: `last_closed[owner] = escalation` for `closed is not None`, then `f"{e.opened_at:%Y%m%dT%H%M%S}" if e.opened_at else e.id`. Test: a valid episode, then a damaged newest close → the next question's id differs from the previous and ends `:<damaged record id>`. |
| 3 | medium | `restart_on_signal_usecase.py:310`, `:312-314`, `:238-240`, `:268` | The two deaf attempts are not spaced. The boot tick pops `_stuck_since` (`:310`) while keeping the key (`:312-314`), and `_settle` pops `_healthy_since` and returns on `STARTING` (`:238-240`); the next `IDLE` tick sets `onset` from the key's unchanged `since` (`:268`), so `stuck_due` is already true. Probe: cap 2, restart at 09:00, `STARTING` 09:01, `IDLE` 09:02 → a second step at 09:02 (expected: due at 09:12). `_stuck_step` sets `self._stuck_since[agent] = now` after every attempt (`:286`), and `stuck_due`'s docstring says "The restart waits that long between attempts"; both are broken for the one cause that keeps a key. Harm: the cap is spent in about 2 minutes, and the owner question says the runner restarted the session twice although the second restart came one tick after the boot. | On the `STARTING` tick set `self._stuck_since[agent] = self._now()` instead of popping it, or set it when the key is first inherited off `STARTING`, so the next attempt waits a fresh `blocked_session_restart_min`. Extend the new cap test: advance the clock past the wait before the second episode, and keep the 1-tick version as the "not yet due" test. |
| 4 | low | `restart_on_signal_usecase.py:238-240` | The `_settle` `STARTING` guard is unexercised. The new cap test advances 1 minute, and `blocked_session_restart_min` is 10, so no test reaches the guard. Mutant: remove `:238-240` → all 47 restart tests pass. A boot that lasts longer than the wait then resets the count on the first `STARTING` tick past it, which is the defect the guard exists to stop. | Add `test_should_keep_the_deaf_count_when_the_boot_outlasts_the_wait`: cap 1, one deaf restart, one `STARTING` tick at `blocked_session_restart_min` + 1, then `IDLE`-deaf → the limit marker is written and no step exists. |

## Probes asked for

| Probe | Result |
| --- | --- |
| cap 1, two deaf episodes with a `STARTING` tick between | PASS. No step; `session-restart-limit:po` is written; the sweep opens one question. |
| cap 2, the second episode one tick after the boot | FAIL (finding 3): a second `signal-restart` step at once. |
| a real recovery (`BUSY`, then `IDLE` past the wait) | PASS. The next deaf episode steps and no limit marker is written. |
| a long healthy stretch | PASS. Same probe. |
| a damaged close line with no earlier close | PASS (committed test; its mutant is killed). |
| a damaged close line after a valid episode | FAIL (finding 2): the id reuses the older segment. |
| a `ValueError` health read | FAIL (finding 1): `_stuck_restarts` empties and the key is deleted. |
| a `blocked` tick from the real wake handler | FAIL (finding 1): the key goes, the next tick resets the count. |
| a deploy restart at the cap | PASS. `runtime-update` step written at the cap, no limit marker. |
| the cap question | PASS. It names the row-less cause `deaf-session`, carries "restarted it 1 times", and offers `celestia stop` / `celestia start`. |
| a busy recovery for the same items | PASS. The cap is re-armed only after the wait. |

Probes ran in `runtime/test_probe_r5.py` in the copy only: 5 pass, 4 fail as written. The file was not
added to the repo; the copy is discarded after this review.

## Fix-pin checks (mutation in the copy)

| Round-5 fix | Mutant | Result |
| --- | --- | --- |
| deaf key kept through a boot tick | unconditional `_clear_deaf` restored in `_recover` | killed: `test_should_hit_the_cap_on_the_second_deaf_episode_when_boot_tick_keeps_the_key` fails. |
| boot is not healthy time | `_settle` `STARTING` arm removed | **survived**: 47 restart tests pass; finding 4. |
| proven-wake reset pin | `_deaf_seen` loop removed | killed: `test_should_reset_the_restart_count_when_a_proven_wake_clears_the_deaf_key` fails. |
| ack reset pin | `_reset_restarts` removed from the ack branch | killed: `test_should_reset_the_restart_count_when_the_agent_acks_its_work` fails. |
| handler `ValueError` guard | `ValueError` dropped from `_problem_open` | killed: `test_should_not_write_a_second_problem_when_the_health_read_raises_a_value_error` fails. |
| damaged close keeps its record id | `closed.setdefault` loop removed | killed: the committed damaged-close test fails. |

## AC trace

| AC | Trace | Result |
| --- | --- | --- |
| 1 | unchanged this round | PASS |
| 2 | one problem per cycle; the rebuild on an external clear and the `ValueError` guard work (probe) | PASS |
| 3 | the cap binds through a boot tick and after a busy or healthy recovery (probes) but a `blocked`/`waiting` tick or a health read fault resets it (finding 1); the second attempt is not spaced (finding 3) | FAIL |
| 4 | the cap question names the cause, the count and the stop/start option (probe); a damaged newest close leaves the owner unasked for good (finding 2) | FAIL |

## Notes

- The report calls the proven-wake pin "the second episode hits the cap and no step exists"; the committed
  test asserts `health.added.count("session-restart-limit:po") == 0` on a step at the cap. The test is
  weaker than the wording only; the mutant still kills it.
- The handler's `_problem_open` now catches `ValueError` (`wake_agent_handler.py:219`), but the restart use
  case's health writes still catch only `(FactoryError, OSError)` (`:302`, `:322`, `:329`). Finding 1's fix
  removes the pass that reaches them; a write-side fault still escapes.
- `blind-r2` row 4 (`_cause` reads every `state.sessions` entry with no live filter) is unchanged and not
  re-scored. Round 5 did not touch it.

## Verification performed

- Clean targeted run in the copy at `f42ac561`: 198 passed.
- Six mutants on the round-5 fix lines: five killed, one survived (finding 4).
- Probes in `runtime/test_probe_r5.py` in the copy only: 9 probes; 4 fail as written (findings 1, 2, 3).
- `ruff format --check` and `ruff check` on the six touched files: clean.
- Copy left clean: `git status --porcelain` empty, `HEAD` is `f42ac561`.
- Not verified: no full suite, no VM, no UAT. The report's gates are the report's claim, not this review's.
