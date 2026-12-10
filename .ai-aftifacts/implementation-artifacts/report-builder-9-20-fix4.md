# Builder fix report — Story 9.20, round 4

Branch: `feat/epic-9-reliability`. Base: `e4f0d245` (docs head `43aa1e63`). Fix commit:
`e8c231721c3f58a71faa0980a3024536a826ba6f`.

Reports read: `review-blind-hunter-r4-s9-20.md`, `review-edge-cases-r4-s9-20.md`,
`review-verification-gap-r4-s9-20.md`. Triage base: `triage-9-20-r3.md`. Earlier accepted and
deferred rows were not reopened.

UAT is not run. The verifier owns `TC-9.20-01`.

## Per-row state

| Row | Source | State | Test or evidence | Files |
| --- | --- | --- | --- | --- |
| R4-1 | BH M1, EC M1 | Fixed | `test_run_health_digest_usecase.py::test_should_keep_a_dependency_key_when_the_delivery_manager_item_is_refused`; mutant red | `run_health_digest_usecase.py` |
| R4-2 | BH M2 | Fixed | `...::test_should_write_no_item_or_digest_when_the_operations_director_item_is_refused`; `...::test_should_write_the_dm_item_without_a_second_od_item_when_the_dm_item_is_refused`; mutant red | `run_health_digest_usecase.py` |
| R4-3 | VG r4 M1, BH L1 | Fixed | `test_sweep_obligations_usecase.py::test_should_name_the_story_once_in_the_dm_ring_when_a_validating_row_has_no_summary`; the run-row and summary-row ring tests; mutant red | `sweep_obligations_usecase.py` |
| R4-4 | BH L2 | Note only | See below | — |

## What each fix does

- **R4-1.** `_write` records the subject of every item that was actually written. The DM item's
  refusal leaves its subjects out; an OD item's success adds only the subject that item carries.
  `_consume` receives only those subjects, so a dependency key whose DM item was refused stays in
  `registry/health.json` and is consumed on the pass that delivers it. A whitespace-only summary is
  handled by R4-3, not here.
- **R4-2.** The OD items are written first. A refused OD item returns before the DM item, before the
  digest and before any consume, so the next pass retries it. A refused DM item after the OD items
  landed still writes the digest and consumes only the delivered subjects; `_held` now treats a DM
  item as holding every problem its digest named and an OD item as holding only the subject it was
  built for, so the missing DM item does not keep an OD subject from being retried, and the retry
  writes the DM item without a second OD item.
- **R4-3.** `_ring_summary` is `Overdue for <owner>: <summary if it has non-blank text else
  settles> for <story>`; the trailing `; decide the next step` is gone. A whitespace-only summary
  falls back to the settling phrase. A run row names its Story; an item row has none and keeps its
  summary. The 200-character cap is the item's own `summary()` cap.
- **R4-4.** The `health` branch of the item phrase is unreachable today: every health item's
  request id starts with `runner:health-item:` or `runner:obligation:`, and `_runner_reminder`
  skips both, so no `item:<id>` row opens for one. The branch is kept for the day a health item
  has another id; it is a note, no code change.

## Mutants

Each mutant ran in an exported working-tree copy at
`/private/var/folders/.../cf-mutants-920-r4`, then the copy was removed.

| Row | Mutant | Red test |
| --- | --- | --- |
| R4-1 | Consume every new problem regardless of which item was written (`_consume(new)`, no delivery gate) | `test_should_keep_a_dependency_key_when_the_delivery_manager_item_is_refused` — the key is gone after the refused DM item |
| R4-2 | An unacked OD item holds every problem of its digest again | `test_should_write_the_dm_item_without_a_second_od_item_when_the_dm_item_is_refused` — the second pass writes no DM item |
| R4-3 | Restore `Overdue for X: decide the next step. <text>` | `test_should_name_the_story_once_in_the_dm_ring_when_a_validating_row_has_no_summary` — no Story, repeated ask |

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
6842 passed in 399.42s (0:06:39)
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
as the base: `02-factory-records` `BAD 6`, `03-ingress-api` `BAD 0`, `05-claude-code-integration`
`BAD 1`, `06-data-modeling` `BAD 0`. No design file was edited.

## Files

Product: `modules/clocks/usecases/sweep_obligations_usecase.py`,
`modules/clocks/usecases/run_health_digest_usecase.py`.

Tests: `modules/clocks/usecases/test_sweep_obligations_usecase.py`,
`modules/clocks/usecases/test_run_health_digest_usecase.py`.

Docs: the Story spec `## Verification`, this report.

## Hygiene

- `tests/uat/testcases/TC-9.20-01-*.md` and the UAT fixture were not touched; the fixture's
  `depends_on: []` fix is the leader's, committed at `43aa1e63`.
- `report-verify-9-20.md` is the verifier's parallel update and is not committed here.
- The three round-4 review reports and `triage-9-20-r3.md` are review input and are not committed
  here.
- The pre-existing dirty submodule pointers under `tests/uat/run/2026-11-10-01/` are untouched.
- No merge, push or `Co-Authored-By` trailer.
