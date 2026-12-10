# Story 9.21 blind hunter review, round 2

Range: `27155907...0d48ca79` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`.
Read at `0d48ca79` in an own worktree under `$TMPDIR/celestia-review-blind-9-21-r2/repo`.
Lens: are the A1–A11 fixes right? An old finding is repeated only where its fix is wrong.

Method: read the round-2 diff, the triage, the spec, the ACs (`epics.md:2712-2739`), the design
(`obligations.md:20,26,85`), and the changed code. Probes ran in `$TMPDIR/celestia-review-blind-9-21-r2/`
against the worktree. Targeted tests: `330 passed` (the 7 changed test files). The report's full gate
numbers (`7250 passed`) were not rerun. No VM, no `tests/uat/`, no planning edit, nothing left running.

## Findings

### Medium

#### M1. A failed park notice leaves the run parked and the Delivery Manager never rung (A4 is incomplete)

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:261-265`

```python
        try:
            written = self._records.append(log, item)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the park notice was not written: %s", story_id, error)
            return
```

The park move is written before this call (`:243`). The same shape is in the reconcile path
(`runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:175-179`). When the notice
append fails, the run is already `parked`, so `ReconcileRunsUseCase:103` skips it on every later loop:

```python
            if run.state not in DISPATCHED_STATES or run.lab_id is None:
                continue
```

Probe with a store that refuses the `inbox.jsonl` append: `states: ['claimed', 'parked']`,
`dm items: []`. AC 2's ring is lost. The fallback is the `run:<story>:parked:<record id>` row, whose
ring comes after `parked_wait_min` (30 min) and names "move the run on", not the holder.

Fix: write the notice before the park move, keyed by the claim, so a later reconcile parks and the
second `_ring_park` finds the item; or have the sweep write a missing
`runner:park-item:<story>:<claim>` for a parked run. Add a notice-append failure test for both paths.

#### M2. The `plan:` anchor is the oldest PO session in the whole log, not the current Factory start (A1)

`runtime/celestia/shared/domain/rules/obligations.py:485`

```python
    opened_at, opened = min(starts, key=lambda pair: pair[0])
```

`read_obligation_logs` reads every live log and its archives (`obligation_logs.py:49`,
`jsonl_record_repository.py:110-121`), so `starts` holds every PO start ever written for the repo.
`_plan_settled(records_by_log, opened_at)` then treats a `plan/` push from an earlier court as settling
the current court.

Probe: previous PO start at T-2 d, `plan/epic-1` push at T-1 d, current PO start at T-20 min,
`plan_present=False`. `open_obligations(...)` returns `()`, although AC 5 gives the row a 15 min deadline
and asks it to ring. The same design file uses "Factory start" for each start (`obligations.md:85`,
`session_restart_cap`); the current start is the one AC 5 names.

Fix: anchor at the current Factory start, not the first PO start ever. `grade.readiness` with
`trigger: start` is written at each `celestia start` (`start_factory_usecase.py:161`) to
`grades/readiness.jsonl`; add it to `FACTORY_LOGS` and use that instant for `opened_at` and `since`.
The deadline still must not move on a PO resume.

#### M3. The fixed `plan:<repo>` key carries old rings and health into a re-opened row (H1 bullet 3, A1 incomplete)

`runtime/celestia/shared/domain/rules/obligations.py:490`

```python
            f"plan:{repo}",
```

`obligations.py:112-120`

```python
        done = tuple(done_actions.get(row.key, ()))
        rings = [record for record in done if record.fields.get("action") == RERING]
```

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:219-233`

```python
        health_keys = {
            record.fields.get("obligation")
            ...
        }
        ...
            self._health.add(f"{OBLIGATION_KEY}{row.key}", self._health_detail(row, names), now)
```

A `plan:` row that settles (a `plan/` push) and re-opens later reuses this key. Old `rering` records
count against `rering_cap`, so the new opening writes only a health record and no ring; old health
records are re-added before the new deadline. Probe: a row opened now, with two old `rering` records and
one old `health` record under `plan:r`, gives `overdue_actions(...) == ()`. AC 5's ring never happens.

Fix: count `done_actions` and `health_keys` only from records at or after `row.opened_at` (the run rows
use the opening record id in the key; keeping the design key `plan:<repo>` and filtering by time needs
no design change).

### Low

#### L1. The resume comment contradicts the code

`runtime/celestia/modules/sessions/models/requests/register_session_start_request.py:9`

```python
# A new or resumed process starts a new turn, so its registry entry holds no last-stop or outcome.
```

Line 11 and the A3 fix keep the outcome on a resume. Fix: "A startup starts a new turn and clears the
outcome; a resume starts a new turn and keeps it."

## A1–A11 as checked

| Row | Result | Evidence |
| --- | --- | --- |
| A1 | **Partial** | `min` fixes a PO restart (probe: deadline stays at the first start). M2 and M3 remain. |
| A2 | **Pass** on the refused path | `reconcile_runs_usecase.py:122-125` parks and rings; test writes one park and one notice. M1 is the notice-failure edge of the same write. |
| A3 | **Pass** | `SOURCES` keeps the mark on `resume` (`register_session_start_usecase.py:57-105`); the handler carries it (`launch_session_handler.py:403`); `/clear` still clears. Tests cover resume. |
| A4 | **Partial** | The move append is guarded and leaves the claim claimed; the notice append is guarded but not recoverable (M1). |
| A5 | **Pass** | `test_read_build_result_usecase.py:2106-2107` pins the reason and no `*`. |
| A6 | **Pass** | `test_should_write_one_park_when_the_same_claim_is_dispatched_again` calls `_dispatch` twice. |
| A7 | **Pass** | `_refresh_plan_tree` logs; the refused-refresh and claim-after-merge tests pass. |
| A8 | **Pass** | `PLAN_SUBJECTS` (`split`, `new-epic`) and the canonical `DECISION`/`DECISIONS_LOG`; both subjects tested. |
| A9 | **Pass** | The fixture uses a real deadline. |
| A10 | **Pass** | The test asserts `DispatchHeld`; `FactoryError` would fail it. |
| A11 | **Pass** | Replay refresh, runner sweep entry and the settle text are pinned. |

## Verdict

**FAIL.** 0 high, 3 medium, 1 low. The primary A1–A4 fixes work on their named paths, but AC 2 still
loses its ring on a park-notice fault (M1), and AC 5 still misses a later Factory start (M2) and a
re-opened row (M3).
