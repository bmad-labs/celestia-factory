# Builder fix report — Story 9.20, round 3

Branch: `feat/epic-9-reliability`. Base: `7eba9369` (docs head `189b888e`). Fix commit:
`e4f0d245b96b13b87d1eac0b2b1f48b8cc1a2b5d`.

Triage: `triage-9-20-r3.md`, R3-1 to R3-8. Reports read: `review-blind-hunter-r3-s9-20.md`,
`review-edge-cases-r3-s9-20.md`, `review-verification-gap-r3-s9-20.md`, `report-verify-9-20.md`.
Accepted and deferred rows from rounds 1 and 2 were not reopened.

UAT is not run. The verifier owns `TC-9.20-01`.

## Per-row state

| Row | State | Test or evidence | Files |
| --- | --- | --- | --- |
| R3-1 | Fixed | `test_run_health_digest_usecase.py::test_should_write_the_operations_director_item_when_the_delivery_manager_inbox_is_unreadable`; mutant red | `run_health_digest_usecase.py` |
| R3-2 | Fixed | `test_sweep_obligations_usecase.py::test_should_ask_the_dm_to_decide_the_next_step_when_a_validating_row_waits_after_its_results`; `..._validator_to_record_the_result_when_a_validating_row_has_none`; mutant red | `sweep_obligations_usecase.py` |
| R3-3 | Fixed | `test_sweep_obligations_usecase.py::test_should_ask_the_owner_to_read_and_ack_a_notice_when_a_notice_item_is_overdue` | `sweep_obligations_usecase.py`, `obligation.py`, `obligations.py` |
| R3-4 | Fixed | `test_sweep_obligations_usecase.py::test_should_word_the_ring_for_a_run_row_when_it_has_no_summary`; `..._for_an_item_row_when_it_has_a_summary` | `sweep_obligations_usecase.py` |
| R3-5 | Fixed | `test_sweep_obligations_usecase.py::test_should_write_one_overdue_record_when_two_loops_read_the_same_ledger`; mutant red | `test_sweep_obligations_usecase.py` |
| R3-6 | Accepted, no code | See the note below | — |
| R3-7 | No change | See the note below | — |
| R3-8 | Done by the leader | `tests/uat/run/2026-12-07-01/fixture/factory-plan.yaml`: `.5` and `.6` have `depends_on: []`; not touched here | fixture (uncommitted) |

## What each fix does

- **R3-1.** Only the Operations Director inbox fault suppresses the OD route. The Delivery Manager
  fault returns `(None, True)`, so the DM-owned obligation still becomes an OD item. `_write` now
  continues after a refused item write, so an OD item is appended even when the DM append fails, and
  the digest still lands. The new test breaks both the DM inbox read and its append, and asserts one
  OD item, its wake, the digest, and no DM append. The pre-existing rule (no digest when every item
  was refused) is kept for the all-DM-only case.
- **R3-2.** `_settles` is owner-aware for `validating`: the DM gets "decide the next step after the
  holdout results"; the Lab Validator gets "record the holdout result". The other states keep their
  verb. Both exact questions are tested.
- **R3-3.** `Obligation` carries `item_kind` from the item record. A `notice` or `health` item says
  "read and ack the notice"; a work item keeps "record an outcome for the item". The notice test uses
  a `runner:help-escalation:` item.
- **R3-4.** The ring reads `Overdue for <owner>: <summary or settles>; decide the next step`. A long
  summary is cut so the ask still fits in the 200-character cap, which keeps the R2-8 test green.
  Exact text is tested for a run row and a summary row.
- **R3-5.** `OverlappingRecords` serves one `obligations.jsonl` view to two loops that start in the
  same tick and folds no repeat on `append`, so `find_by_request_id` in `_write_overdue` is the only
  barrier. The test asserts one inbox append and one marker append after two loops; removing the
  `_write_overdue` guard turns it red. The one-loop ring-guard wake assertion stays.

## Accepted and no-change rows

- **R3-6 (accepted limit).** On an Operations Director inbox fault the DM item carries the obligation
  problem and references the digest, so `_held` treats the digest as held until that DM item is
  acked. With a stalled DM the OD gets nothing after the fault until the Escalation. The triage chose
  the DM item so the DM still learns of the problem; this is recorded, not changed.
- **R3-7 (no change).** `SETTLES` in the sweep and `SETTLED_BY` in `obligations.py` still encode the
  same knowledge in different words. M2's drift is fixed by the owner-aware phrase, but the two
  tables stay in this patch to avoid a refactor at the close. The next Story should unify them with
  an owner input.

## Mutants

Each mutant ran in an exported working-tree copy at
`/private/var/folders/.../cf-mutants-920`, then the copy was removed.

| Row | Mutant | Red test |
| --- | --- | --- |
| R3-1 | DM fault returns `(None, False)` again | `test_should_write_the_operations_director_item_when_the_delivery_manager_inbox_is_unreadable` — no OD item |
| R3-2 | One state-only `validating` phrase | both validating question tests — `record the holdout result and move the run on` |
| R3-5 | Remove the `find_by_request_id` guard in `_write_overdue` | `test_should_write_one_overdue_record_when_two_loops_read_the_same_ledger` — two marker appends |

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`

```text
1159 files already formatted
```

2. `uv run --no-project --with ruff==0.17.3 ruff check`

```text
All checks passed!
```

3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`

```text
6838 passed in 400.72s (0:06:40)
```

4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
pass 37
fail 0
```

## Design renders and checks

```text
python3 tools/render_records.py
rendered 44

uv run --no-project tools/render_record_catalog.py
rendered 25 record names into runtime/celestia/shared/domain/rules/record_catalog.py

python3 tools/render_api.py
rendered 49 methods (34 agent commands)
```

The renders changed no tracked file. `check_records_negative.py` reports
`negative cases 492, wrongly accepted 0`. `validate_json.py` prints the same pre-existing failures
as the base: `02-factory-records` `BAD 6` (`turn.ended.examples.json` four lines, the two wiki
examples), `03-ingress-api` `BAD 0`, `05-claude-code-integration` `BAD 1` (`hook-io.examples.json`),
`06-data-modeling` `BAD 0`. No design file was edited.

## Files

Product: `shared/domain/entities/obligation.py`, `shared/domain/rules/obligations.py`,
`modules/clocks/usecases/sweep_obligations_usecase.py`,
`modules/clocks/usecases/run_health_digest_usecase.py`.

Tests: `modules/clocks/usecases/test_sweep_obligations_usecase.py`,
`modules/clocks/usecases/test_run_health_digest_usecase.py`.

Docs: the Story spec `## Verification`, this report.

## Hygiene

- `tests/uat/testcases/TC-9.20-01-*.md` was not touched.
- `tests/uat/run/2026-12-07-01/fixture/factory-plan.yaml` is the leader's R3-8 fix and stays
  uncommitted here.
- `report-verify-9-20.md` is the verifier's parallel update and is not committed here.
- The pre-existing dirty submodule pointers under `tests/uat/run/2026-11-10-01/` are untouched.
- No merge, push or `Co-Authored-By` trailer.
