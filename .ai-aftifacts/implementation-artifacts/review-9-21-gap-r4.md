# Review 9.21 — Verification gap, round 4 (final)

Lens: can each round-4 fix fail a test? Revert each fix in a copy and watch for red.

- Range `a98309bd...16bde80f`. Read at `16bde80f`.
- Method: own copy at `$TMPDIR/celestia-review-gap-9-21-r4` from `git archive 16bde80f`.
  Each mutant was an exact-string edit, the named tests ran, then the file was restored from its
  saved bytes; sha256 was compared before and after every row and matched. `__pycache__` cleared
  after every step. 14 mutants, 15 runs (the append-return row was run on both park paths).
- Baseline: 293 tests in the five touched test files passed before the mutants.
- Probes ran only in the copy and were deleted. No product edit, no UAT, no VM, no planning edit.

**Verdict: FAIL.** 0 high, 2 medium, 0 low. Eleven of the fourteen mutants die. Three changed lines
still survive a mutant: the append-failure `return` on both park paths (`reconcile`, `set_run_state`),
and the store-fold notice `return True` on both park paths (`reconcile`, `set_run_state`). The
round-4 "dedupe hit DONE" row cites a test that exercises the other dedupe branch.

## Mutants

| # | Fix | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| 1 | anchor | `obligations.py:502-505` pick `min(starts)` (oldest start overall) | **KILLED** (7 failed) | `test_obligations.py:568`, `:622`, `:642`; `test_sweep_obligations_usecase.py:738`, `:766`, `:802`; `test_runner_app.py:499` |
| 2 | anchor | `obligations.py:503` pick `starts[0]` (oldest session id, not newest) | **KILLED** (7 failed) | same seven |
| 3 | anchor | `obligations.py:505` `min(window)` → `max(window)` (newest start of the session) | **KILLED** (3 failed) | `test_obligations.py:536`, `:603`; `test_sweep_obligations_usecase.py:696` |
| 4 | escalation key | `sweep_obligations_usecase.py:296-298` `request_key(row.key, suffix)` (drop the opening) | **KILLED** (2 failed) | `test_sweep_obligations_usecase.py:802` and `:738` |
| 5 | A6 guard | `set_run_state_usecase.py:254` `if not known:` → `if True:` | **KILLED** (1 failed) | `test_set_run_state_usecase.py:514` |
| 6 | health opening | `sweep_obligations_usecase.py:240` `health_keys` → `opened` | **KILLED** (1 failed) | `test_sweep_obligations_usecase.py:766` |
| 7 | read guard | `reconcile_runs_usecase.py:103` drop `KeyError` | **KILLED** (1 failed) | `test_reconcile_runs_usecase.py:433[fault0]` |
| 8 | read guard | `reconcile_runs_usecase.py:103` drop `ValueError` | **KILLED** (1 failed) | `test_reconcile_runs_usecase.py:433[fault1]` |
| 9 | move-append guard | `reconcile_runs_usecase.py:172-180` remove the append `try/except` | **KILLED** (1 failed) | `test_reconcile_runs_usecase.py:451` |
| 10 | move-append guard | `reconcile_runs_usecase.py:180` and `set_run_state_usecase.py:263` `return` → `pass` | **SURVIVED** (36 and 118 passed) | none — finding 1 |
| 11 | store-fold dedupe | `reconcile_runs_usecase.py:203-204` `return True` → `False` | **SURVIVED** (36 passed) | none — finding 2 |
| 12 | store-fold dedupe | `set_run_state_usecase.py:286-287` `return True` → `False` | **SURVIVED** (118 passed) | none — finding 2 |
| 13 | find dedupe | `reconcile_runs_usecase.py:191-192` `return True` → `False` | **KILLED** (2 failed) | `test_reconcile_runs_usecase.py:451`, `:473` |
| 14 | find dedupe | `set_run_state_usecase.py:272-273` `return True` → `False` | **KILLED** (1 failed) | `test_set_run_state_usecase.py:611` |

## Findings

### The append-failure return lets the park command run with no move record, and no test sees it

- **Changed surface:** `reconcile_runs_usecase.py:180` `return` after "the park move was not written",
  and the same shape at `set_run_state_usecase.py:263`. Both guard the `append` of the park move.
- **Impacted consumer or site:** `_park_refused` (`reconcile:171-184`) and `_park_refused_claim`
  (`set_run_state:254-265`). On a store fault the `return` skips `ParkStoryCommand`, so the Lab is not
  parked while the run log still says `claimed`.
- **Existing test evidence:** `test_should_park_on_the_next_pass_when_the_park_move_append_fails`
  (`test_reconcile_runs_usecase.py:451`) asserts only `(len(moves), len(items)) == (1, 1)` and the
  warning text. It never reads `case.bus.commands`. `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails`
  (`test_set_run_state_usecase.py:594`) likewise checks the state records, the DM item and the log
  text, not the commands. Mutant 10 (`return` → `pass`) leaves both assertions true.
- **Missing verification:** an assertion that the failed-append pass sends no `ParkStoryCommand`, and
  that the retry pass sends exactly one.
- **Demonstration:** probe in the copy. Shipped code, first pass on a failed append:
  `['DispatchStoryCommand', 'WakeAgentCommand']`. With mutant 10:
  `['DispatchStoryCommand', 'WakeAgentCommand', 'ParkStoryCommand']`. Both shipped tests stay green
  (36 and 118 passed).
- **Consequence:** the "record first, then act" invariant breaks silently. The Lab is asked to park
  while the run record still says `claimed`, and the next pass asks again. No current test observes
  the command.
- **Disposition:** `patch` — in `test_should_park_on_the_next_pass_when_the_park_move_append_fails`,
  capture the commands of the first pass and assert `ParkStoryCommand` is absent; assert exactly one
  after the second pass. Do the same in `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails`.

### The store-fold notice branch is still untested, and the round-4 row names the wrong branch

- **Changed surface:** `reconcile_runs_usecase.py:203-204` and `set_run_state_usecase.py:286-287`:
  when `append` returns a record whose id differs from the new item, the notice is treated as written
  and `_ring_park` returns `True`.
- **Impacted consumer or site:** `_ring_park` at `reconcile:157` and `set_run_state:240`, the ring
  that AC 2 requires before the park move.
- **Existing test evidence:** mutant 11 and 12 (`return True` → `False`) pass all 36 reconcile tests
  and all 118 set-run tests. The test the round-4 report names,
  `test_should_leave_the_claim_when_the_park_record_cannot_be_read`
  (`test_reconcile_runs_usecase.py:473`, `test_set_run_state_usecase.py:611`), seeds a `find` fault.
  It reaches the **find** dedupe (`reconcile:191-192`, `set_run_state:272-273`), which mutants 13 and
  14 show is covered. It never reaches the append fold.
- **Missing verification:** a store whose `find_by_request_id` misses the notice key but whose
  `append` folds it (returns an existing record with a different id).
- **Demonstration:** with `return False`, a folded append reports failure, `_park_refused` returns
  before the move, and the next pass re-dispatches and parks. Every assertion in the two park suites
  still passes. The round-4 row says "the notice-found `return True` is exercised by the park-record
  read-fault retry test" — that sentence is true for the find branch and false for this branch, the
  one r3 finding 5 named.
- **Consequence:** a regression on the store-fold race guard ships unnoticed: one extra dispatch and
  a delayed park, no lost park. The report records the row as DONE on coverage it does not have.
- **Disposition:** `patch` — add a fake whose `find_by_request_id` misses `runner:park-item:<story>:<claim>`
  and whose `append` answers a different-id record; assert one notice, one move and one
  `ParkStoryCommand`, in both park suites. Or mark the row `defer` as r3 did, and strike the DONE
  claim; the branch is a race guard the real store folds.

## AC to test, after round 4

| Round-4 row | Test that fails when wrong |
| --- | --- |
| anchor: newest session id, oldest start of it | `test_obligations.py:568`, `:622`, `:536`, `:603`; `test_sweep_obligations_usecase.py:738`, `:696`; `test_runner_app.py:499` |
| escalation key names the opening | `test_sweep_obligations_usecase.py:802` |
| A6 request-id park guard | `test_set_run_state_usecase.py:514` |
| health problem from the current opening only | `test_sweep_obligations_usecase.py:766` |
| run-log read catches `KeyError`/`ValueError` | `test_reconcile_runs_usecase.py:433` |
| park-move append failure leaves the claim | `test_reconcile_runs_usecase.py:451` |
| **append failure skips the park command** | **none — finding 1** |
| **store-folded notice keeps the park** | **none — finding 2** (both paths) |
| find-hit notice keeps the park | `test_reconcile_runs_usecase.py:451`, `:473`; `test_set_run_state_usecase.py:611` |

## Other findings

- The report says "The anchor mutation (oldest start overall) fails three rule tests". It fails seven
  tests across the rule, sweep and runner files. The claim is understated, not wrong in substance.
- The report says the story-side move-append guard "had the same test since round 3". The test exists,
  but it does not pin the guard's `return` (finding 1).

## Evidence

Product tests, run in the copy with `uv run --no-project --with pytest==9.2.0 --with
jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q -p no:cacheprovider`:

1. Baseline before the mutants: `293 passed` over
   `shared/domain/rules/test_obligations.py`,
   `modules/clocks/usecases/test_sweep_obligations_usecase.py`,
   `modules/delivery/usecases/test_reconcile_runs_usecase.py`,
   `modules/story/usecases/test_set_run_state_usecase.py`,
   `apps/test_runner_app.py`.
2. Mutant results: the table above. Each row restored its file and the sha256 before/after matched.
3. Probes: the append-return command list, run against the shipped code and mutant 10, then deleted.
   `test_probe_gap_r4.py`.
4. `__pycache__` cleared after every restore. The review copy and the driver were removed.

Not run here: the four full gates (the report's claim at `e3bf3366`), UAT `TC-9.21-01` (no VM in this
review), and the live court.
