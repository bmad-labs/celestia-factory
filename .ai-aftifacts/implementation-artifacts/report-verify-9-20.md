# Verifier report — Story 9.20

Final small patch. Branch `feat/epic-9-reliability`. Base `42232b30`; round-3 head `43aa1e63`; product
`e8c231721c3f58a71faa0980a3024536a826ba6f`; docs head
`48908e2d3d65b78ce78fa696d377d153786f91ed`.

Reports: `review-blind-hunter-r4-s9-20.md`, `review-edge-cases-r4-s9-20.md`,
`review-verification-gap-r4-s9-20.md`; builder fix report `report-builder-9-20-fix4.md`.

No product code or design file was edited by this verifier. The UAT case's scenario-1 bullet was patched
(section 6). The two dirty submodule pointers under `tests/uat/run/2026-11-10-01/` were already there.

## 1. Gates

Run once from the repository root at `48908e2d`.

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
6842 passed in 411.03s (0:06:51)
EXIT:0
```

### 4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
pass 37
fail 0
```

Counts match the builder (`1159` / `6842` / `37`). Test count rose from `6838` at `43aa1e63` by 4.

## 2. The four fixes

| Row | State | Evidence at head | Verdict |
| --- | --- | --- | --- |
| R4-1 | Fixed | `_write` collects `delivered_subjects` only from items that were written; a DM item refusal adds none; `_consume` gets only those subjects (`run_health_digest_usecase.py:178-226`). Test `test_run_health_digest_usecase.py:1524` refuses the DM item with a dependency key and a DM obligation, asserts the dependency key stays, then the next good pass writes the DM item and consumes the key without a second OD item. | Pass; mutant red |
| R4-2 | Fixed | OD items are written before the DM items (`:192`); a refused OD item returns before the DM item and digest (`:194-196`); `_held` holds every problem for a DM item and only the matching subject for an OD item (`:403-448`). Tests `:1568` (OD refused: no item, no digest; next pass writes both) and `:1611` (DM refused: OD item and digest land; next pass writes the DM item only). | Pass; both mutants red |
| R4-3 | Fixed | `_ring_summary` is `Overdue for <owner>: <summary if non-blank else settles> for <story>`, with no trailing `; decide the next step` (`sweep_obligations_usecase.py:257-262`). Test `test_sweep_obligations_usecase.py:1053` asserts the exact text and one ask; the run-row and summary-row tests hold the new form; the R2-8 long-summary test stays green. | Pass; mutant red |
| R4-4 | Note only | The `health` branch of the item phrase is unreachable while every health item carries a skipped request id. No code change; recorded in `report-builder-9-20-fix4.md`. | Disposed |

## 3. Falsification

Copy `/tmp/verify-9-20-r5` at `48908e2d`, removed after the probes. No mutant is in the tree.

### R4-1 — consume every new problem

```text
FAILED ...::test_should_keep_a_dependency_key_when_the_delivery_manager_item_is_refused
```

### R4-2 — an unacked item holds every problem of its digest

```text
FAILED ...::test_should_write_the_dm_item_without_a_second_od_item_when_the_dm_item_is_refused
```

### R4-2 — DM items written before OD items

```text
FAILED ...::test_should_write_no_item_or_digest_when_the_operations_director_item_is_refused
```

### R4-3 — old ring text

```text
FAILED ...::test_should_name_the_story_once_in_the_dm_ring_when_a_validating_row_has_no_summary
```

## 4. AC tests

All 23 tests named by the spec's AC-to-test table are present at `48908e2d` and collect (`AC: 23`).

## 5. Design checks

`validate_json.py 02-factory-records .` reports `BAD 6`, the same six pre-existing failures;
`branch.pushed` passes. `check_records_negative.py` reports `negative cases 492, wrongly accepted 0`.
No planning artifact changed at `e8c23172` or `48908e2d`. The only design change in the Story remains
R1-16 (three files); the shipped `branch.pushed` schemas are byte-identical and the catalog holds 44 kinds.

## 6. UAT

The round-4 verification-gap medium said scenario 1 asserted a ring summary the product never writes. R4-3
changed the product text to `Overdue for <owner>: decide the next step after the holdout results for
<story>`, which names the Story and the ask once. The case bullet was patched to match:

> `s1-dm-ring-notice.jsonl` … its `summary` names `$STORY` once and the DM's settling action once
> ("decide the next step after the holdout results"), and … its `request_id` carries the obligation key.

The case is otherwise unchanged: scenarios 3 and 4 have their deterministic Given, preconditions name three
Stories, and all six shell blocks pass `bash -n` and `zsh -n`. That patch is uncommitted in the working tree;
it is the verifier's file.

Fixture: `tests/uat/run/2026-12-07-01/fixture/` is now tracked (README, `setup.sh`, `stories.yaml`, the
three specs, `factory-plan.yaml`) and `todo-cli.4/.5/.6` all carry `depends_on: []`. The guest copy has the
same fixed plan. `setup.sh` deploys `runtime/celestia/` and `VERSION` to `.factory-runtime` (excluding
`__pycache__`/`*.pyc`), seeds `staging`, clears gate/work/session state, keeps `registry/runtime.json` and
starts the court in the GUI session.

Runner: sync the host tree to `48908e2d`, copy the fixture if the sync excludes `tests/uat/run/`, export
`STORY=todo-cli.4`, `STORY2=todo-cli.5`, `STORY3=todo-cli.6`, run the case in
`tests/uat/run/2026-12-07-01/` with `evidence/`. Guest tools were measured in round 1 (`gh` 2.103.3, `jq`,
`tmux` 3.7c, `wait_until.sh`, `uv`, `node`, `claude` 2.1.308). The working tree also holds a concurrent
`fixture/setup.sh` change (budget raise, `factory/state` reset) made by another session; it does not change
the plan, the Stories or the case.

## 7. Verdict

**PASS.**

- Four gates pass with the builder's counts.
- Every AC maps to a test; all 23 collect.
- R4-1, R4-2 and R4-3 are fixed and their mutants redden the named tests; R4-4 is a note.
- The round-4 blocking findings (BH M1/M2, EC M1) and the VG medium are closed; R3-6/R3-7 remain the only
  accepted lows. No high or medium finding is open.
- Design is unchanged beyond R1-16; the six `validate_json` failures are the pre-existing ones; 492/0.
- The UAT case and fixture are ready.

The UAT itself is not run here; the leader dispatches the UAT Runner.

Nothing this verifier started is left running; the probe worktree is removed.
