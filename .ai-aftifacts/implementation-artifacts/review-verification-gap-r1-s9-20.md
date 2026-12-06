# Review — Verification Gap Finder, Story 9.20, round 1

Diff `42232b30...c92b45d7` on `feat/epic-9-reliability`; Story code `a1ab09b9`.
Lens: does every acceptance criterion have a test that can fail?

## Verdict

FAIL. One high gap, four medium, three low. The Story's own AC-to-test map claims proof for
AC 3 that cannot fail; fix that before the Story is called verified.

## What was checked

- **23 test names:** all 23 names in `spec-9-20` §"AC to test" exist verbatim in the five test
  files. None renamed.
- **Mutants (own `/tmp` copy, removed):**
  - `obligations.py:346` `pushes = ()` (ignore `pushes.jsonl`) → `test_should_open_a_building_row...`
    and `...supersede...` both red. Good.
  - `obligations.py:338` `opened_at + review_wait_min` instead of `max(moments) + review_wait_min`
    → R10 test red at the `deadline == "2026-12-06T02:50:45Z"` assertion. Good.
  - `SweepObligationsUseCase.execute` returning `ClockResponse(())` → `test_should_write_no_ring_after_a_late_outcome`
    and `test_should_not_ring_a_claimed_row...` stayed green. Finding 1 and Finding 6.
  - `obligations.py:402` drop `row.owner == agent` → AC 4 test stayed green. Finding 4.
  - `health_digest.py:436` `delivered = list(problems)` (route everything to the DM too) → routing
    test stayed green. Finding 3.
- **R10 fixture:** times match the evidence. `tests/uat/run/2026-12-06-03/evidence/final/runs/todo-cli.1.state.jsonl:1-4`
  gives claim `02:31:01.593`, building `02:35:37.745`, `run.build-result` `02:40:10.196` at
  `d049ace9091d`, validating `02:40:23.658` id `01a24939-546a-76a7-8299-9057865b81a1`.
  `tests/uat/run/2026-12-06-03/log.md:28` gives the pass at `02:40:45`.
  Deadline `02:40:45 + review_wait_min(10) = 02:50:45`, owner `delivery-manager`: both asserted at
  `test_sweep_obligations_usecase.py:270-274`. Correct.
- **Building-row tests:** newest push wins (`test_obligations.py:215-229`), result at the sha closes
  (`:232-244`), no push opens none (implicit, `:301-313` asserts a single claimed row). Shared Agent's
  push opens none: no test (Finding 2).
- **Claimed row:** refusal cap asserted (`test_obligations.py:301-313`); restart reset asserted
  (`test_sweep_obligations_usecase.py:445-463`) but only as an absence (Finding 6).
- **Digest routing:** OD item's `ref` is the digest (`test_run_health_digest_usecase.py:1325-1331`).
  The DM item is proven unchanged by the pre-existing tests (`:473-481`, `:1052`), but no test has a
  DM-owned obligation and a normal problem at once (Finding 3).
- **UAT:** no AC is proven only by the UAT; every AC has a unit proof. The UAT adds the live court
  (an Agent really woken, a real GitHub issue). It has not run.

## Findings

### 1. [high] AC 3 has no test that can fail: both named tests are absence-only

- **Changed surface:** `open_obligations` drops a settled row (`obligations.py:153`), so
  `overdue_actions` never sees it. The contract: `epics.md:2695-2696`.
- **Existing test evidence:**
  - `test_obligations.py:397-418` asserts only `(rows, actions) == ((), ())`, and the row is settled
    at `NOW+2`, before its `NOW+10` deadline. The ring at `:406-409` is never read. `open_obligations`
    stubbed to `()` keeps it green.
  - `test_sweep_obligations_usecase.py:424-442` appends the `reviewing` move at `:427-429`, before the
    first `execute` at `:436`. The validating row is never open, never overdue, never rung, so both
    passes write nothing and the `[]` assert holds. Verified: with `execute` stubbed, this test passes.
  - No test anywhere rings a row and then adds a settling record.
- **Missing verification:** after a real `rering` record exists, a settling record for the same key
  must remove the row and the next two loops must write no `obligation.overdue`, no health problem and
  no Escalation. A rule test must also show the row open before the settle and absent after it.
- **Demonstration:** change `_item_settled` to keep a row open when the ack arrives after the
  deadline, or let a settled key linger in `done_actions`. Both AC 3 tests stay green.
- **Consequence:** AC 3's "no further ring, problem or Escalation" ships unverified.
- **Disposition:** `patch`. In `test_obligations.py`, call `open_obligations` with only the item
  (assert one row), then add ack and outcome after the deadline and assert `()`. In
  `test_sweep_obligations_usecase.py`, ring once, append the settling record (`run.state-changed` to
  `reviewing`), run two loops, assert the `obligation.overdue` count for the key stays 1 and no
  `runner:obligation:<key>:health` record exists.

### 2. [medium] A shared Agent's push (`branch.pushed` with no `story_id`) opens no row has no test

- **Changed surface:** `obligations.py:354-356` opens a building row only when `story_id` is a
  non-empty string. The approved design says so (`sprint-change-proposal-2026-12-06-building-row-trigger.md`,
  A6; `spec-9-20:213-214`).
- **Existing test evidence:** every `_push` in `test_obligations.py:77-85` writes `story_id`; the
  four call sites at `:196`, `:217-218`, `:234`, `:289` all pass a Story. No test seeds a push without
  it. `test_push_own_branch_usecase.py:325-335` proves the write side omits `story_id`; the rule side
  is unread.
- **Missing verification:** `open_obligations` with `pushes.jsonl` holding a `branch.pushed` that has
  no `story_id`, plus a run state, opens no `:building:` row.
- **Demonstration:** make the building row fall back to the run's `story_id` when the push has none.
  Every current test passes and a shared Agent's push opens a spurious building row for a Story whose
  Dev is not building.
- **Consequence:** the `branch.pushed` optional-`story_id` contract has no consumer check.
- **Disposition:** `patch`. Add `test_should_open_no_building_row_when_a_shared_agent_pushes` to
  `test_obligations.py`, beside `:232-244`.

### 3. [medium] The digest routing test cannot see the DM side, so "instead" is unverified

- **Changed surface:** `digest_items` splits problems into the DM item and one OD item per DM-owned
  key (`health_digest.py:436-451`). The contract is "when the DM owns the overdue obligation, send
  that row's item to `operations-director` instead" (`spec-9-20:149-153`).
- **Existing test evidence:** `test_run_health_digest_usecase.py:1296-1333` seeds only the
  DM-owned obligation problem, so `delivered` is empty and no DM item is written. The test never asserts
  the DM inbox. Verified: `delivered = list(problems)` (the problem goes to the DM *and* the OD) keeps
  the test green. Existing DM-item tests (`:473-481`) run with no obligation records, so
  `addressed_to_operations` is empty there too.
- **Missing verification:** one pass with a DM-owned obligation problem and one non-DM problem:
  the DM item names only the non-DM problem; the OD item names only the obligation; the DM item's `ref`
  is still the digest id.
- **Demonstration:** drop the `not in operations` filter, or make it `problem.subject in operations`.
  The DM either keeps its own reminder (a stalled owner holds it) or the OD item disappears. Both
  pass.
- **Consequence:** a stalled Delivery Manager can receive the reminder it was meant to be spared, or
  lose the item.
- **Disposition:** `patch`. Extend the routing test (or add one) with two problems, one owned by the
  DM and one not, and assert both inboxes.

### 4. [medium] The AC 4 test cannot see the owner match, so "every obligation the session owns" is unverified

- **Changed surface:** `obligations.py:402` applies the `turn.ended` deadline only to rows whose
  `owner` is the session's Agent.
- **Existing test evidence:** `test_obligations.py:421-438` has one row, owned by
  `delivery-manager`, the same Agent that ended its turn unsettled. Verified: removing
  `row.owner == agent` from `:402` leaves the test green.
- **Missing verification:** two rows owned by the session, both overdue at the turn time; one row owned
  by another Agent, not moved.
- **Demonstration:** mark every row overdue when any session ends unsettled. The test passes and an
  unrelated Agent's obligation is wrongly rung.
- **Consequence:** one Agent's unsettled turn rings Agents that owe nothing.
- **Disposition:** `patch`. Add a second owned row and a foreign row to the AC 4 test and assert all
  three deadlines, and that only the owned rows become actions.

### 5. [medium] The claimed row's overdue `deadline` value is never asserted

- **Changed surface:** `_action_deadline` (`obligations.py:414-422`) gives a claimed row
  `clock.now()` on the first action and reuses the first record's `deadline` after that. The
  Escalation timing depends on it (`_escalation_due`, `:434-435`).
- **Existing test evidence:** `test_obligations.py:301-313` asserts the action kind and owner only.
  `test_sweep_obligations_usecase.py:445-463` asserts the absence of a ring. No test reads
  `fields["deadline"]` for a claimed row.
- **Missing verification:** the first `obligation.overdue` for a claimed row carries the clock's now,
  and a later action for the same key carries the same deadline.
- **Demonstration:** `_action_deadline` returns `clock.now()` unconditionally. Every test passes,
  and `clock.awake_since(deadline)` resets to 0 every loop, so the claimed row never escalates.
- **Consequence:** the claimed-row Escalation (the R21 guarantee) can never fire.
- **Disposition:** `patch`. In `test_sweep_obligations_usecase.py`, add a claimed-row test that
  asserts the first record's `deadline` equals `clock.now()`, advances the clock past
  `escalate_after_min` after the cap, and asserts the escalation record reuses the same `deadline`.

### 6. [low] The restart-reset claimed test is absence-only

- **Existing test evidence:** `test_sweep_obligations_usecase.py:445-463` passes with the whole sweep
  removed (verified). It shows the cleared count does not ring; it cannot show the pre-restart count
  would.
- **Missing verification:** the same seeded state with the count at `dispatch_refusal_loops` rings
  once; with the count cleared it does not.
- **Demonstration:** a sweep that never opens a claimed row passes this test.
- **Disposition:** `patch`. Assert the positive twin first (count 3 → one ring), then the cleared case.

### 7. [low] `test_should_derive_the_same_keys_and_deadlines_from_the_same_records` asserts only equality

- **Existing test evidence:** `test_obligations.py:294-298` compares two calls. Both calls returning
  `()` passes, so the test cannot fail when rows disappear.
- **Missing verification:** `assert first` (non-empty), before the equality compare.
- **Disposition:** `patch`. Add the non-empty assert.

### 8. [low] The new Operations Director `_held` branch has no test

- **Changed surface:** `_held` now reads the OD inbox too (`run_health_digest_usecase.py:373`).
- **Existing test evidence:** no test seeds an unacked `health` item in
  `operations-director/inbox.jsonl` and reruns the digest.
- **Demonstration:** loop over the DM only. The DM-owned obligation item is written again on every
  digest and no test fails.
- **Disposition:** `patch`. Seed an unacked OD item whose `ref` is the previous digest and assert the
  next digest writes no second OD item.

## Other findings

- `Obligation.settled_by` (`obligation.py:26`) is never populated or read; `open_obligations` passes
  no value at `obligations.py:156`, `:227`, `:372`. AC 1 says each row carries "its settling records",
  so either the field is dead (Speculative Generality) or AC 1 is partly unimplemented. Decide and
  record it; no test asserts it either way.
- The UAT case has not run: `TC-9.20-01:10` says `NOT RUN`, and the spec's `## Verification`
  (`spec-9-20:238-240`) still says `Not built`. No AC is proven only by the UAT, but the Story's own
  completion rule needs the live pass (an Agent really woken, the issue really opened).
- `_r10_seed` (`test_sweep_obligations_usecase.py:157-198`) does not cite the evidence path the plan
  asked for, and the DM inbox item and holdout record are synthetic. The times and owner do match the
  evidence; add the path and the `log.md:28` line as a comment so the next reader can check it.
