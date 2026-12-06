# Verifier report — Story 9.20

Final round. Branch `feat/epic-9-reliability`. Base `42232b30`; round-1 head `c92b45d7`; round-2 fix
`7eba93697ce603c9d370b952f19111e65b0e4d28`; docs head `189b888e493c875f90da83c83161b3d43ab09ee7`.

Triage `triage-9-20-r2.md`, builder fix report `report-builder-9-20-fix2.md`.

No product code, design file or Story spec was edited by this verifier. The two dirty submodule pointers
under `tests/uat/run/2026-11-10-01/` were already there.

## 1. Gates

Run once from the repository root at `189b888e`.

### 1. `uv run --no-project --with ruff==0.17.3 ruff format --check`

```text
1159 files already formatted
EXIT:0
```

### 2. `uv run --no-project --with ruff==0.17.3 ruff check`

```text
All checks passed!
EXIT:0
```

### 3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`

```text
6831 passed in 398.50s (0:06:38)
EXIT:0
```

### 4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
pass 37
fail 0
```

Counts match the builder (`1159` / `6831` / `37`). Test count rose from `6823` at `e1ea50a4` by 8.

## 2. Triage rows R2-1 … R2-18

| Row | State | Evidence at head | Verdict |
| --- | --- | --- | --- |
| R2-1 | Fixed | `push_own_branch_usecase.py:56` reads `ref_sha(worktree, "HEAD")`. Test `test_push_own_branch_usecase.py:336` (`..._head_commit_when_head_differs_from_the_branch_ref`) keeps HEAD `other` and branch ref `c9`, asserts `("other", "other")`. | Pass; mutant red |
| R2-2 | Fixed | `obligations.py:190-192` keeps only the two prefix checks. Test `test_obligations.py:699` opens one row for `runner:help-escalation:rec-1`; `test_should_open_no_row_for_a_runner_reminder_item` still proves the ring/digest prefix skip. | Pass; mutant red |
| R2-3 | Fixed | `SETTLES` map (`sweep_obligations_usecase.py:47-55`) gives verb phrases; exact-question tests at `test_sweep_obligations_usecase.py:784` (building, "get a build result at the pushed sha") and `:820` (item, "record an outcome for the item"), both naming `Albedo`/`Domain Keeper`. | Pass |
| R2-4 | Fixed | `obligations.py:403-425`: missing state log → one warning, no row; no move → one warning, no row; result check before the state gate; no fallback owner. Tests `test_obligations.py:615` (missing log) and `:628` (result-only log) assert no row and the warning. | Pass; see mutant note |
| R2-5 | Fixed | `_moment` (`obligations.py:564-572`) coerces a naive legacy line to UTC with the why comment. `StrictClock` test `test_sweep_obligations_usecase.py:695` asserts the naive row is ringed; removing the coercion raises in the clock and reddens it. | Pass |
| R2-6 | Fixed | `request_key` (`health_digest.py:457-471`) hashes key and suffix to 32 hex, asserts `len <= 128`. Test `test_health_digest.py:808` uses a 200-char key and suffix and asserts `<= 128`. | Pass |
| R2-7 | Fixed | Test `test_run_health_digest_usecase.py:1455` breaks the OD inbox: one DM item, no OD append; the next good pass after the ack writes one OD item. | Pass |
| R2-8 | Fixed | `_ring_summary` is owner-first ("Overdue for <owner>: decide the next step. <summary>"). Test `test_sweep_obligations_usecase.py:852` with a 200-char summary asserts the owner and "decide the next step" survive. | Pass |
| R2-9 | Fixed | `obligation.py` has no `ref` field; the ring reads `summary`. | Pass |
| R2-10 | Fixed | `execute` reads `self._registry.sessions()` once into a name map (`sweep_obligations_usecase.py:99-103`). Test `:872` asserts one registry read. | Pass |
| R2-11 | Fixed | Test `test_sweep_obligations_usecase.py:406` keeps the seeded ring item, asserts no item append, one `obligation.overdue` append and exactly one wake. Mutant red (section 3). | Pass; mutant red |
| R2-12 | Fixed | Test `:740` asserts the first claimed deadline `2026-12-06T02:51:00Z` and one deadline across escalation. | Pass |
| R2-13 | Fixed | Test `:643` asserts `bus.commands[0].request_id == bus.commands[1].request_id`. | Pass |
| R2-14 | Fixed | Folded into R2-5; comment at `obligations.py:571`. | Pass |
| R2-15 | No change | `test_obligations.py:644` still proves the `story_id` filter; its name stays true with no fallback row. | Pass |
| R2-16 | Deferred | `deferred-work.md:555-556` records the obligation-problem lifetime with the design blocker. Leader-accepted deferral. | Disposed |
| R2-17 | Accepted | `done` spec on a `claimed` run counts as a refusal; the third refusal rings the DM. Reason in `report-builder-9-20-fix2.md:36-39`. | Disposed |
| R2-18 | Accepted | Same-millisecond ack and outcome settle; `>=` is the safe reading. Reason in `report-builder-9-20-fix2.md:40-42`. | Disposed |

No high or medium product finding is open. R2-16 is deferred with a named design blocker; R2-17 and R2-18
are accepted with reasons.

## 3. Falsification

Copy `/tmp/verify-9-20-r3` at `189b888e`, removed after the probes. No mutant is in the builder tree.

### R2-1 — read the branch ref again

```text
FAILED runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py::test_should_record_the_head_commit_when_head_differs_from_the_branch_ref
AssertionError (got "c9", expected "other")
```

### R2-2 — re-add the broad notice skip

```text
FAILED runtime/celestia/shared/domain/rules/test_obligations.py::test_should_open_a_row_for_a_runner_help_escalation_notice
ValueError: not enough values to unpack (expected 1, got 0)
```

### R2-4 — move the result check after the state gate

Both result tests stay green (`2 passed`). The reorder is behaviourally equivalent at this head: the
result-only log is already stopped by the no-move skip, and a claimed/building move reaches the result check
either way. The false-pass risk is still covered by the builder's mutant, reproduced here: opening a fallback
row when the state log holds no move reddens the result-only test.

```text
FAILED ...::test_should_open_no_building_row_when_the_state_log_holds_a_result_but_no_move
AssertionError: rows == ()
```

### R2-11 — remove the guard before the item append

```text
FAILED runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_write_nothing_twice_when_the_loop_replays
WARNING ... agents/delivery-manager/inbox.jsonl: request id reused
```

## 4. AC tests

All 23 tests named by the spec's AC-to-test table are present at `189b888e` and collect:

```text
collected 23 / 23
```

## 5. Design checks

Run from
`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/`.

`validate_json.py 02-factory-records .` keeps the same six pre-existing failures and `BAD 6`; `branch.pushed`
still passes. `check_records_negative.py` reports `negative cases 492, wrongly accepted 0`.

The only design change since `c92b45d7` is still R1-16, in three files: `_catalog.json`,
`branch.pushed.md`, `README.md`. No planning artifact changed at `7eba9369` or `189b888e`. The two shipped
`branch.pushed` schemas are byte-identical to the design copies; the catalog holds 44 kinds.

## 6. UAT

Case `tests/uat/testcases/TC-9.20-01-every-obligation-has-an-owner-and-a-deadline.md` at `189b888e` is
ready: scenario 1 copies the DM ring notice to evidence and asserts its text; scenario 3 owns `$STORY3`;
scenario 4 creates its own item and states the seeded and live paths; preconditions name three Stories; all
six shell blocks pass `bash -n` and `zsh -n`.

**Fixture gap — the run is not ready.** `tests/uat/run/2026-12-07-01/fixture/factory-plan.yaml` seeds
`todo-cli.4` with `depends_on: []`, `todo-cli.5` with `["todo-cli.4"]`, and `todo-cli.6` with
`["todo-cli.5"]`. `can_claim.py:85` refuses a Story whose dependency is not `done`. Scenario 1 leaves
`$STORY = todo-cli.4` unmerged (its DM is killed and the row escalates), so `todo-cli.5` and `todo-cli.6`
can never be claimed: scenarios 2 and 3 have no Story.

Missing item: set `depends_on: []` on `todo-cli.5` and `todo-cli.6` in the fixture plan (three independent
small Stories), commit, and let the runner export `STORY=todo-cli.4`, `STORY2=todo-cli.5`,
`STORY3=todo-cli.6`. The rest of the fixture is valid: it deploys `runtime/celestia/` and `VERSION` to
`main` without `__pycache__`, seeds the plan and specs on `staging`, clears gate/work/session state, keeps
`registry/runtime.json`, and starts the court once in the GUI session.

Run folder `tests/uat/run/2026-12-07-01` with `evidence/`; `factory.toml` timeouts `2/2/2/6` as the case
sets them.

## 7. Verdict

**FAIL — one UAT fixture change, no product change.**

- Four gates pass; all 23 AC tests collect; the R2-1, R2-2 and R2-11 mutants redden their named tests, and
  R2-4's acceptance test reddens under the fallback-row mutant (the literal reorder is equivalent).
- No high or medium product finding is open; R2-16 is deferred with a blocker, R2-17/R2-18 accepted.
- Design is unchanged beyond R1-16; the six `validate_json` failures and the 492/0 negative check hold.
- The UAT case is ready, but the committed fixture's dependency chain blocks scenarios 2 and 3. Remove the
  two `depends_on` entries; then the Story is PASS.

Nothing this verifier started is left running; the probe worktree is removed.
