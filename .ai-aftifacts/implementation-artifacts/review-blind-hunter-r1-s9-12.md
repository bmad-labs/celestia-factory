# Review — Blind Hunter, round 1, Story 9.12

Session `review-blind-hunter-r1-s9-12`. Lens: Blind Hunter only.
Object: `git diff 67de6ed..56060a6` on `feat/9-12-gates-judge-the-real-thing`.
Story: `epics.md:2481-2504`, CAP-12, RD-8.
Model: deepseek-v4.1-flash, effort high.

Method: read the diff and each named path; asked what a wrong implementation could still pass. Ran
`pytest` over the five touched rule/app test files: 155 passed. Full suite and UAT were not run by this
lens.

## Findings

### 1. MEDIUM — `criterion` is accepted for a `staging` run and no staging gate reads it

`runtime/celestia/modules/story/models/requests/holdout_result_request.py:41-47`

```python
        scenario_id = _text(params.get("scenario_id"))
        criterion = _text(params.get("criterion"))
        if (scenario_id is None) == (criterion is None):
```

What is wrong: the parser enforces "exactly one of the two" but never ties `criterion` to
`target: story`. A call with `target: staging, criterion: 1-2-3` is accepted, written to
`grades/staging-holdouts.jsonl`, and then read by no gate: `runtime/celestia/shared/domain/rules/staging_readiness.py:62`
is `scenario = record.fields.get("scenario_id")`, so `staging_results` drops the record and
`grade_readiness` neither counts nor rejects it. The Validator gets success for a fact the Factory
silently discards. The design names the field "The Story acceptance criterion"
(`designs/02-factory-records/holdout.result.md:29`). No test covers criterion + staging.

Smallest fix: after the exactly-one check, refuse `criterion` unless `target == STORY_TARGET` with
`CF101` ("criterion: a criterion proves a Story, not a staging run"). Extending `staging_results` is
the larger alternative.

### 2. MEDIUM — the DM-item guard does not cover its own lookup, so a bad inbox hides `CF304`

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:325`

```python
        if self._records.find_by_request_id(log, request_id) is not None:
```

What is wrong: `_blocked`'s `try` starts at line 338 and wraps only `append`. The lookup at 325 (and
`Record.create` at 336) runs unguarded. `JsonlRecordRepository._read_records` catches only JSON
`ValueError`; `Record.from_dict` raises `KeyError` for a JSON object that is not a record, and
`read_bytes()` raises `OSError` for an unreadable inbox file. Either escapes `_blocked` before the
`raise FactoryError(REVIEW_NOT_READY, refusal)` at 313, so the reviewing move answers "Unexpected
error" instead of `CF304`. That contradicts the method's own promise, "The item never hides the
`CF304` refusal."

Smallest fix: wrap the lookup, `Record.create` and `append` together in the existing
`try`/`except Exception` block and log the warning from there.

### 3. MEDIUM — the empty-review `CF304` tells a criterion-only Story to run Holdout Scenarios

`runtime/celestia/shared/domain/rules/review_packet.py:58`

```python
        return f"no Holdout Scenario ran at `{short}`; the App Validator proved nothing about this Story"
```

What is wrong: the Story exists so a Story with no Holdout Scenario can now reach review on criteria.
Before the first criterion record the refusal names the one remedy the Story cannot use, and the
packet constant at line 19 (`NO_SCENARIO`) carries the same wording. AC 1 changes what counts as a
proof but leaves the empty-case instruction naming only Scenarios. No test asserts this sentence for a
criterion Story.

Smallest fix: `"no Holdout Scenario or acceptance criterion was recorded at `{short}`; the App
Validator proved nothing about this Story"`, and the same wording for `NO_SCENARIO`.

### 4. LOW — Scenario and criterion ids share one result map, so one kind can mask the other

`runtime/celestia/shared/domain/rules/review_packet.py:127-132`

```python
        scenario, criterion = record.fields.get("scenario_id"), record.fields.get("criterion")
        if isinstance(scenario, str):
            results[scenario] = HoldoutOutcome(scenario, False, result)
        elif isinstance(criterion, str):
            results[criterion] = HoldoutOutcome(criterion, True, result)
```

What is wrong: both kinds write `results[<id>]`, so a criterion whose id equals a Scenario id
replaces that Scenario's last result. The schema's `anyOf` permits a record holding both (the parser
refuses both, but `_fields` on a directly built request would keep only `scenario_id`), and the last
record wins across kinds. A criterion `pass` can therefore erase a Scenario `fail` at the same SHA and
the gate passes. Low likelihood, but the gate is the thing this Story fixes.

Smallest fix: key by `(kind, id)` and name the key when comparing, or refuse a criterion id that
already appears as a Scenario id in `holdout_results`.

### 5. LOW — the `no-new` rule's stdout provenance is not tested

`runtime/celestia/apps/quality_app.py:207`

```python
    base_exit_code, base_stdout, _ = _run(check.command, base_worktree, timeout)
```

What is wrong: the three new `quality_app` tests prove stdout-only reading for `min` and for a `zero`
reason only. `no-new` is the other measured rule and its head and base both now read stdout, but no
test puts a number on stderr for it. An implementation that still merged streams for `no-new` (for
example by passing `stdout + stderr` into `verdict(..., base_output=...)`) passes the whole suite while
a stderr number still becomes the measured or base value.

Smallest fix: add one `no-new` case whose head prints `echo 90 >&2; echo 10` and whose base prints
`echo 20`, expecting `10 <= base 20`; add one whose base prints only `echo 20 >&2`, expecting
`no base result`.

## What holds

- AC 2's primary fact holds: `_run` splits the streams and `verdict` reads `last_number(stdout)`; the
  stderr-only case fails closed (`no result`).
- AC 3's planned lookup is exact (`frozenset` membership) and the plan schema already types
  `dependencies` as an array of strings, so the `tuple(entry.get("dependencies", ()))` parse cannot
  receive a bare string.
- AC 4's deletion detection works: `changed_paths` uses `git diff --name-status`, so a deleted
  `sprint-status.yaml` is in `paths`; the new condition only drops the requirement when the PR never
  touched it.
- AC 5's chain is covered end to end at unit level: `check_run_body` posts `tail` as `output.summary`,
  `_check_summary` reads it (title fallback when empty), and `_failure_line` appends the capped tail to
  `CF304`.

## Unverified

Full suite, ruff, installer tests, and `TC-9.12-01` were not run by this lens; the build report claims
them. The live court path and a real GitHub check summary read-back are unproven as the spec says.
