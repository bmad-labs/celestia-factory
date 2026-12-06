# Builder report — Story 9.20, UAT fixes

Branch: `feat/epic-9-reliability`. Base: `2b58c532` (product `e8c23172`, docs `43aa1e63`). Fix
commit: `78671b3044f046fdaea411d0e5d7d99e1dc3573e`.

UAT run: `tests/uat/run/2026-12-07-01/`. The case and the fixture were not touched.

## Per-defect state

| Defect | State | Test | Files |
| --- | --- | --- | --- |
| D1 — wrong record kind | Fixed | `test_sweep_obligations_usecase.py::test_should_write_one_obligation_overdue_record_when_the_real_store_checks_the_kind` | `obligation.py`, `obligations.py`, `sweep_obligations_usecase.py`, `P_OBLIGATION_OVERDUE.schema.json` |
| D2 — readiness id collision | Fixed | `test_grade_readiness_usecase.py::test_should_write_two_grades_when_a_check_flips_at_the_same_sha`; `...::test_should_use_the_same_request_id_when_the_same_sha_is_graded_at_start_twice` | `grade_readiness_usecase.py`, `test_grade_readiness_usecase.py` |
| D3 — ring omits the Story | Already fixed at `e8c23172`; guard added | `test_sweep_obligations_usecase.py::test_should_name_todo_cli_4_once_in_the_dm_ring_when_the_validating_row_has_no_summary` | `sweep_obligations_usecase.py` (unchanged this patch), test |

## What each fix does

- **D1.** `OBLIGATION_OVERDUE` stays the health check name (`obligation-overdue`). A new
  `OBLIGATION_RECORD = "obligation.overdue"` in `shared/domain/entities/obligation.py` is the record
  kind. The write, `_maintain_health` and `_done_actions` use `OBLIGATION_RECORD`; the
  `obligation-overdue` `Problem` keeps the health name. The new test writes through the real
  `JsonlRecordRepository` in a temp root and asserts one `obligation.overdue` line with
  `action: rering`, `attempt: 1`.
  The real store exposed a second barrier the fake hid: `P_OBLIGATION_OVERDUE.schema.json` set a
  payload-level `additionalProperties: false`, which under `allOf` cannot see the envelope and
  rejected `id`/`time`/`agent`/`kind`/`request_id`. The payload close is removed in the design
  source and the shipped copy; the record schema's own `unevaluatedProperties: false` still rejects
  an unknown field (checked directly). This also clears the two `obligation.overdue` example
  failures in `validate_json.py`.
- **D2.** `_request_id` is `runner:readiness:<trigger>:<sha12>:<sha256(fields)[:12]>`, so the same
  content is idempotent and a changed check writes a new row. The merge latch no longer looks up one
  content id: `_graded` reads the records whose id is the old exact latch or starts with the latch
  prefix, `_earlier` picks the newest settled one, and `_forced` reads the `:forced` suffix. The
  two-grade test flips `ci-green` at the same SHA and asserts two rows; a third call with the same
  content leaves two.
- **D3.** `_ring_summary` at `e8c23172` already reads `Overdue for <owner>: <summary if non-blank
  else settles> for <story>`, with no trailing `; decide the next step`. The UAT ring evidence was
  written by a deployed runtime older than that commit. This patch adds the exact `todo-cli.4`
  guard: the text names `todo-cli.4` once, the ask once. No product change was needed for D3.

## Mutants

Each mutant ran in an exported working-tree copy at
`/private/var/folders/.../cf-mutants-920-uat`, then the copy was removed.

| Defect | Mutant | Red test |
| --- | --- | --- |
| D1 | Write the health name as the kind (`obligation-overdue`) | `test_should_write_one_obligation_overdue_record_when_the_real_store_checks_the_kind` — `obligation-overdue is not a known record kind`, no line |
| D2 | `_request_id` back to the SHA-only latch | `test_should_write_two_grades_when_a_check_flips_at_the_same_sha` — `CF104` request-id reuse on the flipped check |
| D3 | Drop the ` for <story>` suffix from the ring | `test_should_name_todo_cli_4_once_in_the_dm_ring_when_the_validating_row_has_no_summary` — no `todo-cli.4` |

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
6845 passed in 399.55s (0:06:39)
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

`check_records_negative.py` reports `negative cases 492, wrongly accepted 0`. `validate_json.py`
now reports `BAD 4` on `02-factory-records` (the four `turn.ended` lines; the two
`obligation.overdue` lines are gone), `BAD 0` on `03-ingress-api`, `BAD 1` on
`05-claude-code-integration`, `BAD 0` on `06-data-modeling`.

## Files

Product: `shared/domain/entities/obligation.py`, `shared/domain/rules/obligations.py`,
`modules/clocks/usecases/sweep_obligations_usecase.py`,
`modules/delivery/usecases/grade_readiness_usecase.py`.

Schema: `designs/02-factory-records/P_OBLIGATION_OVERDUE.schema.json` and its shipped copy under
`runtime/celestia/shared/files/repositories/schemas/02-factory-records/` (identical, as
`test_schemas.py` requires).

Tests: `modules/clocks/usecases/test_sweep_obligations_usecase.py`,
`modules/clocks/usecases/test_run_health_digest_usecase.py`,
`modules/delivery/usecases/test_grade_readiness_usecase.py`.

## Hygiene

- `tests/uat/testcases/TC-9.20-01-*.md` and `tests/uat/run/2026-12-07-01/fixture/` were not touched.
- The UAT evidence under `tests/uat/run/2026-12-07-01/evidence/` is the verifier's and is not
  committed here.
- The pre-existing dirty submodule pointers under `tests/uat/run/2026-11-10-01/` are untouched.
- No merge, push or `Co-Authored-By` trailer.

## Follow-up — `turn.ended` payload close

Commit: `e3e5c2b3bbfd6f724a556f251496b5329ff162c0`.

The same defect as D1 existed in `P_TURN_ENDED.schema.json`: a payload-level
`additionalProperties: false` cannot see the record envelope under the record schema's `allOf`.
The store could not write a `turn.ended` record. The close is removed from the design source
`designs/02-factory-records/P_TURN_ENDED.schema.json` and the file is copied byte for byte to
`runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_TURN_ENDED.schema.json`.
The record schema's own `unevaluatedProperties: false` still closes the record: a valid
`turn.ended` validates, and an unknown field is rejected (`Unevaluated properties are not allowed
('extra' ...)`). No other design file changed.

This edit is applied now because the store cannot write `turn.ended` without it, and is recorded as
pending the User's approval of the design correction.

- `validate_json.py 02-factory-records .`: `BAD 0` (was `BAD 6`; the two `obligation.overdue`
  lines went with the D1 fix and the four `turn.ended` lines go with this one).
- `check_records_negative.py`: `negative cases 492, wrongly accepted 0`.
- Gates: ruff format `1159 files already formatted`; ruff check `All checks passed!`; pytest
  `6845 passed in 395.42s`; installer `37 passed`.
- UAT case, fixture, evidence and submodule pointers untouched.
