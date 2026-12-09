# Blind review: Story 9.23 — round 7 (final)

Commit read: `fe94ef08` (fix `741127fc`, tests `d8189842`, docs `b298d4a1`, `fe94ef08`). Range
`b87875b5...fe94ef08`; Story base `16bde80f`. The report calls the fix commit "Round 8" and the pin
"Round 7"; this review reads both.
Lens: are the round-7 fixes right? An old finding is repeated only where its fix is wrong or incomplete.
No product edit, no UAT, no VM, no planning edit.

Read in an own copy at `$TMPDIR/celestia-review-blind-9-23-r7/tree` (worktree from `fe94ef08`; removed
after the review). Context read: `epics.md:2758-2780`, `spec-9-23-…md` (`## Round 6`, `## Round 8`),
`report-9-23.md` (`## Round 6`-`## Round 8`), `review-9-23-blind-r6.md`, `triage-9-23-r1.md`, `plan-9-23.md`
(Q3), `designs/09-story-pipeline/obligations.md:83-90`, `designs/README.md` (D31),
`designs/01-project-structure/configuration.md:112-113`.

Gates in the copy: `ruff format --check` and `ruff check` on the three changed source/test files → clean;
`pytest` over the restart, wake-handler, sweep and inbox modules plus `test_restart_limits.py` → **194
passed**. The full suite is not re-run here; the report's 7356 is the report's claim.

Verdict: **PASS**. 4 findings: 0 high, 0 medium, 4 low. Both round-8 fixes do what blind-r6 asked, and each
one dies on its mutant. The round-7 pin is real. The lows are a stale test comment, one unasserted property
of the notice fix, one order-dependent ack reset, and one report sentence stronger than its test.

## Findings

| # | Severity | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| 1 | low | `test_wake_agent_handler.py:542-543` | The round-7 pin's comment is already false at this head: `# Arrange: a blocked session is the stuck condition; only its key disappearance would reset` / `# the restart count in `RestartOnSignalUseCase`. The count now also resets on a `BUSY` tick (`restart_on_signal_usecase.py:211-213`) and on the ack branch (`:196-200`). The test itself is correct and kills its mutant. A reader trusting the comment would misjudge a later change. | Say what the test pins: the key stays, so `deaf_since` keeps the session and neither the ack branch nor `_recover` runs. |
| 2 | low | `test_restart_on_signal_usecase.py:1225-1226` | The notice test asserts `len(notices) == 2` and `notices[0].request_id != notices[1].request_id`, but not the property the round-6 medium asked for: the second notice must be visible to the resumed run. Probe: with a `session.started` at the resume, `is_stale_shutdown` answers `[True, False]`; the code is right, the pin is incomplete. A future change to the notice time or to `latest_session_start` can hide the second notice and this test stays green. | Append a `session.started` record for the resumed run, then `assert is_stale_shutdown(notices[0], SESSION, latest)` and `assert not is_stale_shutdown(notices[1], SESSION, latest)` (`shared/domain/rules/inbox.py:48-70`). |
| 3 | low | `restart_on_signal_usecase.py:196` vs `wake_agent_handler.py:126-129` | The ack reset requires the key to still exist: `if entry.agent_id in deaf_since and not self._waiting_items(entry.agent_id):`. The wake handler clears the same key on an empty inbox (`if not waiting:` → `self._forget(...)`) and on a proven in-flight ack. If a `WakeAgentCommand` runs between the ack and the next 5 s tick — the health digest, a sweep ring, a message all issue one — the tick has no key, so `_reset_restarts` never runs. Probe: cap 1, one deaf restart, handler call after an empty-inbox ack → key gone, `_stuck_restarts == {"po": 1}`; a new deaf item inside `blocked_session_restart_min` then writes `session-restart-limit:po` and no step. The count is at the cap, so AC 3 still holds and Q3(a) allows it; but the Round 8 row says the count "resets on ... an ack", and here it does not. | Keep the previous tick's deaf set and reset when a key disappears **and** `not self._waiting_items(agent_id)`. The new-item case keeps a waiting item, so it still does not re-arm (the blind-r6 high stays dead). Pin it with the probe order: ack first, handler second, one tick → `_stuck_restarts == {}`. |
| 4 | low | `report-9-23.md` `## Round 7` | The row says the pin proves "the key stays and the restart count is not reset". The test asserts only `health.open` and `health.removed`; it never constructs `RestartOnSignalUseCase`, so the count half is not pinned by it. | Reword: "the key stays, so the restart use case keeps its deaf input; the reset itself is pinned by `test_should_reset_the_restart_count_when_a_proven_wake_shows_the_agent_busy`". |

## Probes asked for

| Probe | Result |
| --- | --- |
| cap 1, one deaf restart, one new item while the wake is unproven | PASS. The handler's `_forget` clears the key, `_stuck_restarts` stays `{"po": 1}`, the next tick writes no step, and the re-added key writes one `session-restart-limit:po` and no step. The blind-r6 high is dead. |
| a `BUSY` tick at the cap | PASS. The tick clears the marker, `_stuck_restarts == {}`, and the next deaf episode writes a `signal-restart` step, not the marker. |
| an ack seen by the tick first | PASS. `_stuck_restarts == {}`. |
| an ack seen by the handler first (empty inbox) | **FAIL as written (finding 3).** Key gone, count stays `{"po": 1}`. |
| two restarts of one session | PASS. Two notices, ids `…:<sid>:20261102T090000` and `…:<sid>:20261102T090005`; `is_stale_shutdown` answers `[True, False]` against the resumed start. |
| a restart after a resume | PASS. The `STARTING` and `IDLE` ticks keep `_stuck_restarts == {"po": 1}`; the next deaf cycle writes the limit marker and no step. |
| a deploy restart at the cap | PASS after the wait. At +10 min the step is `runtime-update`, the count stays 1 and no marker is written. Before the wait the deploy still waits for `blocked_session_restart_min` (r6 note 1, unchanged). |
| a proven wake (`BUSY`) then a new deaf cycle | PASS. Fresh allowance, one step, no marker. |

Probes ran in `runtime/test_probe_r7.py` (and one in `test_probe_r7c.py`) in the copy only: 8 probes, 2
fail as written (both variants of the handler-first ack, finding 3). The files were not added to the repo;
the copy is removed after this review.

## Fix-pin checks (mutation in the copy)

| Fix | Mutant | Result |
| --- | --- | --- |
| the new-item does not re-arm the cap | the removed `_deaf_seen` difference restored (`self._deaf_seen - set(deaf_since)` → `_reset_restarts`) | killed: `test_should_not_restart_again_when_a_new_item_clears_the_deaf_key` fails with a second `signal-restart` step at cap 1. |
| the `BUSY` reset | `if entry.status is SessionStatus.BUSY: self._reset_restarts(...)` removed | killed: `test_should_reset_the_restart_count_when_a_proven_wake_shows_the_agent_busy` fails (`_stop.read()` is `None`). |
| the notice id carries the run | `: {entry.started_at:%Y%m%dT%H%M%S}` removed from `runner:notice:restart:...` | killed: `test_should_write_a_notice_for_each_restart_of_one_session` → `1 == 2` notices. |
| the round-7 blocked pin | `_forget` restored on a `BLOCKED` status in the handler | killed: `test_should_keep_the_deaf_key_when_the_session_is_blocked` fails. |

## AC trace

| AC | Trace | Result |
| --- | --- | --- |
| 1 | unchanged this round | PASS |
| 2 | the key survives `blocked`, `waiting`, a boot and a health fault; a new item set still reports a new cycle | PASS |
| 3 | the cap binds through waiting, blocked, boot, idle, a health fault, a new item set, a resume and a deploy; the ack race of finding 3 leaves the count at the cap, which is inside the cap | PASS |
| 4 | the marker opens the owner question (committed sweep test, the new-item probe); the damaged newest close is unchanged | PASS |

## Notes

1. `obligations.md:85` says "at most `session_restart_cap` times per session per Factory start". The
   delivered reset on `BUSY`, an ack or healthy time (`restart_on_signal_usecase.py:196-200`, `:211-213`,
   `:236-243`) can exceed that sentence across episodes. Rounds 4-6 chose the reset as the reading of Q3
   (`plan-9-23.md:548-553` recommends the opposite); this round does not change it, and the probe confirms
   a session that goes `BUSY` between episodes gets a fresh allowance. Flagged for the leader, not scored:
   if the design sentence is the stricter rule, the reset itself is the defect, not finding 3.
2. The deploy still waits for the stuck wait (`_stuck_step` returns on `stuck_due` before it reads
   `restart_reason`); r6 note 1 stands and this round did not touch it.
3. `blind-r2` row 4 (`_cause` reads every `state.sessions` entry with no live filter) is unchanged and not
   re-scored. The notice id predates the Story and now carries the run start.
4. The round-7 pin duplicates `test_should_keep_the_deaf_session_problem_when_the_session_waits_on_a_prompt`
   except for the status. The duplication is cheap and the blocked branch is a separate line, so it is not
   a smell worth fixing.

## Verification performed

- Targeted run in the copy at `fe94ef08`: 194 passed (restart, wake handler, sweep, restart limits, inbox).
- Four mutants on the round-7/8 fix lines: four killed.
- Probes in `runtime/test_probe_r7.py` and `test_probe_r7c.py` in the copy only: 8 probes; 2 fail as
  written (finding 3).
- Copy left clean (`git status --porcelain` empty apart from the probe files, since removed) and removed
  with `git worktree remove` after the probes.
- Not verified: full suite, installer tests, VM, UAT. The report's gates are the report's claim, not this
  review's.
