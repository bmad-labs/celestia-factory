# Review — Verification Gap Finder, Story 9.20, round 4

Diff `7eba9369...e4f0d245` on `feat/epic-9-reliability`, read at `43aa1e63` (the only commit after the
patch is docs and the fixture). Scope: R3-1 to R3-5, plus the requested UAT readiness check. Reports
read: `review-verification-gap-r3-s9-20.md`, `triage-9-20-r3.md`, `report-builder-9-20-fix3.md`.

Lens: does each round-3 fix fail when reverted, does each new test observe the behaviour it names, and
is the UAT case able to prove the live clauses?

## Verdict

FAIL. 0 high, 1 medium, 0 low. Every R3-1 to R3-5 product fix and its named test hold under its mutant.
One medium: the UAT case's scenario 1 ring-summary check asserts text the product never writes, so the
only live proof of AC 5 fails on a correct court.

## What was checked

- **Touched test files at HEAD:** `test_sweep_obligations_usecase.py` and
  `test_run_health_digest_usecase.py`, `75 passed in 21.28s`.
- **Mutants, in an exported copy of HEAD (removed after):**

| Row | Mutant | Result |
| --- | --- | --- |
| R3-1 | DM fault returns `(None, False)` again (`run_health_digest_usecase.py:402`) | `test_should_write_the_operations_director_item_when_the_delivery_manager_inbox_is_unreadable` RED: `[item] = records.records(...)` got 0 OD items |
| R3-1 | drop `if items and not wrote: return` (`:190-191`) | `test_should_write_no_record_when_the_item_write_fails` RED at `test_run_health_digest_usecase.py:806`, so the kept all-refused rule is pinned |
| R3-2 | one state-only `validating` phrase (`sweep_obligations_usecase.py:279-282`) | both validating question tests RED (`record the holdout result and move the run on`) |
| R3-3 | notice branch returns the item phrase (`:275-278`) | `test_should_ask_the_owner_to_read_and_ack_a_notice_when_a_notice_item_is_overdue` RED |
| R3-4 | old ring form `Overdue for X: decide the next step. <text>` (`:265-271`) | both `word_the_ring` tests RED |
| R3-5 | remove the `find_by_request_id` guard in `_write_overdue` (`:154-155`) | `test_should_write_one_overdue_record_when_two_loops_read_the_same_ledger` RED: `obligations.jsonl` appends `2 != 1` |

- **R3-1 fault cases:** the DM-fault test (`test_run_health_digest_usecase.py:1455-1496`) asserts one
  `operations-director` item, its `ref` equals the written digest, no DM append, the OD wake, and the
  answer's `woken`. The OD-fault test (`:1499-1560`) asserts one DM item, no OD append, then the resumed
  pass writes the OD item. Both assert the correct inbox.
- **R3-2 exact questions:** DM row asserts
  `<story> has waited 80 min for Domain Keeper to decide the next step after the holdout results. How should the Factory go on?`
  (`test_sweep_obligations_usecase.py:922`); Validator row asserts
  `<story> has waited 30 min for Kaveh to record the holdout result. How should the Factory go on?`
  (`:947`).
- **R3-3/R3-4 exact strings:** notice question at `:983-985`; run ring at `:1030`
  (`Overdue for Albedo: get a build result at the pushed sha; decide the next step`); item ring at
  `:1050` (`Overdue for Domain Keeper: Work waits; decide the next step`). Each is an equality check.
- **R3-5 fake:** `OverlappingRecords` (`test_sweep_obligations_usecase.py:107-135`) freezes the
  `obligations.jsonl` view for both loops and its `append` folds no repeat into `records()`, so the
  `_write_overdue` guard is the only barrier. Two loops plus `append_calls` make the test fail on the
  mutant, not a tautology. The same test's inbox assert (`== 1`) also pins the ring guard; the old
  one-loop test keeps its `== 0` inbox assert (`:465`).
- **23 spec-named tests:** every name in the spec `AC to test` table (`spec-…:228-232`) exists exactly
  once under `runtime/`. No earlier test was weakened: the R2-8 long-summary test still passes
  (`test_sweep_obligations_usecase.py:989-1005`).

## Finding

### 1. [medium] UAT scenario 1 asserts a ring summary that the product never writes, so the AC 5 live proof fails on a correct court

- **Changed surface:** the ring summary form, `Overdue for <owner>: <summary or settles>; decide the next step`
  (`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:265-283`), and the UAT pass
  check written against it (`tests/uat/testcases/TC-9.20-01-every-obligation-has-an-owner-and-a-deadline.md:137-139`):
  "its `summary` names `$STORY` and the records that settle that row".
- **Impacted consumer or site:** the person running scenario 1 on `factory-lab`; the DM ring `notice`
  selected by `s1-dm-ring-notice.jsonl` is the `_ring` notice for `run:$STORY:validating:<id>`
  (`sweep_obligations_usecase.py:139-144`).
- **Existing test evidence:** the R3-4 unit tests pin the actual form. A direct call at HEAD for a
  DM-owned validating row prints
  `'Overdue for Domain Keeper: decide the next step after the holdout results; decide the next step'`.
  It holds no `$STORY` and no settling-record name. `notice()` copies only that summary and
  `ref = row.opened_by` (`shared/domain/rules/inbox.py:25-41`); the obligation key rides the
  `request_id`, as D10 intends.
- **Missing verification:** a UAT check that matches the shipped summary, or a product summary that
  names the Story. The case asserts the second while the product implements the first.
- **Demonstration:** run scenario 1 on a correct court. The ring item exists, its request id carries
  `runner:obligation:run:$STORY:validating:<id>:<attempt>`, but its `summary` is
  `Overdue for <DM display name>: decide the next step after the holdout results; decide the next step`.
  The pass bullet at `:137` reads "names `$STORY`" and fails. The frozen unit tests cannot catch this,
  because they assert the summary the product actually writes.
- **Consequence:** the UAT case fails its own pass rule while the behaviour is correct. AC 5's live
  clause and AC 2's Escalation-as-GitHub-issue artifact have no other proof, so the Story cannot close
  on a green run until the bullet or the summary changes.
- **Disposition:** `patch` the case (the verifier owns it; the builder was told not to touch it). Assert
  the shipped form: owner display name, the owner-aware ask, and `; decide the next step`; move the
  Story claim to `request_id`. Do not change the product: R3-4 fixed this wording on purpose. If the
  design line "names the row and what settles it" (`designs/09-story-pipeline/obligations.md:61-62`)
  requires the row key in the summary, that is a design correction, not this patch.

## UAT: readiness and the live clauses

- **Fixture is ready.** `tests/uat/run/2026-12-07-01/fixture/factory-plan.yaml:100` and `:113` now carry
  `depends_on: []` for `todo-cli.5` and `todo-cli.6`, so scenario 1's unmerged `.4` no longer blocks
  them. The three specs exist (`fixture/stories/4-count.md`, `5-clear.md`, `6-stats.md`), and
  `fixture/setup.sh` copies the plan, `stories.yaml` and the three specs onto `staging`.
- **Only the UAT proves:**
  - **AC 1, restart clause** ("a restart rebuilds the same rows"): scenario 3 stops and starts a real
    runner. The unit test rebuilds rows inside one process.
  - **AC 5, live clause** ("the DM is rung again … with no operator step"): scenario 1 kills the real
    DM pane. The unit test replays the 2026-12-06 fixture synthetically.
  - **AC 2, Escalation as a GitHub artifact** (label, assignee, body): scenario 1 reads the created
    issue with `gh issue view`. The unit test stops at the command and record.
- **AC 4's live path is not proven.** Scenario 4 seeds `turn.ended` because Story 9.19 is not built; the
  seeded path proves no more than the unit test. The live turn-end remains for 9.19.
- The case is still `NOT RUN`, as the builder reported.

## Other findings

- `HEALTH_ITEM` in the `_settles` item branch (`sweep_obligations_usecase.py:276`) is unreachable: every
  health item carries `runner:health-item:` or `runner:obligation:` as its request id
  (`shared/domain/rules/health_digest.py:425`, `:452`), and `_runner_reminder`
  (`shared/domain/rules/obligations.py:190-192`) skips both, so no `item:<id>` row is opened for one.
  Harmless, but it is speculative generality: the branch cannot be observed and the notice test cannot
  cover it.
