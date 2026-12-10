# Review 9.21 — Verification gap, round 2

Lens: can each A1–A11 fix fail a test?

- Range: `27155907...0d48ca79`. Read at `0d48ca79`.
- Method: own worktree at `$TMPDIR/celestia-review-gap-9-21-r2/wt`, detached at `0d48ca79`.
  Each fix reverted in that copy with an exact-string edit, the named test run, then the file
  restored with `git checkout --`. `__pycache__` was cleared after each restore.
- Baseline: 31 named tests passed before the mutants; 809 tests in the 11 touched test files
  passed after the last restore. `git status` clean; `HEAD` is `0d48ca79`.
- No product edit, no UAT, no VM, no planning edit.

**Verdict: FAIL.** 0 high, 2 medium, 2 low. Every A1–A11 product change kills at least one
test, but three guarded branches still survive a mutant, and one test overclaims what it reaches.

## Mutants

| # | Row | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| 1 | A1 | `obligations.py:485` `min(starts, …)` → `max(…)` (oldest → newest) | KILLED (2 failed) | `test_obligations.py:532`, `test_sweep_obligations_usecase.py:696` |
| 2 | A1 | `obligations.py:510` drop `at >= since` on the `pushes` loop | KILLED | `test_obligations.py:550` |
| 3 | A1 | `obligations.py:515` drop `at >= since` on the `decisions` loop | **SURVIVED** (71 passed) | none |
| 4 | A2 | `reconcile_runs_usecase.py:123` `if refused:` → `if False:` | KILLED | `test_reconcile_runs_usecase.py:368` |
| 5 | A3 | `register_session_start_usecase.py:104` `if not keep_outcome:` → `if True:` | KILLED | `test_register_session_start_usecase.py:156` |
| 6 | A3 | `launch_session_handler.py:403` `last_outcome_at=registered.last_outcome_at` → `None` | KILLED | `test_launch_session_handler.py:505` |
| 7 | A4 | `set_run_state_usecase.py:242` move append try/except removed | KILLED | `test_set_run_state_usecase.py:543` |
| 8 | A4 | `set_run_state_usecase.py:261` notice append try/except removed | **SURVIVED** (115 passed) | none |
| 9 | A4 | `reconcile_runs_usecase.py:154` move append try/except removed | **SURVIVED** (29 passed) | none |
| 10 | A4 | `reconcile_runs_usecase.py:176` notice append try/except removed | **SURVIVED** (29 passed) | none |
| 11 | A5 | `build_result.py:145` reason loses `: the build wrote none` | KILLED | `test_read_build_result_usecase.py:2090` |
| 12 | A6 | `set_run_state_usecase.py:241` `find_by_request_id(...) is None` → `if True:` | **SURVIVED** | 1 passed (`test_set_run_state_usecase.py:487`) |
| 13 | A7 | `execute_request_usecase.py:1047` warning → `pass` | KILLED | `test_execute_request_usecase.py:1286` |
| 14 | A7 | `execute_request_usecase.py:1043` refresh body → `return` | KILLED | `test_execute_request_usecase.py:1311` |
| 15 | A8 | `decision.py:21` `PLAN_SUBJECTS` → `("split",)` | KILLED | `test_obligations.py:564` |
| 16 | A9 | `test_turn_outcome.py:72` deadline → `None` | 14 passed (expected) | none — test-validity fix, no product branch |
| 17 | A10 | `dispatch_story_usecase.py:192` `raise DispatchHeld(` → `raise FactoryError(` | KILLED | `test_dispatch_story_usecase.py:826` |
| 18 | A11.1 | `execute_request_usecase.py:880` drop the replay `_refresh_plan_tree()` | KILLED | `test_execute_request_usecase.py:1879` |
| 19 | A11.2 | `obligation_logs.py:22` `decisions` moved to `OUTCOME_LOGS` | KILLED | `test_sweep_obligations_usecase.py:625` |
| 20 | A11.4 | `runner_app.py:661` swap `outside.git` and `home.gate` | KILLED | `test_runner_app.py:485` |
| 21 | A11.5 | `sweep_obligations_usecase.py:49` plan `SETTLES` text replaced | KILLED | `test_sweep_obligations_usecase.py:719` |

Method note: mutant 19 changes two tuples but keeps the file size. A stale `.pyc` once answered
red on the restored tree at `test_sweep_obligations_usecase.py:640`; clearing `__pycache__`
answered green. Every mutant below was re-run with a clear cache. The survivors are real.

## Findings

### A4's notice guard, and both reconcile guards, have no fault test

- **Severity:** medium.
- **Changed surface:**
  - `modules/story/usecases/set_run_state_usecase.py:261-265`
    `try: written = self._records.append(log, item)` … `except (FactoryError, OSError)`.
  - `modules/delivery/usecases/reconcile_runs_usecase.py:153-162` (the park move append) and
    `:176-180` (the DM notice append).
- **Untested branch:** a store fault on each of those three appends.
- **Test that closes it:** the file has one fault test, `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails`
  (`test_set_run_state_usecase.py:543`), and it fails only the *second* append of
  `runs/<story>/state.jsonl`, which is the move at `:242`. No test fails the inbox append at `:261`,
  and no test makes either reconcile append fail. Mutants 8, 9 and 10 survive the whole files
  (`115 passed`, `29 passed`, `29 passed`).
- **Why it matters:** the move guard leaves the run `claimed`, so the next reconcile retries. The
  notice guard runs *after* the move, so the run is already `parked`; a fault at `:261` logs and
  returns, and no later pass re-parks a parked run. The DM then never sees the holder. No test says
  the notice survives or is re-rung.

### The `decisions` copy of the `since` guard is unpinned

- **Severity:** medium.
- **Changed surface:** `shared/domain/rules/obligations.py:512-516`
  `if at is not None and at >= since:` on the `decisions` loop.
- **Untested branch:** a `decision.recorded` with `subject: split` or `new-epic` dated *before* the
  oldest PO `session.started`.
- **Test that closes it:** `test_should_open_the_plan_row_when_the_plan_push_is_before_the_factory_start`
  (`test_obligations.py:550`) seeds an early *push* only. No test seeds an early decision, so
  mutant 3 survives `test_obligations.py` and `test_sweep_obligations_usecase.py` (71 passed). The
  push test pins the mirror loop; the decision loop can regress alone and stays green. Effect: an
  old split suppresses the plan ring for the whole current window.

### A6's replay test reaches the state check, not the request-id guard

- **Severity:** low.
- **Changed surface:** `modules/story/usecases/test_set_run_state_usecase.py:487-500`; guard at
  `modules/story/usecases/set_run_state_usecase.py:241`.
- **Untested branch:** `if self._records.find_by_request_id(path, move.request_id) is None:` and the
  notice dedupe at `:264`.
- **Test that closes it:** none yet. The second `_dispatch` returns at `run.state is not CLAIM`
  (`:232`) because the first call appended the `parked` move, so the request-id guard is never
  evaluated. Mutant 12 (guard → `if True:`) passes the test. The test does pin the observable
  "one park, one DM item"; it does not reach "the park's own guard" its comment names. The guard
  looks unreachable through `_dispatch` while the state check stands, so treat it as defensive and
  stop claiming coverage.

### A3's triage-named outcome tests are absent

- **Severity:** low.
- **Changed surface:** `register_session_start_usecase.py:104` and
  `launch_session_handler.py:403` are pinned by two unit tests (mutants 5 and 6 die). The triage
  asked for two more: "resume then no new answer → no ring; a new answer after resume → settles".
- **Untested branch:** the AC 6 composition — a resumed PO whose item was settled by `pr open`
  must not ring, and a new answer after the resume must settle it.
- **Test that closes it:** none. No test combines a resume record with `open_obligations` or the
  sweep. The mechanism is covered; the acceptance outcome is not.

## AC to test, after round 2

| AC | New behavior | Test that fails when wrong |
| --- | --- | --- |
| 1 | claimed deadline, stable on reread | unchanged, kills |
| 1 | oldest PO start opens the row; restart after the deadline rings | `test_obligations.py:532`; `test_sweep_obligations_usecase.py:696` |
| 1 | push before the start does not settle | `test_obligations.py:550` |
| 1 | **decision before the start does not settle** | **none — finding 2** |
| 2 | park on the claim path | unchanged, kills |
| 2 | **park on the reconcile retry** | `test_reconcile_runs_usecase.py:368` |
| 2 | **`DispatchHeld`, not plain `FactoryError`** | `test_dispatch_story_usecase.py:826` |
| 3 | blocked reason and no glob | `test_read_build_result_usecase.py:2090` |
| 4 | both heads; merge refresh; log on fault; claim after merge | `:6589`, `:1237`, `:1286`, `:1311` |
| 4 | replayed merge refreshes the tree | `:1879` |
| 5 | split/new-epic settles; loader always reads `decisions` | `test_obligations.py:564`; `test_sweep_obligations_usecase.py:625` |
| 5 | sweep wiring runs | `test_runner_app.py:485` |
| 5 | plan row health text | `test_sweep_obligations_usecase.py:719` |
| 6 | registry mark after / before the ack | unchanged, kills |
| 6 | **resume keeps the mark, no false ring** | unit only — finding 4 |
| — | park notice store fault (both paths) | **none — finding 1** |

## Not a finding

- A9 is a test-validity repair. Reverting `deadline=NOW + timedelta(minutes=10)` to `None`
  leaves `test_turn_outcome.py` green (14 passed). No product branch reads that field, so no
  mutant can fail. The fixture is legal now; that is the whole change.
- A5 and A6 changed tests only; the product lines they pin are mutants 11 and 12. A5's product
  mutant dies. A6's does not, for the reason in finding 3.
