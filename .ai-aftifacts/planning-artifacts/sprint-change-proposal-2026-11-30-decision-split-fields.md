# Sprint Change Proposal — a split Decision Record names its Plan PR and head

- Date: 2026-11-30
- Status: Approved by the User in session on 2026-11-30. Executed.
- Trigger: the deferred item at `implementation-artifacts/deferred-work.md:486-487`, carried by
  `spec-8-2:339` and `spec-8-3:311`. The schema and the merge gate disagree.
- Mode: Single clause
- Scope: Minor (no Epic, Story or acceptance criterion changes)

## 1. Issue Summary

A `split` or `new-epic` Decision Record can be written with `work_unit` alone, yet no merge
can ever use it. `approves_plan` requires `pr`, `sha` and `work_unit` together, so a record
without `pr` and `sha` is schema-valid and approves nothing.

| Statement | Evidence |
| --- | --- |
| The gate matches the three fields together | `shared/domain/rules/decision.py:60-72`; `delivery/usecases/execute_request_usecase.py:1860` (`approves_plan(record, pr, sha, work_unit)`) |
| The schema required `work_unit` alone for `split`/`new-epic` | `02-factory-records/P_DECISION.schema.json:75-91` before this change |
| The gap is already registered | `implementation-artifacts/deferred-work.md:486-487`; `spec-8-2:339`; `spec-8-3:311`; `report-closeout-epic-8.md:40` |

## 2. Clause

`02-factory-records/P_DECISION.schema.json`, the second `allOf` branch, `:86-91`. The `if`
block (`:76-85`, `subject` in `split`/`new-epic`) does not change.

OLD:

```json
      "then": {
        "required": [
          "work_unit"
        ]
      }
```

NEW:

```json
      "then": {
        "required": [
          "work_unit",
          "pr",
          "sha"
        ]
      }
```

Every other branch and requirement stays as it was (`:59-74` silver-pr, `:94-105`
escalation, root `required` at `:7-13`).

## 3. Rendered output

The source is the schema above; the design package's own rule says the generated files are
rendered, never hand-edited (`designs/tools/README.md:9`). `python3 tools/render_records.py`
(40 records) changed one generated file:

`02-factory-records/decision.recorded.md:39`, OLD → NEW:

```
- When `subject` is `split` or `new-epic`: `work_unit` required.
```
→
```
- When `subject` is `split` or `new-epic`: `work_unit`, `pr`, `sha` required.
```

`test_schemas.py:47-55` requires the bundled runtime schema to equal the design schema
byte for byte, so `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_DECISION.schema.json`
was copied from the design file, unchanged.

## 4. Affected records

- `decision.recorded` (`decisions.jsonl`) is the only record with a `P_DECISION` payload
  (`02-factory-records/README.md:33`).
- Only the `split` and `new-epic` subjects gain a requirement. `silver-pr` (`pr`, `sha`),
  `escalation` (`escalation_id`) and `blueprint-reading` (root fields only) are unchanged.
- No writer omits the fields. `RecordDecisionRequest` carries `pr` and `sha`
  (`help/models/requests/record_decision_request.py:13-24`), and the PO skill tells the PO to
  pass both (`skills/factory-po/SKILL.md:461-466`). Every fixture that builds a `split` record
  already carried both (`test_decision.py:116-128`, `test_execute_request_usecase.py:512-524`,
  `test_record_decision_usecase.py:237-265`, `TC-5.10-02:170-178`,
  `TC-3.5-02:112`, `TC-3.5-04:81,115`, `TC-3.6-01:145,238,316`, `TC-3.6-02:119,214`).
- One new test: `test_jsonl_record_repository.py`,
  `test_should_refuse_a_split_decision_with_no_plan_sha_when_the_schema_requires_one`,
  asserts `CF101` with `decision.recorded record: 'sha' is a required property`.

## 5. Approval

The User approved this change in session on 2026-11-30.
