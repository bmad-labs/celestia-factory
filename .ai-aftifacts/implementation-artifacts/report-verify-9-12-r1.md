# Verify report r1 — Story 9.12: Gates judge the real thing

Verifier: `verifier-9-12`, independent of the builder. Branch
`feat/9-12-gates-judge-the-real-thing`, head `56060a6`, base `main` at `67de6ed`.
No product code, design, record or test was edited. No merge, push or VM call was made.

**Verdict: FAIL on the record; PASS on code and acceptance criteria.**

- The five criteria hold. Each one goes red under its own falsifying mutation in a private export.
- The four gates pass on this tree.
- Defect D1: the record reports `pytest` as 6164 passed. This tree collects and passes **6166**. Two tests
  landed after the run that wrote that line.
- Defect D2: `designs/01-project-structure/shared-domain.md:49` still says an added dependency **always**
  raises `unplanned-dependency`. That sentence is now false and is not in the record's `deferred` list.

## 1. Four gates

Run from the repo root on `56060a6`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1137 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6166 passed**, 0 failed, 0 skipped, 455.29 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

Count check against the record (`spec-9-12.md:119-122`, `report-build-9-12.md:40-43`):

| Quantity | Record | Measured | Match |
| --- | --- | --- | --- |
| formatted files | 1137 | 1137 | yes |
| pytest passed | 6164 | **6166** | **no** |
| node tests | 36 | 36 | yes |

Why the 2-test gap is a defect and not noise:

- `git archive main` → 6145 collected tests. HEAD → 6166. The diff holds exactly 21 added test ids and no
  removed id. 6164 = 6145 + 19, so the recorded run predates the last two tests.
- The two `test_quality_app.py` tests added last are `test_should_fail_when_stdout_holds_no_number_and_stderr_does`
  and `test_should_name_the_stderr_line_when_a_zero_check_fails`. Both pass here.
- No test is collected from `tests/uat/run/` (checked: 0 ids), so the extra 2 are real Story tests.

## 2. Falsifying mutations (private export)

Export: `rsync` of HEAD to a scratch folder, `.git`, `_input`, caches and `tests/uat/run` excluded. One
mutation applied at a time, the named tests run, then the file restored from `git show HEAD:<path>`. The
working copy never changed.

| AC | Mutation | Result | Red test(s) |
| --- | --- | --- | --- |
| 1 | `holdout_result_request.py` stops parsing `criterion` and drops the exactly-one rule | 3 failed, 33 passed | `test_record_holdout_result_usecase.py::test_should_record_a_criterion_result_when_the_story_has_no_holdout_scenario`; both `test_should_refuse_cf101_…` cases |
| 2 | `quality_app.py:205` measures `stderr or stdout` instead of `stdout` | 2 failed, 14 passed | `test_quality_app.py::test_should_read_the_value_from_stdout_when_stderr_holds_a_number`; `…should_fail_when_stdout_holds_no_number_and_stderr_does` |
| 3 | `risk_flags.py:94` ignores `planned` (`named = frozenset()`) | 1 failed, 69 passed | `test_risk_flags.py::test_should_raise_no_unplanned_flag_when_the_package_is_in_the_plans_dependencies` |
| 4 | `retro_pr_only.py:47` returns to `if DM_SPRINT_STATUS not in tree` | 2 failed, 273 passed | `test_retro_pr_only.py::test_should_accept_a_quick_unit_retro_pr_…`; `test_execute_request_usecase.py::test_should_merge_a_quick_unit_retro_pr_…` |
| 5a | `review_packet.py:100` drops the summary/tail from the check line | 2 failed, 120 passed | `test_review_packet.py::test_should_name_the_failing_checks_summary_and_tail_…`; `test_set_run_state_usecase.py::test_should_write_one_detail_item_to_the_dm_…` |
| 5b | `quality_contract.py:320` posts `reason` as the check summary | 1 failed, 68 passed | `test_quality_contract.py::test_should_cap_the_summary_at_the_last_ten_lines_when_a_check_fails` |

Every AC has at least one test that fails when its decision is undone. AC5 needs both mutations because it
names two carriers: the `CF304` text (5a) and the check-run body the Factory posts and reads back (5b).

**Red proof of the record reproduced.** The two touched files were replaced with the `main` versions and the
new test was run:

```text
runtime/celestia/modules/story/models/requests/holdout_result_request.py:56: FactoryError
E   celestia.utils.factory_error.FactoryError: scenario_id: a result names its scenario_id
```

This matches `spec-9-12.md:107-109` and `report-build-9-12.md:28-30` exactly, file and line.

## 3. Acceptance criteria against the code

| AC | Where the behaviour is | Test evidence | Verdict |
| --- | --- | --- | --- |
| 1 | `holdout_result_request.py:44-48` (`(scenario_id is None) == (criterion is None)` → `CF101`); `record_holdout_result_usecase.py:117` (`key = "scenario_id" if … else "criterion"`); `review_packet.py:112-134` keys by either id; `:140` names a failure | request + gate tests, both red under mutation 1 | PASS |
| 2 | `quality_app.py:213` returns `(exit_code, stdout, stderr)`; `:205`, `:210` measure `stdout`; `quality_contract.py:272-276` prefers stderr only for a `zero` reason | two tests, red under mutation 2 | PASS |
| 3 | `risk_flags.py:94-101`; `entities/story.py:34`; `yaml_plan_repository.py:161`; `execute_request_usecase.py:459` passes `self._planned(story_id)` | three rule tests + plan-reader assertion, red under mutation 3 | PASS |
| 4 | `retro_pr_only.py:47` refuses only when the PR changed `sprint-status.yaml` and the head dropped it; `execute_request_usecase.py:1959-1968` names each cause | rule test + two merge-path tests, red under mutation 4 | PASS |
| 5 | `github_gh_api.py:797-806` (`_check_summary`); `review_packet.py:98-101`; `quality_contract.py:360-363` (`capped_tail`); `set_run_state_usecase.py:316-337` | four files of tests, red under mutations 5a and 5b | PASS |

**AC3 spot-check against `factory-plan.yaml`.** The schema already declares the field and its meaning:
`designs/06-data-modeling/factory-plan.schema.json:122-130` — `dependencies`, array of strings, "Packages the
Blueprint plans for this Story, as their manifest names; the risk rule flags only a new package not listed
here (FR-33, RD-8)". `yaml_plan_repository.py:161` reads it with a `()` default, and
`test_yaml_plan_repository.py:177-178` asserts `("httpx",)` and `()`. No real `factory-plan.yaml` exists in
this repo, so the live effect is only proven by unit fixture. The code path is the grade's own plan object
(`self._plan.story(story_id).dependencies`, `execute_request_usecase.py:664-676`), not a second read.

**AC5 4000 cap.** `P_INBOX_ITEM.schema.json:63` caps `detail` at 4000. `set_run_state_usecase.py:57`
`DETAIL_LIMIT = 4000`, applied at `:328` (`[:DETAIL_LIMIT]`). Values match. Two limits:

- No test drives a refusal longer than 4000 characters, so the slice at `:328` has no red guard. Mutating
  `DETAIL_LIMIT` to a small number keeps the suite green.
- `CF304` itself is **not** capped. `review_packet.py:85-90` joins every failing check, each carrying a
  1000-character tail. Measured: 6 failing checks with 1000-character tails produced a refusal of **6251
  characters**. Deferred row 4 (`spec-9-12.md:15-16`) claims "`CF304` and `inbox.item.detail` stay readable
  and under 4000". That is true for `detail`, false for `CF304`. See D3.

## 4. Contract checks from the brief

**DM item.** `set_run_state_usecase.py:329-335`:

```python
fields = {
    "to": DELIVERY_MANAGER,
    "item": HEALTH,
    "ref": f"pr:{request.pr}:sha:{sha}" if request.pr is not None else f"sha:{sha}",
    "summary": summary(f"Review blocked at {sha[:7]}: {refusal}"),
    "detail": detail,
}
```

- Uses `inbox.item` with `detail` — yes (`:334`), kind `inbox.item`, writer `runner`, `item: health` is in the
  schema enum (`P_INBOX_ITEM.schema.json:31`).
- `ref` holds a real PR number and a real SHA taken from the request and the reviewed head. It is not a check
  link, and `pr` is optional on a move, so a review without `--pr` writes `sha:<sha>` only. Design row
  `inbox.item.md:32` says "`ref` keeps the check link". The divergence is recorded with owner `accepted`
  (`spec-9-12.md:13-14`), but no design correction was proposed. See D4.
- One item per (Story, SHA): `request_id = runner:review-blocked:<story>:<sha>`, guarded by
  `find_by_request_id` (`:322-325`); the repeat test passes.
- The item is written on **every** `CF304` refusal, including a missing or failed Holdout, not only on a red
  check. That is a superset of the design row's scope, not a violation of AC5.

**UAT.** `tests/uat/testcases/TC-9.12-01-gates-judge-the-real-thing.md` exists; `tests/uat/test-plan.md:632`
holds the row with `Critical`, `NOT RUN — the case is drivable with the court harness on factory-lab, and this
build started no court`, and the link. The file has five Given/When/Then scenarios, `$PROJECT_ROOT` /
`$RUN_DIR` / `$FACTORY_HOME` variables only, a harness gate, cleanup, and every Given/When/Then line ends with
two spaces. `spec-9-12.md:134-135` and `report-build-9-12.md:75` agree: NOT RUN. No `tests/uat/run/` folder was
created by the build.

**Deferred items** (`spec-9-12.md:8-18`). Five rows, each with an `owner` key, all present:

| Deferred | Owner value |
| --- | --- |
| `shared-domain.md` lacks the Story `dependencies` field | `design detail, not scheduled` |
| live court leg `TC-9.12-01` NOT RUN | `9.12 live court case` |
| DM `ref` is `pr:<n>:sha:<sha>`, not a check URL | `accepted` |
| `CF304` / `detail` length cap | `accepted` |
| stdout-only affects `go vet` and `golangci-lint` | `accepted; quality preset unchanged` |

The `dependencies` row is recorded. Two owner values are dispositions, not owners, and none names a Story or
a person. Low finding, see D5.

`shared-domain.md` confirmed: the Story row at `:14` describes the entity's fields and has no `dependencies`.
The schema and `story.py:34` carry it.

## 5. Story record counts

| Line | Claim | Measured | Verdict |
| --- | --- | --- | --- |
| `spec-9-12.md:119` | 1137 files formatted | 1137 | true |
| `spec-9-12.md:121` | 6164 passed | 6166 | **false** |
| `spec-9-12.md:122` | 36 node pass | 36 | true |
| `spec-9-12.md:104-109` | red before the fix at `holdout_result_request.py:56` | reproduced exactly | true |
| `spec-9-12.md:45-46` | targeted nine-file run 590 passed | not re-run (a 5-minute run, two files alone take 287 s) | unverified |
| `report-build-9-12.md:40-43` | same four rows | same results as `spec-9-12.md` | gate 3 false |

`report-build-9-12.md:45-46` says the targeted run happened before the "sort-order fix in one new packet
test"; that fix explains one late test but not a 2-test count crash.

## 6. Findings

| # | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| D1 | Medium | The record's gate-3 count is stale by two tests. The full suite was not re-run after the last two `test_quality_app.py` tests landed, so the record's verification table does not describe this head. | `spec-9-12.md:121`, `report-build-9-12.md:42`; measured 6166 passed, base main 6145, +21 ids |
| D2 | Medium | `shared-domain.md:49` says "an added dependency always raises `unplanned-dependency`". The shipped rule is silent for a planned package (AC3). The design row contradicts the code, and the record's `deferred` list does not name it. Policy: a design conflict stops the build and goes to `bmad-correct-course`. | `shared-domain.md:49`; `risk_flags.py:94-101` |
| D3 | Low | Deferred row 4 claims `CF304` stays under 4000 characters. It has no cap; 6 failing checks with capped tails produced 6251 characters. `detail` is capped. No test guards the `DETAIL_LIMIT` slice. | `spec-9-12.md:15-16`; `review_packet.py:85-90`; `set_run_state_usecase.py:57,328`; measured 6251 |
| D4 | Low | The DM `ref` is `pr:<n>:sha:<sha>`, not the check link `inbox.item.md:32` asks for. Recorded with owner `accepted` but no design correction was proposed. | `set_run_state_usecase.py:332`; `inbox.item.md:32` |
| D5 | Low | Two deferred owners are dispositions (`accepted`, `design detail, not scheduled`). No deferred row names a Story that will do the work. | `spec-9-12.md:10,14,16,18` |
| O1 | Observation | AC1's "the `reviewing` move passes on them" has no use-case-level test. The request test and the gate test cover it separately, and the move holds no criterion branch (`set_run_state_usecase.py:301-315`), so the risk is small. | `require` table `spec-9-12.md:59` |
| O2 | Observation | The DM item is written on every `CF304`, not only a red-check refusal. Superset, accepted. | `set_run_state_usecase.py:301-315` |

## 7. Not verified

- The live court path (AC1-AC5 on `factory-lab`). `TC-9.12-01` is NOT RUN and the VM was not touched.
- A real `go vet` / `golangci-lint` run. The record's claim that only those two `zero` tools write to
  stderr is not checked. The `go` preset has a third `zero` check, `go-arch-lint check`
  (`installer/presets/go/quality.toml:13-15`), whose stream is not established.
- The 590-test targeted run.
- Real GitHub `output.summary` values; `gh` output is faked in the tests.

## 8. Working tree state

`git status` shows the same two modified gitlinks under `tests/uat/run/2026-11-10-01/` (`product`,
`product19`, mode `160000`) that were present before this verification, plus two untracked peer review
reports. I did not change either. I did not edit the repo: all mutations ran in
`$TMPDIR/opencode/verify-9-12`.
