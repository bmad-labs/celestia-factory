# Review 9.21 — Verification gap, round 3 (final)

Lens: can each round-3 fix fail a test? Revert each fix in a copy and watch for red.

- Range `0d48ca79...a98309bd`. Read at `a98309bd`.
- Method: own copy at `$TMPDIR/celestia-review-gap-9-21-r3/wt` from `git archive a98309bd`.
  Each mutant was an exact-string edit, the named tests ran, then the file was restored from a
  backup; `__pycache__` cleared after every step. 15 mutants.
- Baseline: 309 tests in the six touched test files passed before the mutants and again after the
  last restore. All 12 touched product and test files diff clean against `a98309bd`.
- Probes ran only in the copy and were deleted. No product edit, no UAT, no VM, no planning edit.

**Verdict: FAIL.** 0 high, 3 medium, 2 low. Eleven of the fifteen mutants die. Four changed lines
still survive a mutant: the runner's anchor argument, the plan row's escalation key, the health
opening filter, and the park-notice dedupe return. The round-3 A6 test still does not reach the guard
it claims.

## Mutants

| # | Fix | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| 1 | runner-start anchor | `runner_app.py:673` drop `RUNNER_STARTED_AT,` | **SURVIVED** (58 passed) | none — finding 1 |
| 2 | runner-start anchor | `obligations.py:497-498` drop the `moment >= factory_start` filter | KILLED (4 failed) | `test_obligations.py:564`, `:615`, `:653`; `test_sweep_obligations_usecase.py:739` |
| 3 | `opened_at` filter | `obligations.py:118` drop `at >= row.opened_at` | KILLED (1 failed) | `test_sweep_obligations_usecase.py:739` |
| 4 | `opened_at` filter | `sweep_obligations_usecase.py:228-236` drop the opening filter on health keys | **SURVIVED** (33 passed) | none — finding 4 |
| 5 | `opened_at` key | `sweep_obligations_usecase.py:292-296` drop the opening from the plan key | KILLED (1 failed) | `test_sweep_obligations_usecase.py:739` |
| 6 | `opened_at` key | `sweep_obligations_usecase.py:178` `_record_key` → `request_key(row.key, "escalation")` | **SURVIVED** (33 passed) | none — finding 2 |
| 7 | notice retry | `set_run_state_usecase.py:245-248` write the notice after the move | KILLED (6 failed) | `test_set_run_state_usecase.py:570`, `:587`, `:606`, `:627`, `:487`, `:448` |
| 8 | notice retry | `reconcile_runs_usecase.py:164-167` write the notice after the move | KILLED (4 failed) | `test_reconcile_runs_usecase.py:411`, `:430`, `:454`, `:476` |
| 9 | notice retry | `set_run_state_usecase.py:271-280` drop the notice read guard | KILLED (1 failed) | `test_set_run_state_usecase.py:606` |
| 10 | notice retry | `set_run_state_usecase.py:286` dedupe hit `return True` → `return False` | **SURVIVED** (118 passed) | none — finding 5 |
| 11 | reconcile guard | `reconcile_runs_usecase.py:101-106` drop the run-log read guard | KILLED (1 failed) | `test_reconcile_runs_usecase.py:411` |
| 12 | reconcile guard | `reconcile_runs_usecase.py:157-168` drop the park-move read guard | KILLED (1 failed) | `test_reconcile_runs_usecase.py:430` |
| 13 | `decisions` `since` | `obligations.py:531` drop `at >= since` | KILLED (1 failed) | `test_obligations.py:653` |
| 14 | A6 guard reach | `set_run_state_usecase.py:254` `if not known:` → `if True:` | **SURVIVED** (118 passed) | none — finding 3 |
| 15 | A3 integration | `register_session_start_usecase.py:104` `if not keep_outcome:` → `if True:` | KILLED (2 failed) | `test_register_session_start_usecase.py:185` and `:156` |

## Findings

### The runner's anchor argument has no test

- **Changed surface:** `runtime/celestia/apps/runner_app.py:673` passes `RUNNER_STARTED_AT` (`:307`) as
  the sweep's `factory_start`. The rule is pinned; the production wiring is not.
- **Impacted consumer or site:** the registered `clocks.sweep-obligations` entry, built by
  `build_runner` at `runner_app.py:665-674`.
- **Existing test evidence:** `test_should_run_the_registered_obligation_sweep_without_a_wiring_error`
  (`apps/test_runner_app.py:485`) runs the entry over an empty tmp home: the sweep returns
  `{"woken": []}` before any row opens. Dropping the argument leaves `factory_start=None`, so the
  `_plan_rows` filter is skipped, and the test stays green (mutant 1, 58 passed).
- **Missing verification:** an assertion that the registered sweep anchors at the runner start, not
  at the oldest PO start the records hold.
- **Demonstration:** with the argument gone, a persistent `.factory` whose earlier run pushed a
  `plan/` branch settles the current run's plan row, and the PO is never rung (E1 returns). No test
  reads the value from `build_runner`.
- **Consequence:** the high-severity E1 silence ships again, and only a rule-level test would notice
  a mistake in `_plan_rows`, never in the composition root.
- **Disposition:** `patch` — add `test_should_anchor_the_registered_plan_row_at_the_runner_start` to
  `apps/test_runner_app.py`: `monkeypatch.setattr(runner_app, "RUNNER_STARTED_AT", NOW)`, seed a PO
  `session.started` and a `plan/` push before `NOW` in the tmp home, make the outside git answer an
  empty `ls_tree`, run the entry, and assert one `plan:` `rering` record at `attempt` 1.

### The plan row's escalation request keeps the unanchored key

- **Changed surface:** `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:178`
  `request_id = _record_key(row, "escalation")`; `_record_key` (`:292-296`) joins the opening only
  for `plan:` rows.
- **Impacted consumer or site:** `_escalate` at `:177-211`, which looks the key up with
  `find_by_request_id(ESCALATIONS, request_id)` (`:196`) before opening the question.
- **Existing test evidence:** `test_should_open_a_rescue_escalation_as_the_runner`
  (`test_sweep_obligations_usecase.py:393`) pins the validating row's key only. No test escalates the
  `plan:` row, so the revert passes all 33 sweep tests (mutant 6).
- **Missing verification:** a test where an earlier opening's escalation request exists and the
  current opening must still ask.
- **Demonstration:** probe in the copy, run twice. Seeded `escalations.jsonl` record keyed
  `obligation:plan:acme-shop:escalation` (through `FakeRecords.seed`), two PO starts, plan absent,
  current opening at `rering_cap` with health done. Shipped code: `bus: ['OpenEscalationCommand']`.
  With the mutant: `bus: []`, and the `escalation` overdue record is still written. The whole run
  sees no question.
- **Consequence:** after one run's plan row escalated, every later opening writes an `escalation`
  overdue record and opens no Escalation: the Operations Director is never asked.
- **Disposition:** `patch` — add
  `test_should_open_the_plan_escalation_when_an_earlier_run_escalated_the_same_key` beside
  `test_should_open_a_rescue_escalation_as_the_runner`, seeding the old request with `FakeRecords.seed`
  (constructor seeding does not fill `_first`, so `find_by_request_id` misses it).

### The A6 test still passes with the request-id guard removed

- **Changed surface:** `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:254`
  `if not known:`, and the test at `test_set_run_state_usecase.py:487-511` whose comment says "the
  request-id guard must hold".
- **Impacted consumer or site:** `_park_refused_claim` at `:222-265`.
- **Existing test evidence:** mutant 14 (`if not known:` → `if True:`) passes the whole file
  (118 passed). A single-test run shows why: the seeded stale park record
  (`test_set_run_state_usecase.py:497-506`) has fields without `reason`, so the append raises
  `FactoryError` `REQUEST_ID_REUSED` ("was used with different input"), caught at
  `set_run_state_usecase.py:257-263`, and the assertion `["parked", "claimed"]` holds. The guard is
  never the branch under test; a second branch masks it.
- **Missing verification:** a test that observes the guard itself, or an honest statement that the
  store dedupe is what protects the park.
- **Demonstration:** the store (`jsonl_record_repository.py:75-82`) returns the first record when the
  request id matches and the content is equal. Seeding the stale record with the move's exact fields
  makes `append` return it silently, so `if True:` also leaves one park record and the test still
  passes. No test can fail on this line while the store dedupes.
- **Consequence:** the round-3 report's "gap 3 DONE" is not true. The line is defensive and
  unreachable through the real store; the test named after it pins the store, not the guard.
- **Disposition:** `patch` — either seed the same-content record and rename the test to
  `test_should_write_one_park_when_the_store_folds_the_keyed_park_record` (assert one record and one
  notice), or drop the guard. Do not keep a comment that claims coverage the test does not have.

### The health opening filter has no test

- **Changed surface:** `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:228-236`
  keeps a health record only when `at >= opened[key]`.
- **Impacted consumer or site:** `_maintain_health` (`:214-247`), which re-adds a health problem for a
  row the records say reached its health action.
- **Existing test evidence:** `test_should_name_the_plan_pr_when_the_plan_row_reaches_its_health_record`
  (`test_sweep_obligations_usecase.py:720`) runs one opening only. Dropping the filter passes all 33
  sweep tests (mutant 4).
- **Missing verification:** a fresh opening must ignore an earlier run's health record for the
  shared `plan:` key.
- **Demonstration:** probe in the copy, one old health record on `obligations.jsonl`, two PO starts,
  `factory_start` one minute before the current start, `FakeHealth`. Shipped code: `{}`. With the
  filter dropped: `['runner:obligation:plan:acme-shop']` for a row that has not reached its health
  action.
- **Consequence:** a stale health problem is raised at once on a restart, so `celestia status`
  reports an obligation problem the current run has not earned.
- **Disposition:** `patch` — add `test_should_ignore_an_earlier_runs_plan_health_record` beside the
  health test, seeding the old health record and asserting `health.open == {}`.

### The notice dedupe return is untested on both park paths

- **Changed surface:** `set_run_state_usecase.py:286-287` and
  `reconcile_runs_usecase.py:203-204`: a deduped append returns `True`, so the park continues.
- **Impacted consumer or site:** `_ring_park` on the claim path and the reconcile path.
- **Existing test evidence:** reverting to `return False` passes 118 and 33 tests (mutant 10). The
  fault tests fail the read and the append, never the dedupe return.
- **Missing verification:** a store whose `find_by_request_id` misses but whose `append` folds the
  item.
- **Demonstration:** with `return False`, the claim stays on that pass and the next reconcile
  dispatches again; the notice is then found and the park written. One extra dispatch, no lost park.
- **Consequence:** none beyond a duplicated dispatch in a race the real store already folds.
- **Disposition:** `defer` — the branch is a race guard; the store dedupe keeps the outcome. Record
  it as untested rather than forcing a fake that cannot happen.

## AC to test, after round 3

| AC | New behavior | Test that fails when wrong |
| --- | --- | --- |
| 1 | oldest PO start at or after the Factory start opens the row | `test_obligations.py:564`, `:615` |
| 1 | push or split decision before the start does not settle | `test_obligations.py:564`, `:653` |
| 1 | **the runner passes its own start** | **none — finding 1** |
| 1 | run 2 rings once again, same health row ignored | `test_sweep_obligations_usecase.py:739`; **health — finding 4** |
| 1 | **plan escalation in a later run** | **none — finding 2** |
| 2 | park on the claim and the reconcile retry, notice first | `:570`, `:587`, `:606`, `:627`, `:411`, `:430`, `:454`, `:476` |
| 2 | **a deduped notice keeps the park** | **none — finding 5** |
| 2 | **the request-id park guard** | still not reached — finding 3 |
| 5 | another decision subject leaves the row open | `test_obligations.py:681` |
| 6 | a resume keeps the outcome mark, the acked item opens no row | `test_register_session_start_usecase.py:185` |

## Other findings

- The spec still says the plan row opens at the PO's **newest** `session.started`
  (`spec-9-21-…md:120`), while settled decision 1 (`:143-145`) and the code use the oldest start at or
  after the Factory start. One of the two lines is stale; the leader should correct it.

## Evidence

Product tests, run in the copy with `uv run --no-project --with pytest==9.2.0 --with
jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`:

1. Baseline before the mutants: `309 passed` over
   `shared/domain/rules/test_obligations.py`,
   `modules/clocks/usecases/test_sweep_obligations_usecase.py`,
   `modules/delivery/usecases/test_reconcile_runs_usecase.py`,
   `modules/story/usecases/test_set_run_state_usecase.py`,
   `modules/sessions/usecases/test_register_session_start_usecase.py`,
   `apps/test_runner_app.py`.
2. Mutant results: the table above; each run used `-p no:cacheprovider` with the cache cleared.
3. After the last restore: the same `309 passed`; `diff` against `a98309bd` is empty for all 12
   touched files.
4. Probes: the plan escalation and the health filter, both run against the shipped code and the
   mutant, then deleted. `test_probe_gap_r3.py`, `test_probe_gap_health_r3.py`.

Not run here: the four full gates (the report's claim at `df491f35`), UAT `TC-9.21-01` (no VM in this
review), and the live court.
