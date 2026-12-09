# Review 9.21 — Verification gap, round 1

Lens: is every AC and every new branch covered by a test that fails when the line is wrong?

- Range: `37b5ebaf...27155907`. Read at `27155907` (`6485271c` holds the product code).
- Method: own worktree at `$TMPDIR/celestia-review-gap-9-21/wt`, detached at `27155907`. Eight
  mutants, each restored with `git checkout --`; `git status` clean at the end.
- Baseline before the mutants: `512 passed` over the nine test files the plan names.
- No UAT, no VM, no product edit.

**Verdict: FAIL.** 1 high, 4 medium, 2 low. Verification would pass while AC 2 does not fire in
production.

## Mutants

| # | Area | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| 1 | Deadline determinism | `overdue_actions`: `deadline = row.deadline if not done else clock.now()` | 12 failed | `test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates` |
| 2 | Park key replay | `move_id = f"runner:park:{request.story_id}"` (claim id dropped) | 1 failed | `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live` |
| 3 | `spec_path` folder | quick branch returns `<folder>/<id>-*.md` | 2 failed | `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3`; `test_should_name_the_spec_folder_when_a_missing_spec_is_named[add-login.1]` |
| 4 | Both heads | `staging = ref_sha(..., REMOTE_MAIN_BRANCH)` | 1 failed | `test_should_name_main_and_staging_heads_when_sync_staging_answers` |
| 5 | Plan row settle | `decisions` moved back to `OUTCOME_LOGS` | 91 passed | **none** — finding 3 |
| 6 | Park trigger | `raise DispatchHeld(` → `raise FactoryError(` at `dispatch_story_usecase.py:192` | 175 passed | **none** — finding 1 |
| 7 | Replay refresh | drop `self._refresh_plan_tree()` at `execute_request_usecase.py:880` | 27 passed | **none** — finding 2 |
| 8 | Plan window | `max(starts, ...)` → `min(...)`, and drop `at >= since` at `:509`/`:514` | 65 passed | **none** — finding 4 |

Mutant 2 note: the killer is the J3 test's exact-key assertion at `test_set_run_state_usecase.py:464`,
not `test_should_write_one_park_when_the_claim_is_replayed`. That replay test calls `execute` twice
with one request id, and the second call answers from `_answer_again`
(`set_run_state_usecase.py:116-118`) before `_dispatch`, so it never reaches `_park_refused_claim`
twice.

## Restart determinism and the before-ack mark

- **Restart rebuilds from records — yes.** `test_should_build_the_same_claimed_deadline_when_the_records_are_read_twice`
  (`shared/domain/rules/test_obligations.py:346-357`) passes the same record mapping to
  `open_obligations` twice with `now` two hours apart and asserts `first == second` and
  `row.deadline == NOW - timedelta(minutes=20)`. `test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates`
  (`modules/clocks/usecases/test_sweep_obligations_usecase.py:843-869`) runs the real sweep four times
  over `FakeRecords` and asserts every written `deadline` is `2026-12-06T02:31:00Z`. No test reads a
  memoised deadline; mutant 1 fails, so the deadline cannot be re-anchored to the current clock.
- **Registry mark before the ack — yes.** Dropping `session.last_outcome_at >= acked_at`
  (`obligations.py:238-239`) fails `test_should_keep_an_item_open_when_the_outcome_mark_is_before_the_ack`
  (`test_obligations.py:605-625`) with `Right contains one more item: 'item:…'`. The counter-test
  `test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack` (`:582`) covers the
  positive side.

## AC to test

| AC | New behavior | Test that fails when wrong |
| --- | --- | --- |
| 1 | claimed deadline `claim_wait_min` | `test_obligations.py:330` |
| 1 | same deadline when read twice / after a loop | `test_obligations.py:346`; `test_sweep_obligations_usecase.py:589`, `:843` |
| 1 | two config keys, default and `[timeouts]` | `test_config.py:356`; `test_load_config.py:781` |
| 2 | park move, reason, DM notice, wake | `test_set_run_state_usecase.py:448` |
| 2 | own Dev does not park | `test_set_run_state_usecase.py:472` |
| 2 | one park on a replayed claim request | `test_set_run_state_usecase.py:487` |
| 2 | a `done` spec does not park | `test_set_run_state_usecase.py:503` |
| 2 | handler answers the holder | `test_dispatch_story_handler.py:70` |
| 2 | runner may move `claimed → parked` | `test_run.py:62`, `:73` |
| 2 | **use case raises `DispatchHeld`, not plain `FactoryError`** | **none — finding 1** |
| 3 | folder for a project-flow id / quick-flow id | `test_story_spec.py:137` (`4-5`, `add-login.1`) |
| 3 | build result writes the folder | `test_read_build_result_usecase.py:2090` |
| 4 | answer names both heads | `test_execute_request_usecase.py:6589` |
| 4 | a Plan merge refreshes the tree | `:1237` |
| 4 | a refused merge refreshes nothing | `:1269` |
| 4 | **an already-merged replay refreshes the tree** | **none — finding 2** |
| 4 | `no staging head` branch | none — finding 6 (low) |
| 5 | plan row opens, key, owner, deadline, text | `test_obligations.py:510` |
| 5 | plan push settles | `:532` |
| 5 | split decision settles (rule) | `:546` |
| 5 | plan present / no PO session | `:560`, `:571` |
| 5 | sweep reads the tree absent / present / fault | `test_sweep_obligations_usecase.py:618`, `:640`, `:654` |
| 5 | **the newest PO session opens the row** | **none — finding 4** |
| 5 | **a push or decision before that session does not settle** | **none — finding 4** |
| 5 | **the sweep loads `decisions` when no item waits** | **none — finding 3** |
| 5 | `plan:` state and settle text in an escalation | none — finding 7 (low) |
| 6 | registry mark after the ack settles | `test_obligations.py:582` |
| 6 | registry mark before the ack keeps the item open | `test_obligations.py:605` |

## Findings

### The park never fires in production if `DispatchHeld` decays to plain `FactoryError`

- **Severity:** high.
- **Changed surface:** `modules/delivery/usecases/dispatch_story_usecase.py:192` `raise DispatchHeld(`.
  The class carries the same `CF602` as its base, so only the type separates "another Story's Dev holds
  the Lab" from every other refusal.
- **Impacted consumer:** `modules/delivery/commands/handlers/dispatch_story_handler.py:32`
  `except DispatchHeld as held:` answers `DispatchPresenter(..., refused=...)`; without it the generic
  branch at `:39` answers `None`, and `modules/story/usecases/set_run_state_usecase.py:214`
  `refused = getattr(answer, "refused", None)` stays falsy. No park, no DM notice.
- **Existing test evidence:** `test_dispatch_story_usecase.py:834-836` is the one test with another
  Story's live Dev (`story_id="4-9"`), and it asserts only
  `raised.value.error_code is ErrorCode.SESSION_RUNNING`; the base class satisfies it.
  `test_dispatch_story_handler.py:72` builds `DispatchHeld(...)` by hand, so it never sees what the use
  case raises. `test_set_run_state_usecase.py:448` uses `AnsweringBus(DispatchPresenter(..., refused=...))`,
  bypassing both the use case and the handler.
- **Missing verification:** the exception type of the Lab-held branch, and one path through the real
  use case, the real handler and `SetRunStateUseCase`.
- **Demonstration:** mutant 6 reverts the raise to `FactoryError`; all 175 tests in
  `test_dispatch_story_usecase.py`, `test_dispatch_story_handler.py` and
  `test_set_run_state_usecase.py` pass. The J3 scenario then waits `claim_wait_min` (10 min) and the DM
  gets no holder name — the exact failure this Story closes.
- **Disposition:** `patch`. Change `test_dispatch_story_usecase.py:834` to
  `pytest.raises(DispatchHeld)` and keep `:989`/`:1006` on `FactoryError`, then add one test that wires
  `DispatchStoryUseCase` → `DispatchStoryHandler` → `SetRunStateUseCase` on a bus with a live other-Story
  Dev and asserts the `parked` record plus the DM notice.

### The already-merged replay does not refresh the plan tree, and no test says it must

- **Severity:** medium.
- **Changed surface:** `modules/delivery/usecases/execute_request_usecase.py:880`
  `self._refresh_plan_tree()` in the `state.merged_at is not None` branch.
- **Impacted consumer:** the next claim reads the plan through the gate's `merge` tree; the branch exists
  so a crash between the squash merge and the refresh heals on the retry (`plan-9-21.md` task 7).
- **Existing test evidence:** `test_should_refresh_the_plan_tree_when_a_plan_pr_merges`
  (`test_execute_request_usecase.py:1237-1266`) covers `_after_plan_merge` only. The replay test at
  `:1798` asserts `blueprint:drift` only. No test checks `gate/merge` after a replay.
- **Missing verification:** after a replayed already-merged Plan PR, the merged spec is readable at
  `gate/merge`.
- **Demonstration:** mutant 7 removes the call at `:880`; 27 replay/merged tests pass. A crash between
  merge and refresh then leaves the tree stale, and the first claim answers `CF411` — AC 4's second half.
- **Disposition:** `patch`. Extend the test at `:1798` (or add one) to register `SyncStagingHandler` and
  assert `world.git.file_at(world.gate / "merge", "HEAD", QUICK_SPEC)` after a replayed merge.

### The sweep's always-read `decisions` log has no test, so the split-decision settle can go dark

- **Severity:** medium.
- **Changed surface:** `shared/files/repositories/obligation_logs.py:22`
  `FACTORY_LOGS = ("pushes", "escalations", "obligations", "decisions")`.
- **Impacted consumer:** `obligations.py:503-520` `_plan_settled`, reached by the sweep at
  `sweep_obligations_usecase.py:101`. If `decisions` is read only when an acked item waits
  (`_needs_outcomes`, `:55-72`), the split settle is invisible on a normal loop.
- **Existing test evidence:** the only split test is
  `test_should_settle_the_plan_row_when_a_split_decision_is_recorded`
  (`test_obligations.py:546-557`), which passes `decisions.jsonl` straight into `open_obligations` and
  never calls `read_obligation_logs`. No `test_obligation_logs.py` exists; `read_obligation_logs` has
  two callers (`sweep_obligations_usecase.py:94`, `check_turn_outcome_usecase.py:134`).
- **Missing verification:** a sweep test that seeds `decisions.jsonl` with a `split` after the PO start,
  no acked item, and asserts no `plan:` row and no ring.
- **Demonstration:** mutant 5 moves `decisions` back to `OUTCOME_LOGS`; 91 tests pass. The PO is then
  rung every loop for a plan that was split — a false ring (AC 5).
- **Disposition:** `patch`. Add `test_should_settle_the_plan_row_when_the_sweep_reads_a_split_decision`
  to `test_sweep_obligations_usecase.py`, or add a `read_obligation_logs` test that asserts the four
  `FACTORY_LOGS` load when no item is acked.

### The plan row's start window has no negative case

- **Severity:** medium. Two lines, one missing guard.
- **Changed surface:** `shared/domain/rules/obligations.py:484`
  `opened_at, opened = max(starts, key=lambda pair: pair[0])`, and `:509`/`:514`
  `if at is not None and at >= since:`.
- **Impacted consumer:** `_plan_rows` at `:471`; the row opens at the PO's newest `session.started` and
  must ignore a push or decision from an earlier start.
- **Existing test evidence:** every plan test seeds exactly one PO session
  (`test_obligations.py:512,535,549,562`), and every settle test seeds a push/decision *after* that
  start (`:536`, `:550`). The sweep plan tests (`test_sweep_obligations_usecase.py:618-666`) seed one
  session and no push.
- **Missing verification:** one test with two PO sessions where the older one must not be the anchor;
  one test with a `plan/` push (or a `split` decision) before the newest session that must not settle.
- **Demonstration:** mutant 8 turns `max` into `min` and drops `at >= since`; 65 tests pass. After a PO
  restart the anchor is the first-ever session, so the deadline is already past (instant ring) and an
  old Plan push suppresses the row forever (no ring). AC 5 fails after a restart in both directions.
- **Disposition:** `patch`. Add
  `test_should_open_the_plan_row_at_the_newest_po_session_when_an_older_one_pushed_a_plan` to
  `test_obligations.py`, asserting the row opens and `opened_at` is the newer session.

### The runner's sweep construction is not exercised

- **Severity:** medium.
- **Changed surface:** `apps/runner_app.py:661-672` passes `outside.git, home.gate, repo.slug` where a
  single `refusals` argument stood before, in a positional constructor.
- **Impacted consumer:** the `clocks.sweep-obligations` loop entry registered at
  `runner_app.py` (asserted by name only in `test_runner_app.py:450,568`).
- **Existing test evidence:** `test_runner_app.py` asserts timer entry names and the start path; it never
  invokes the sweep entry. `grep "SweepObligationsUseCase("` finds one test construction
  (`test_sweep_obligations_usecase.py:317`) and the runner. No test calls the registered sweep.
- **Missing verification:** one runner test that runs the `clocks.sweep-obligations` entry once and
  asserts it does not raise (a swapped `git`/`gate` answers `AttributeError` at `_plan_present`,
  `sweep_obligations_usecase.py:127`).
- **Demonstration:** a swap of two positional arguments cannot be caught by any current test; the sweep
  then fails on every loop with no test red.
- **Disposition:** `patch`. In `test_runner_app.py`, call the registered sweep entry once against the
  fake outside and assert the answer.

### The `no staging head` answer is untested

- **Severity:** low.
- **Changed surface:** `modules/delivery/usecases/execute_request_usecase.py:432`
  `staging_short = staging[:GRADE_SHORT_SHA] if staging is not None else "no staging head"`.
- **Impacted consumer:** the DM's `sync-staging` answer.
- **Existing test evidence:** `test_execute_request_usecase.py:6589` seeds both refs; the replay test at
  `:6584-6586` uses `startswith("main at ")`.
- **Missing verification:** an answer when `refs/remotes/staging` is absent.
- **Demonstration:** the `else` branch can return any text and no test notices. The visible answer would
  name a wrong head, but only in a state the tests never create.
- **Disposition:** `defer` — the branch is defensive; the schema and the sync handler normally create
  `staging`. Add it if a gate without `origin/staging` becomes reachable.

### The `plan:` row's escalation wording is untested

- **Severity:** low.
- **Changed surface:** `modules/clocks/usecases/sweep_obligations_usecase.py:272-273`
  (`_row_state` answers `"plan"`) and `:49` (`SETTLES["plan"]`).
- **Existing test evidence:** `test_should_open_the_plan_row_when_the_staging_tree_holds_no_plan`
  (`:618-637`) asserts owner, action and item kind; no plan test asserts the ring summary, health
  detail or escalation question.
- **Missing verification:** the text `open the Plan PR for the next unit` in a plan-row ring or
  escalation.
- **Demonstration:** removing the `plan` entry leaves `SETTLES.get(state, "record an outcome")`; no test
  fails, and the PO is asked a vague question.
- **Disposition:** `defer` — AC 5 asks that the row rings, which it does; the wording is a design row
  (`obligations.md:26`).

## Not reported

- `_park_refused_claim` fault paths (`set_run_state_usecase.py:226-231`, `:233-237`, `:252`) and the
  duplicate-item guard at `:264`: no path is reachable in the current tests, and the record-first
  ordering means a fault loses only the notice. The plan's keying is pinned by
  `test_set_run_state_usecase.py:464,466`, so the mutant on the key is caught.
- `DispatchHeld` keeps `CF602` and no new code. Verified: the subclass is caught before
  `(FactoryError, OSError)` at `dispatch_story_handler.py:32,39`.
- No missing-adoption gap in `check_turn_outcome_usecase.py:136`: the `plan_present=True` default keeps
  `git` out of the hook, and no test needs that path to change.
