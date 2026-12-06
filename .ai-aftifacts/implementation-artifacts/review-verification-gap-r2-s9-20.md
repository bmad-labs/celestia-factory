# Review — Verification Gap Finder, Story 9.20, round 2

Diff `c92b45d7...fa2b561f` on `feat/epic-9-reliability` (fix `1ad96b30`, docs `fa2b561f`).
Lens: does every round-1 gap now have a test that fails without its fix, and does every new test
observe the behaviour it names?

## Verdict

FAIL. Zero high, three medium, two low. Three round-1 rows are still unproven: R1-7 (the named
mutant does not turn the test red), R1-26 (the claimed row's first deadline value is not asserted),
and the new R1-19 test (it passes with the `_moment` fix reverted). R1-8, R1-9, R1-23 … R1-25,
R1-27 … R1-30 are closed.

## What was checked

- **Test run at `fa2b561f`:** the five touched test files, `147 passed in 20.76s`.
- **Mutants, own `/tmp/cf-mut-r2` copy (removed after the run):**

| # | Mutant | Result |
| --- | --- | --- |
| M1 | `_item_settled` → `return False` | `test_should_close_the_row_when_a_settling_record_comes_after_a_ring` RED; `test_should_write_no_ring_after_a_late_outcome` green |
| M2 | `_action_deadline` → `return clock.now()` | `test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates` RED |
| M3 | `_action_deadline` → `return row.opened_at` | same test **green** — Finding 3 |
| M4 | drop both `find_by_request_id` guards (`sweep_obligations_usecase.py:121`, `:133`) | all 13 sweep tests **green** — Finding 1 |
| M5 | `_moment` → `return moment` (the pre-fix line) | `test_should_sweep_a_good_row_when_another_row_has_a_naive_time` **green** — Finding 2 |
| M6 | drop the building state gate (`obligations.py:416-417`) | gate test RED |
| M7 | drop the obligation skip (`archive_stale_health_usecase.py:41-43`) | TTL test RED |
| M8 | `_held` loops `(DELIVERY_MANAGER,)` only | `test_should_write_no_second_operations_director_item…` RED |
| M9 | `delivered = list(problems)` | `test_should_send_a_health_item_to_the_operations_director…` RED |
| M10 | `_runner_reminder` → `return False` | `test_should_open_no_row_for_a_runner_reminder_item` RED; `test_should_ring_an_unacked_item_only_rering_cap_times` green |

- **Round-1 rows in scope:** R1-7 open; R1-8 closed (M1 kills the rule twin, and the sweep half has
  the required ring-then-settle shape); R1-9 closed (real `load_config` twice; the `partial` assert
  fails if the document is ignored); R1-23 closed; R1-24 closed (M9); R1-25 closed (owned and foreign
  deadlines asserted); R1-26 open (Finding 3); R1-27 closed (positive ring first at
  `test_sweep_obligations_usecase.py:506`); R1-28 closed (`assert first`, `test_obligations.py:305`);
  R1-29 closed (M8); R1-30 closed (docstring cites the run path and `log.md:28`).
- **Behaviour, not absence:** R1-1 asserts the action sequence `["rering","rering","health","escalation"]`
  and two appended notices; R1-3 asserts `len(bus.commands) == 2`; R1-21 asserts the problem stays;
  R1-15's gate test is an absence assert but M6 makes it red, and its positive twin exists
  (`test_should_open_a_building_row_owned_by_the_push_agent_when_the_state_log_is_missing`).
- **Naming:** no new test name lies. The residual weaknesses are in the assertions, not the names.
- **UAT at `e1ea50a4`:** read in full; the case is STILL `NOT RUN`. Scenario 1 collects
  `obligations.jsonl`, `health.jsonl`, the OD items and the Escalation issue; scenario 3 stops and
  starts the court and reads the same key and deadline; scenario 4 seeds the item and the unsettled
  turn. Finding 5 and the Other findings below concern it.

## Findings

### 1. [medium] The R1-7 replay test cannot see the guard it names: the claimed mutant stays green

- **Changed surface:** `sweep_obligations_usecase.py:121` `if self._records.find_by_request_id(path, request_id) is None:`
  and `:133` `if self._records.find_by_request_id(OBLIGATIONS, request_id) is not None:`. The fix is
  test-only: remove the first marker, advance one loop, assert one item and one record.
- **Impacted consumer or site:** `test_should_write_nothing_twice_when_the_loop_replays`
  (`test_sweep_obligations_usecase.py:385-403`), the AC 2 replay proof.
- **Existing test evidence:** `:395-403` runs the loop again after
  `records.remove("obligations.jsonl", first.request_id)` and asserts
  `len(_inbox(records, "delivery-manager")) == 1` and `len(_overdue_records(records)) == 1`.
  `FakeRecords.append` (`:65-76`) returns the first record when `first.same_content(record)`, and
  `Record.same_content` ignores the minted `id` and `time`. The second loop's notice and marker
  carry the same fields as the first, so the fake dedups them before any assertion sees a
  difference.
- **Missing verification:** a replay whose guard is the only thing that prevents a second write. The
  test would need the fake to record each `append` call (or the second write to carry a different
  field) so that a removed `find_by_request_id` changes the observed count.
- **Demonstration:** M4 removed both guards; all 13 sweep tests stayed green, including this one.
  The builder's report (`report-builder-9-20-fix1.md:21`, `:56-61`) claims this mutant turns the test
  red; it does not. The real JSONL store dedups the same way
  (`shared/files/repositories/jsonl_record_repository.py:77-81`), so the guard removal is invisible
  at the record count.
- **Consequence:** the gate evidence for R1-7 is false. A regression that loses the guard is not
  caught here; it would only surface when the same request id later carries different content
  (a renamed owner or a changed summary), and the store then raises `CF104` instead of skipping.
- **Disposition:** `patch`. Make `FakeRecords.append` count calls and assert one call per key on the
  second loop, or make the second loop's write content differ and assert no raise and one record.

### 2. [medium] The new R1-19 test passes with the `_moment` fix reverted; the crash it guards is unverified

- **Changed surface:** `obligations.py:574`
  `return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)`. A naive record time
  now becomes UTC instead of reaching `SystemClockApi.awake_since`, whose
  `AwakeDuration.between` subtracts `end - start` and raises `TypeError` for a naive start
  (`shared/domain/types/awake_duration.py:21-22`). That raise happens inside
  `overdue_actions(obligations, done, settings, self._clock)` (`sweep_obligations_usecase.py:95`),
  which is outside the per-row `try` at `:99-103`, so one naive record stops the whole sweep.
- **Impacted consumer or site:** `test_should_sweep_a_good_row_when_another_row_has_a_naive_time`
  (`test_sweep_obligations_usecase.py:660-680`), the only test with a naive time.
- **Existing test evidence:** `:673` uses `FakeClock`, whose `awake_since`
  (`:48-49`) is a dict lookup and returns `AwakeDuration(0)` for any unknown moment. It never
  subtracts two datetimes, so it cannot raise. `:680` asserts only that the good row's key is in the
  overdue keys.
- **Missing verification:** an assertion that the naive row's `opened_at` and `deadline` are
  timezone-aware, or a clock double that computes `(now - moment)` the way the real clock does.
- **Demonstration:** M5 restored `return moment` and the test stayed green. The naive row is skipped
  in both versions only because `FakeClock` reports zero awake time, so the test proves nothing about
  the fix. A later revert of `:574` ships and every obligation stops on one malformed `time` field.
- **Consequence:** the round-1 R1-19 fix has no test that fails without it.
- **Disposition:** `patch`. Assert `row.opened_at.tzinfo is not None` for the naive row in a rule
  test, and give the sweep test a clock double that subtracts `now - moment`.

### 3. [medium] The claimed row's first `deadline` value is still never asserted (R1-26 incomplete)

- **Changed surface:** `_action_deadline` (`obligations.py:483-491`): `row.deadline` when set, else
  the first done record's `deadline`, else `return clock.now()` at `:491`. The Escalation timing
  reads it (`_escalation_due`, `:503-504`).
- **Impacted consumer or site:** `test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates`
  (`test_sweep_obligations_usecase.py:683-707`), the R1-26 proof.
- **Existing test evidence:** `:707` asserts `len({record.fields["deadline"] for record in claimed}) == 1`
  only. All four records can carry any one constant value and the test stays green.
- **Missing verification:** `claimed[0].fields["deadline"] == deadline_text(NOW)`, the requirement
  R1-26 states: "First record's `deadline` is `clock.now()`".
- **Demonstration:** M3 returned `row.opened_at` instead of `clock.now()`; the test stayed green.
  The row then escalates `escalate_after_min` after the claim move (30 min old here) instead of after
  the first ring, so an Escalation can open on the first ring. The `obligation.overdue` record writes
  that wrong value into its contract field.
- **Consequence:** R1-26's stated contract is half-asserted; the first-deadline value ships
  unverified, and M2 alone (the mutant the triage named) is the only failure the test can see.
- **Disposition:** `patch`. Add `assert claimed[0].fields["deadline"] == "2026-12-06T02:51:00Z"`
  (the `deadline_text(NOW)` form) before the reuse assert.

### 4. [low] `_settles` now renders `settled_by`, and no test observes that text

- **Changed surface:** `obligations.py:249`
  `what = " or ".join(row.settled_by) if row.settled_by else "an outcome"`, used by the ring summary
  (`sweep_obligations_usecase.py:246`) and the Escalation question (`:152-153`).
- **Existing test evidence:** `test_should_carry_the_settling_records_of_each_row_kind`
  (`test_obligations.py:644`) asserts the rows carry the tuples. The only sweep text assertions are
  `test_should_name_the_item_summary_in_the_ring` (`test_sweep_obligations_usecase.py:644`, the `row.summary` branch, which never calls
  `_settles`) and `test_should_name_the_owner_display_name_in_the_ring_and_the_escalation`, which
  checks the owner name only.
- **Missing verification:** a run-row ring summary, or an Escalation question, that contains a
  `settled_by` phrase (e.g. `a run.state-changed move`).
- **Demonstration:** change `:249` to `what = "an outcome"`; every test stays green and the
  Escalation question no longer names what the Factory waits for.
- **Consequence:** the user-visible Escalation text loses R1-13's content unobserved.
- **Disposition:** `patch`. Assert `"a holdout.result"` (or the row's phrase) in the validating-row
  ring summary.

### 5. [low] UAT scenario 1 does not collect the ring notice, so the "real ring" rests on the sweep's own record

- **Changed surface:** scenario 1 of `TC-9.20-01` at `e1ea50a4` (`:116-130`): the evidence copies
  `obligations.jsonl`, `health.jsonl`, the OD items and the Escalation issue.
- **Impacted site:** the pass line "`s1-obligations.jsonl` holds, in order, `rering` 1, `rering` 2…"
  (`:126-128`). The ring's actual product effect is the `notice` item in the Delivery Manager's inbox
  (`_ring` → `notice(...)`, `sweep_obligations_usecase.py:122-123`), and no block copies
  `$FACTORY/agents/delivery-manager/inbox.jsonl`.
- **Missing verification:** one `notice` item whose `request_id` is the key and attempt, copied to
  `evidence/`, with a pass line.
- **Demonstration:** a court whose ring record lands but whose notice append fails still passes the
  scenario, because the passed assertion reads only `obligations.jsonl`.
- **Consequence:** the UAT's claim "a real ring" is proven by the sweep's own line, not by the item
  the Agent is meant to see.
- **Disposition:** `patch`. Add
  `jq -c 'select(.item=="notice")' "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s1-dm-notices.jsonl"`
  and a pass line for the two `rering` ids.

## Other findings

- UAT scenario 4 (`:208`, script `:228-262`) describes a live 9.19 path and a seeded path, but the
  script always kills the pane and always appends the `turn.ended` line; the live path is never
  executed. It also says "writes `seeded` in the run log", and no command writes it. Decide one path
  and script it.
- UAT scenario 3 can pass a ring written after the `COUNT`/`LATER` check but before `celestia stop`:
  `s3-before.txt` is written at `:183`, the stop follows at `:185`, and the pass reads the same
  pre-stop values. The window is small (a few jq calls inside a 60 s loop) but the evidence cannot
  tell the old process's ring from the new one. `wait_until` before the stop, or compare the ring's
  time to the start log.
- UAT scenario 2 still waits with a bare `sleep 240` (`:154`). Nothing else in the case guesses a
  wait, and the project rule forbids it.
- `Obligation.ref` (`shared/domain/entities/obligation.py:27`) is set by `_item_rows`
  (`obligations.py:183`) and never read anywhere. R1-22 named `summary`/`ref`; only `summary` is used.
  Dead field, or an unfinished part of the ring text.
- `_runner_reminder` (`obligations.py:192`) tests `item.request_id.startswith(f"{RUNNER}:health-item:")`,
  which no producer writes: `digest_items` builds every health item id from
  `request_key(subject, f"health-item:{digest.id}")` (`health_digest.py:452`), and that always starts
  with `OBLIGATION_KEY`. Dead branch.
- `_validating_deadline` (`obligations.py:376`) still falls back to `Role.VALIDATOR.value` when
  `run.lab_id` is None, but `_validating_owner` now returns None for that case, so the fallback is
  unreachable.
- The two AC-3 tests still split their strength unevenly: the rule twin can fail (M1), and the sweep
  half (`test_should_write_no_ring_after_a_late_outcome`, `:442-479`) passes with the whole sweep
  stubbed. That is the shape triage R1-8 asked for, so it is recorded, not re-filed.
- The UAT case is still `NOT RUN`; the Story's completion rule needs the live pass.
