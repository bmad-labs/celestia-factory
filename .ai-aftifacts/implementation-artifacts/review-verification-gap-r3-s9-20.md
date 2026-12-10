# Review — Verification Gap Finder, Story 9.20, round 3

Diff `fa2b561f...7eba9369` on `feat/epic-9-reliability`, read at `7eba9369`. Base for the fix:
`fa2b561f` (docs head `e1ea50a4`). Reports read: `review-verification-gap-r2-s9-20.md`,
`triage-9-20-r2.md`, `report-builder-9-20-fix2.md`.

Lens: does every round-2 test fix now fail without its fix, and does every new test observe the
behaviour it names? A round-2 gap is repeated only when its fix is wrong or incomplete.

## Verdict

FAIL. Zero high, one medium, zero low. R2-1, R2-2, R2-4, R2-5, R2-12, R2-13 and R2-10 are closed.
R2-11 is half closed: the replay test kills the ring guard, but it no longer runs a second loop, so
the `_write_overdue` marker guard stays green when removed.

## What was checked

- **Tests at `7eba9369`, own `/tmp/cf-r3-s920` copy (removed after the run):** the five touched test
  files, `163 passed in 2.05s`; the whole sweep file with the marker-guard mutant applied,
  `17 passed`.
- **23 spec-named tests:** all 23 names in the spec `AC to test` table exist once in `runtime/`
  (`grep -rl "def <name>"`).
- **Mutants:**

| Row | Mutant | Result |
| --- | --- | --- |
| R2-1 | `ref_sha` back to `refs/heads/<branch>` | `test_should_record_the_head_commit_when_head_differs_from_the_branch_ref` RED (`c9` != `other`) |
| R2-2 | restore the broad runner `notice`/`health` skip | `test_should_open_a_row_for_a_runner_help_escalation_notice` RED (0 rows) |
| R2-4 | open a fallback row when the state log holds no move | `test_should_open_no_building_row_when_the_state_log_holds_a_result_but_no_move` RED |
| R2-5 | `_moment` → `return moment` | `test_should_sweep_a_good_row_when_another_row_has_a_naive_time` RED (`TypeError` in `AwakeDuration.between`) |
| R2-10 | extra `registry.sessions()` inside `_display_name` | `test_should_read_the_registry_once_when_actions_use_display_names` RED (2 calls) |
| R2-11 | drop the ring `find_by_request_id` guard (`sweep_obligations_usecase.py:134`) | `test_should_write_nothing_twice_when_the_loop_replays` RED (`CF104`, no ring) |
| R2-11 | drop the marker `find_by_request_id` guard (`sweep_obligations_usecase.py:147`) | **all 17 sweep tests green** — Finding 1 |
| R2-12 | `_action_deadline` → `return row.opened_at` | `test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates` RED (`02:21:00Z` != `02:51:00Z`) |

- **R2-12:** `claimed[0].fields["deadline"] == "2026-12-06T02:51:00Z"` at
  `test_sweep_obligations_usecase.py:743`, with `NOW = 2026-12-06T02:51:00Z`; `len({...}) == 1`
  then proves the escalation reuses it.
- **R2-13:** `bus.commands[0].request_id == bus.commands[1].request_id` after one refused open
  (`:643`); a per-attempt id turns it red.
- **R2-5:** `StrictClock.awake_since` calls `AwakeDuration.between` exactly as `SystemClockApi`
  does (`shared/api/impl/system_clock_api.py:25-34`), so the naive moment now reaches the
  subtraction the real clock performs.
- **Gates:** not re-run; the builder's counts (`6831 passed`, `37` installer tests) are untouched by
  this diff, and the five touched files pass.
- **UAT at `189b888e`:** read in full; the case is STILL `NOT RUN` (`Status` line, no evidence
  folder executed).

## Findings

### 1. [medium] R2-11 incomplete: the replay test never runs a second loop, so the `_write_overdue` guard is unverified

- **Changed surface:** `_write_overdue` (`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:144-147`):
  `request_id = request_key(row.key, suffix)` then
  `if self._records.find_by_request_id(OBLIGATIONS, request_id) is not None: return`. The marker
  record is the `obligation.overdue` write of AC 2's idempotency rule.
- **Impacted consumer or site:** `test_should_write_nothing_twice_when_the_loop_replays`
  (`runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py:406-436`), the AC 2
  replay proof.
- **Existing test evidence:** the test seeds one inbox item (`records.seed`, `:432`) and executes
  the sweep **once** (`:433`). It asserts `append_calls[inbox] == 0` (`:434`), which kills the ring
  guard, and `append_calls["obligations.jsonl"] == 1` (`:435`), which a single pass satisfies with or
  without the marker guard. No second `target.execute` exists; the previous removal of `clock.advance(60)`
  and the second call is what dropped the marker proof. Triage R2-11 asked to "assert the appended
  count on both loops".
- **Missing verification:** a second loop whose marker append count stays 1. With the fake's
  `append_calls` counter, the second pass is what distinguishes the guard from an unconditional
  `append`.
- **Demonstration:** I removed the marker guard at `:147` and ran the whole sweep file: `17 passed`,
  including this test. Reinstating it and removing the ring guard instead turns the test red, so only
  one of the two guards from the round-2 finding is pinned.
- **Consequence:** the test name claims "the loop replays", but the test cannot see a regression that
  loses the `obligation.overdue` idempotency check. The ring write is protected; the marker write is
  not. A later change that reuses a request id with different content raises `CF104` instead of
  skipping, unobserved by this test.
- **Disposition:** `patch`. Keep the seed (or drop it), add `clock.advance(60)` and a second
  `target.execute(SweepObligationsRequest())`, and assert
  `records.append_calls["obligations.jsonl"] == 1` after both loops (the ring assert becomes `== 1`
  for the first loop's one ring too). That is the exact two-loop shape the round-1 test had, plus the
  counter.

## UAT: what units cannot prove

No AC lacks a unit test: the spec's `AC to test` table still assigns one to AC 1–AC 5. What units
cannot prove, and the UAT alone observes, is the live path:

- **AC 1's restart clause** ("a restart rebuilds the same rows") across a real runner process:
  `test_should_derive_the_same_keys_and_deadlines_from_the_same_records` rebuilds the rows in one
  process from the same records; scenario 3 stops and starts the court.
- **AC 5's live clause** ("the DM is rung again ... with no operator step"): the AC 5 unit test
  replays the 2026-12-06 fixture synthetically; scenario 1 kills the DM pane on a real court and waits
  for the ring.
- AC 2's Escalation **issue** (label, assignee, body) as a GitHub artifact: the sweep test stops at the
  command, so only scenario 1 reads the created issue.

The case at `189b888e` marks all of this NOT RUN, so none of it is proven yet. That is evidence debt
for the Story, not a gap in this fix diff.

## Other findings

- The same test's name is now slightly untrue: `test_should_write_nothing_twice_when_the_loop_replays`
  executes one loop with a seeded leftover. The name should say "when an earlier write is already in
  the store", or the test should replay.
- Round-2 Other finding: scenario 2 still waits with `sleep 240`, against the project's
  `wait_until` rule. Not in triage, still present in `189b888e`.
- Round-2 Other finding: scenario 3 still reads `$DEADLINE`/`$COUNT` before `celestia stop`, so a ring
  written between the read and the stop is not distinguishable. Not in triage, still present.
