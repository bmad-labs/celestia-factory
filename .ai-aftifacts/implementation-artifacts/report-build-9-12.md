# Build report — Story 9.12: Gates judge the real thing

Branch `feat/9-12-gates-judge-the-real-thing`, from `main` at `67de6ed`. Baseline `67de6ed`.

## What shipped

- **AC1 criterion records.** `HoldoutResultRequest` takes exactly one of `scenario_id` and `criterion`; the
  use case writes the key it named. `review_packet.holdout_results` keys by either id, names a failed
  criterion as `Holdout criterion <id>`, and prints `criterion <id>: <result>` in the packet.
- **AC2 stdout only.** `quality_app._run` returns `(exit_code, stdout, stderr)`; a measured rule reads
  stdout's last number and a `no-new` base reads base stdout. A `zero` failure prefers stderr, then stdout.
- **AC3 planned packages.** `Story.dependencies` is parsed from `stories[].dependencies`;
  `dependency_flags(manifests, planned)` silences a planned package and flags only a name outside the list.
  `execute_request_usecase._planned` supplies the Story's list.
- **AC4 quick Retro.** `retro_pr_only` refuses `sprint-status.yaml` only when the PR changed it and the head
  dropped it; a quick unit with no such file passes. The merge message names that case as a dropped file.
- **AC5 CF304 detail.** `CheckRun.summary` reads `output.summary` (else `output.title`); a failed check's
  `CheckVerdict.tail` is the last 10 lines / 1000 characters, posted as the check-run summary.
  `review_refusal` appends it to the red check's line. A `CF304` on `reviewing` writes one `health` DM item
  keyed `runner:review-blocked:<story>:<sha>` with `detail` holding the PR, SHA and the same text.
- **Skill.** `skills/factory-validator/SKILL.md` teaches the `criterion` record beside the Scenario one.

## Red proof

The first test, run against the pre-change tree:

```text
FAILED runtime/celestia/modules/story/usecases/test_record_holdout_result_usecase.py::test_should_record_a_criterion_result_when_the_story_has_no_holdout_scenario
E       celestia.utils.factory_error.FactoryError: scenario_id: a result names its scenario_id
```

It failed at `holdout_result_request.py:56`: `criterion` was not a field. Each later AC test was written
against the fact it names; the stdout case reads the stderr number under the old merged stream, the
quick-unit case fails under the old `sprint-status.yaml` check, and the DM-item case fails with no item.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | 6164 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Targeted pre-gate run of the nine touched test files: 590 passed, 0 failed (before the sort-order fix in
one new packet test; after it, 21/21 in `test_review_packet.py`).

## Files

Code: `modules/story/models/requests/holdout_result_request.py`,
`modules/story/usecases/record_holdout_result_usecase.py`,
`modules/story/usecases/set_run_state_usecase.py`,
`modules/delivery/usecases/execute_request_usecase.py`,
`shared/domain/entities/story.py`, `shared/domain/rules/{pr_grade,quality_contract,retro_pr_only,review_packet,risk_flags}.py`,
`shared/domain/types/github_objects.py`, `shared/api/impl/github_gh_api.py`,
`shared/files/repositories/yaml_plan_repository.py`, `apps/quality_app.py`, `skills/factory-validator/SKILL.md`.

Tests: the eight planned files plus `shared/api/impl/test_github_gh_api.py` and
`shared/files/repositories/test_yaml_plan_repository.py`.

Story record: `spec-9-12-gates-judge-the-real-thing.md`. UAT: `TC-9.12-01` and its `test-plan.md` row.

## AC result

| AC | Result |
| --- | --- |
| 9.12-1 | PASS — criterion record, both/neither `CF101`, gate and packet |
| 9.12-2 | PASS — stdout value, stderr-only `no result`, `zero` reason from stderr |
| 9.12-3 | PASS — planned silent, unplanned flagged, planned major upgrade still flagged |
| 9.12-4 | PASS — quick-unit merge, real deletion refused with the drop sentence |
| 9.12-5 | PASS — summary+tail in `CF304`, capped check body, one DM item per Story/SHA |

## UAT

`TC-9.12-01` is **NOT RUN**: drivable with the court harness on `factory-lab`, not scheduled by this build.
No court ran and `tests/uat/run/` was not touched.

## Smell check (Fowler)

- **Duplicated Code** — `_packet_name` and `_holdout_name` both label a `HoldoutOutcome`. Accepted: one is
  the packet's one-line format (`HS-07`, `criterion 1-2-3`), the other is the refusal's sentence
  (`Holdout Scenario HS-07`), and merging them would put presentation branches in a shared helper.
- **Duplicated Code** — the two `_check_retro_paths` messages share the closing sentence. Accepted: each
  names a different cause, and a shared fragment would obscure which case the DM reads.
- **Primitive Obsession** — `detail` is a plain string in `_blocked`. Accepted: the schema types it as a
  string and there is one caller.

No smell introduced by the diff is left unfixed beyond the three accepted above.

## Not proven

The live court path: a real Validator recording a criterion, a real GitHub check summary read back, a real
quick-unit Retro merge, and a real `go vet` failure in the guest. Unit tests cover each decision.
