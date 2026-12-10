# Verifier report — Story 9.20

UAT-driven fixes. Branch `feat/epic-9-reliability`. Base `42232b30`; product
`e3e5c2b3bbfd6f724a556f251496b5329ff162c0`; docs `d777d859` plus the payload proposal, final docs head
`e657bb363ea7ff043cc948bca78ef774c92d187c`.

Reports: `report-builder-9-20-uatfix.md`, `sprint-change-proposal-2026-12-07-payload-envelope-schemas.md`.
UAT run: `tests/uat/run/2026-12-07-01/`.

No product code, design file, Story spec or UAT case was edited by this verifier. The two dirty submodule
pointers under `tests/uat/run/2026-11-10-01/` were already there.

## 1. Gates

Run once from the repository root at `e657bb36`.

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
6845 passed in 412.67s (0:06:52)
EXIT:0
```

### 4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
pass 37
fail 0
```

Counts match the builder (`1159` / `6845` / `37`). Test count rose from `6842` at `48908e2d` by 3.

## 2. D1 — wrong record kind

`OBLIGATION_RECORD = "obligation.overdue"` (`shared/domain/entities/obligation.py:10`) is the record
kind. The sweep writes it at `sweep_obligations_usecase.py:157`; `_maintain_health` and `_done_actions`
read it (`:207`, `:293`; `obligations.py:132`, `:150`). `OBLIGATION_OVERDUE = "obligation-overdue"`
remains only the health check name (`health_digest.py:41`), used for the `Problem` (`obligations.py:135`)
and in prose. No use of the health name as a record kind remains.

The real-store test `test_should_write_one_obligation_overdue_record_when_the_real_store_checks_the_kind`
(`test_sweep_obligations_usecase.py:1096`) writes through `JsonlRecordRepository` with the real
`JsonschemaValidator` (`help/usecases/fakes.py:98`) and asserts one line with `kind:
"obligation.overdue"`, `action: rering`, `attempt: 1`. The old constant fails it (section 5).

## 3. D2 — readiness request id includes the content

`_request_id` is `runner:readiness:<trigger>:<sha12>:<sha256(fields)[:12]>`
(`grade_readiness_usecase.py:507-512`). `_graded` reads the exact old latch or the new prefix
(`:514-522`), `_earlier` picks the newest settled grade (`:524-531`), `_forced` reads the `:forced`
suffix (`:533-535`). The `celestia start` path issues `GradeReadinessCommand` from
`start_factory_usecase.py:159`; it uses the same id, so a restart with unchanged content is idempotent
and a changed check writes a new grade.

Tests: `test_should_use_the_same_request_id_when_the_same_sha_is_graded_at_start_twice`
(`test_grade_readiness_usecase.py:194`) asserts one row for two identical start grades;
`test_should_write_two_grades_when_a_check_flips_at_the_same_sha` (`:207`) flips `ci-green` at one SHA,
asserts two rows with different ids, and a third identical call leaves two. The UAT conflict line
`runner:readiness:start:102ff614d5ce` (old sha-only id) is reproduced by the mutant (section 5).

## 4. D3 — the ring names the validating Story

`_ring_summary` (`sweep_obligations_usecase.py:257-262`) produces
`Overdue for <owner>: <ask> for <story>`. The guard test
`test_should_name_todo_cli_4_once_in_the_dm_ring_when_the_validating_row_has_no_summary`
(`test_sweep_obligations_usecase.py:1113`) asserts the exact text
`Overdue for Domain Keeper: decide the next step after the holdout results for todo-cli.4` and one
`todo-cli.4`. The UAT ring evidence that named no Story came from a deployed runtime older than
`e8c23172` (D3 was already fixed there); no product change was needed in this patch.

The UAT case's scenario-1 bullet already states this form, so the case was not changed:
"its `summary` names `$STORY` once and the DM's settling action once … its `request_id` carries the
obligation key." The case's evidence select filters `s1-obligations.jsonl` by `story_id`, so it captures
the validating row's ring, not the item row's.

## 5. Falsification

Copy `/tmp/verify-9-20-r6` at `e657bb36`, removed after the probes.

### D1 — write `obligation-overdue` as the kind

```text
FAILED ...::test_should_write_one_obligation_overdue_record_when_the_real_store_checks_the_kind
FactoryError('obligation-overdue is not a known record kind')
```

### D2 — sha-only readiness id

```text
FAILED ...::test_should_write_two_grades_when_a_check_flips_at_the_same_sha
FactoryError: request id ... used with different input
```

### D3 — drop the Story from the ring

```text
FAILED ...::test_should_name_todo_cli_4_once_in_the_dm_ring_when_the_validating_row_has_no_summary
```

## 6. Payload schemas

- `validate_json.py 02-factory-records .` → `BAD 0` (the two `obligation.overdue` and four
  `turn.ended` failures are gone).
- `check_records_negative.py` → `negative cases 492, wrongly accepted 0`.
- Both payload copies are byte-identical between the design folder and the shipped schemas:
  `P_OBLIGATION_OVERDUE.schema.json`, `P_TURN_ENDED.schema.json`, and the earlier `branch.pushed`
  pair. The catalog holds 44 kinds.
- Unknown fields are still refused: validating the first `turn.ended` and `obligation.overdue`
  examples through the design schemas accepts them, and the same document with `bogus` is refused
  (`Unevaluated properties are not allowed ('bogus' was unexpected)`).

The corrections are the proposal's C1 (commit `78671b30`) and C2 (`e3e5c2b3`), one removed line each.
The proposal is detail tier and records "applied-pending-approval"; the User's confirmation is the only
open step, and it is not a code finding. With `BAD 0`, the deferred `validate_json` entry
(`deferred-work.md:551-553`) can close; its diagnosis should be corrected to the payload closer.

## 7. AC tests and open findings

All 23 tests named by the spec's AC-to-test table are present at `e657bb36` and collect (`AC: 23`).

No high or medium product finding is open. The four round-4 findings are fixed; the three UAT defects
are fixed; the earlier low rows (R3-6, R3-7) stay accepted. The UAT run of 2026-12-07-01 recorded
scenario 1 FAIL and scenario 4 FAIL on D1, and scenario 2 BLOCKED on D2; the verdicts are in
`tests/uat/run/2026-12-07-01/log.md`. The case and fixture are unchanged and ready to rerun; the guest
tree must carry `e657bb36`, and `fixture/setup.sh` deploys it.

## 8. Verdict

**PASS.**

- Four gates pass with the builder's counts.
- Every AC maps to a test; all 23 collect.
- D1, D2 and D3 are fixed and their mutants redden the named tests.
- `validate_json` is `BAD 0`, the negative check is 492/0, the shipped schemas match, and unknown
  fields are still refused.
- No high or medium finding is open.
- The UAT case and fixture are ready for the rerun that closes AC 5 and the Escalation artifact.

The payload proposal's C1/C2 await the User's confirmation; the technical verification is complete.

Nothing this verifier started is left running; the probe worktree is removed.
