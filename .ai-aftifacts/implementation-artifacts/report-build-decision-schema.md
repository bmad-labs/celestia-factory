# Build report — a split Decision Record names its Plan PR and head

**Commit**: `ffe8b21` — `fix(records): require the plan PR and head on a split decision`
**Date**: 2026-11-30
**Approval**: `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-11-30-decision-split-fields.md`

## Change

`02-factory-records/P_DECISION.schema.json:86-91`, the second `allOf` branch
(`subject` in `split`/`new-epic`, `:76-85`, unchanged):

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

Rendered with `python3 tools/render_records.py` (40 records). One generated file changed:
`02-factory-records/decision.recorded.md:39`, `work_unit` required →
`work_unit`, `pr`, `sha` required.

`test_schemas.py:47-55` requires the bundled schema to equal the design schema byte for byte,
so `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_DECISION.schema.json`
was copied from the design file. That is the schema copy, not runtime code.

## Fixtures

No fixture had to change. Every existing `split`/`new-epic` record already carried `pr` and
`sha`:

- `shared/domain/rules/test_decision.py:116-128` (`_plan_record`, `pr` and `sha` defaulted).
- `modules/delivery/usecases/test_execute_request_usecase.py:512-524` (`_seed_decision`;
  every call passes `sha=`).
- `modules/help/usecases/test_record_decision_usecase.py:237-265` (`pr: 11`, `sha`).
- UAT seeds: `TC-5.10-02:170-178`, `TC-3.5-02:112`, `TC-3.5-04:81,115`,
  `TC-3.6-01:145,238,316`, `TC-3.6-02:119,214`.
- The `decision.recorded` catalog examples are `escalation` and `silver-pr` only
  (`_catalog.json:1057-1102`), so no example changed.

One test added to `shared/files/repositories/test_jsonl_record_repository.py:165-187`:
`test_should_refuse_a_split_decision_with_no_plan_sha_when_the_schema_requires_one`. It appends
a `split` record with `pr` and no `sha` and asserts `CF101` with
`decision.recorded record: 'sha' is a required property`, and that `decisions.jsonl` is not made.

## Call sites

No production change. `RecordDecisionRequest` carries `pr` and `sha`
(`help/models/requests/record_decision_request.py:13-24`), and `skills/factory-po/SKILL.md:460-465`
tells the PO to pass both for `split` and `new-epic`. No call site omits them.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1136 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5986 passed in 365.60s (baseline 5985 + 1 new test) |
| `node --test "installer/**/test_*.mjs"` | tests 36, pass 36, fail 0 |

Design package: `tools/check_records_negative.py` — negative cases 449, wrongly accepted 0.

## Left as found

- `shared/domain/rules/decision.py:63` says "A split recorded in a session with no PR is a real
  answer about the split, but it approves no merge". After this change such a record cannot be
  written. The line is runtime code and was out of scope, so it stays.
- `designs/03-ingress-api/_api.json` (`agent.decision.record`) and its inline copy in
  `agent_command_catalog.py:776` still require `work_unit` alone for `split`. The approved clause
  names `P_DECISION` only.
