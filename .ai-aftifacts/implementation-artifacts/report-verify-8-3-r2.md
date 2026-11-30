# Verify report — Story 8.3, round 2

**Verdict: PASS.**
Target `f617615` (`fix(plan): check the pushed head, and refuse a plan the head does not hold`), base
`f7dafd3`, branch `feat/8-3-plan-names-spec`. Independent verifier; no product code edited.
Triage under test: `triage-8-3-r1.md` H1-H6, T1-T3. Builder report: `report-build-8-3-r2.md`.

Work tree for the gates and the mutations: `/tmp/verify-8-3-r2` (`git worktree add`, detached at
`f617615`). Each mutation was applied there, the named test run, the file restored from a backup in
`/tmp/vr2bak/`; `git status --short` in that worktree is empty after the five mutations.

## 1. Four gates at `f617615`

Run from `/tmp/verify-8-3-r2`:

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5914 passed in 372.23s (0:06:12)

$ node --test "installer/**/test_*.mjs"
ℹ pass 36
ℹ fail 0
```

Counts match the round-2 baseline in the brief: 5,914 pytest, 36 node.

## 2. Falsification — five mutations, five red

### H1 — the check reads local `HEAD` again

Mutation `open_pr_usecase.py:88`: `head_ref = f"origin/{request.branch}"` → `head_ref = "HEAD"`.
Test `test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed`:

```
E        +    where FactoryError('`.ai-aftifacts/implementation-artifacts/factory-plan.yaml` is not in `HEAD`, so the plan this PR carries cannot be read; commit the plan and push the branch before `celestia pr open`') = <ExceptionInfo ...>.value
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:335: AssertionError
FAILED ...::test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed
1 failed in 18.97s
```

The fixture holds the plan at `origin/plan/epic-2`, `SPEC.md` at `HEAD` only. With the local ref the
run refuses for the missing plan and never reaches the path, so the test dies.

### H2 — an empty head plan reads as "no units"

Mutation `open_pr_usecase.py:123`: `if units is None:` → `return []` before the raise.
Test `test_should_refuse_cf101_naming_the_plan_when_the_pushed_head_holds_no_plan` (2 params):

```
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:349: Failed
FAILED ...::test_should_refuse_cf101_naming_the_plan_when_the_pushed_head_holds_no_plan[None]
FAILED ...::test_should_refuse_cf101_naming_the_plan_when_the_pushed_head_holds_no_plan[   \n]
2 failed in 0.19s
```

### H3 — `_bmad_installed` always `True`

Mutation `open_pr_usecase.py:93`: `bmad_installed = BMAD_SKILL in head` → `bmad_installed = True`.
Test `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head`:

```
E        +  where '...**The spec**...BMAD is not installed in this repo...' = NewPullRequest(...).body
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:299: AssertionError
FAILED ...::test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head
1 failed in 0.14s
```

The absent branch is now driven by the default fixture, so the triage's G1 gap is closed.

### H5 — normalisation skipped

Mutation `open_pr_usecase.py:156`: `named = path.as_posix()` → `named = unit.path` (the raw spelling,
so `./` is not normalised). Test `test_should_read_a_unit_path_the_head_holds_under_another_spelling`:

```
E               celestia.utils.factory_error.FactoryError: `./.ai-aftifacts/specs/spec-reset/SPEC.md` is the path work unit spec-reset names, and the pushed branch holds neither it nor a file under it; commit it before `celestia pr open`, or correct the plan
runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:158: FactoryError
FAILED ...::test_should_read_a_unit_path_the_head_holds_under_another_spelling[./.ai-aftifacts/specs/spec-reset/SPEC.md-.ai-aftifacts/specs/spec-reset/SPEC.md]
1 failed, 1 passed in 0.15s
```

The folder-spelling param stays green under this mutation; the builder's separate mutation
(`startswith(f"{named}/")` removed) covers it.

### T2 — the merge uses a wrong sha

Mutation `execute_request_usecase.py`: the approval branch's `_merge_pr(pr, head, …)` → `_merge_pr(pr, sha, …)`
(the pre-approval head). Test `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it`:

```
E         - c29eef54288f6752008277d057048f21f444ff75
E         + 685638e7dcbd5ee03f19a08d9ecd8377007d268c
runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:1728: AssertionError
FAILED ...::test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it
1 failed in 1.04s
```

The criterion-4 test now pins the sha the gate merges.

## 3. Acceptance criteria map at `f617615`

| AC (`epics.md`) | Test | File:line | Result |
| --- | --- | --- | --- |
| 1 names the `path` and the `bmad-spec` source before the ask (`:2095-2097`) | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:349` | PASS |
| 1 same, composed body | `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed` (2 params) | `runtime/celestia/shared/domain/rules/test_read_back.py:66` | PASS |
| 2 the head already holds the files (`:2099-2100`) | `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head` | `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:287` | PASS |
| 2 a named file absent from the pushed head | `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` | same file `:303` | PASS |
| 2 a local commit never pushed is not the head | `test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed` | same file `:321` | PASS |
| 2 a pushed head with no plan is refused | `test_should_refuse_cf101_naming_the_plan_when_the_pushed_head_holds_no_plan` (2 params) | same file `:340` | PASS |
| 3 an unwritable `path` is `CF101` naming it (`:2102-2103`) | `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs` | same file `:356` | PASS |
| 3 a climbing path is refused as outside the Plan paths | `test_should_refuse_cf101_as_outside_the_plan_paths_when_the_unit_path_climbs_out` | same file `:376` | PASS |
| 3 the PO corrects the plan | same skill test as AC 1 asserts `"Correct the plan"` | `test_po_skill_plan_approval.py:349` | PASS |
| 4 the merged commit is the approved head (`:2105-2106`) | `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it`, pinned at `:1728` | `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:1712` | PASS |
| 4 a later commit needs a new answer | `test_should_refuse_cf401_when_the_record_names_another_sha` (existing) | same file `:611` | PASS |
| 4 the PO re-asks at a moved head | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` | `test_po_skill_plan_approval.py:113` | PASS |

Rerun of twelve node ids at `f617615`: `12 passed in 1.62s`. No GAP in the four criteria.
The live half of AC 2 and AC 4 is TC-8.3-02, not yet run.

## 4. UAT cases `tests/uat/testcases/TC-8.3-*.md`

Three files, one scenario each, `NOT RUN`, indexed at `tests/uat/test-plan.md:513-515`.

Greps, both empty:

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.3-*.md | grep -v '  $'
$ grep -rn -- '/Users/\|/private/\|/tmp/' tests/uat/testcases/TC-8.3-*.md
```

No `kill-server`; every `send-keys` line carries `-l` except the `Enter` key. `bash -n` on every
fenced `bash`/`sh` block:

```
TC-8.3-01 block 1 exit 0
TC-8.3-01 block 2 exit 0
TC-8.3-02 block 1 exit 0
TC-8.3-02 block 2 exit 0
TC-8.3-03 block 1 exit 0
TC-8.3-03 block 2 exit 0
TC-8.3-03 block 3 exit 0
```

`TC-8.3-03` now pushes the fixture branch before `pr open`: `push -u origin plan/uat-bad-path` at
`:75` in the Given block, `celestia pr open` at `:101` in the When block. Cleanup deletes the branch
locally (`:173`) and remotely (`:174-175`).

### Defect found and fixed in place

The H1 fix left one sentence stale: after the push was added, the closing note still said "The fixture
plan was never pushed". Fixed to "The fixture plan reached only the `plan/uat-bad-path` branch, never
`staging`; the branch is deleted both locally and remotely." The `runtime.json`-keeping cleanup from
round 1 is unchanged and still correct.

Edit is in the working tree, uncommitted: `M tests/uat/testcases/TC-8.3-03-an-unwritable-path-is-refused.md`.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No request-model field | `git diff --name-only f7dafd3..f617615 -- 'runtime/celestia/modules/github_writes/models/*'` is empty | PASS |
| No new error code | `runtime/celestia/utils/error_codes.py` not in the diff; the raises use `ErrorCode.INPUT_INVALID` (`open_pr_usecase.py:125`, `:151`, `:159`) and `ROLE_NOT_ALLOWED` at `:75` | PASS |
| No design file | no file under `.ai-aftifacts/planning-artifacts/` in the diff | PASS |
| No plan schema | `*schema.json` not in the diff | PASS |
| No `_api.json` | `*_api.json` not in the diff | PASS |
| Globs still come from `plan_pr_only` | `open_pr_usecase.py:25` imports it, `:149` calls `plan_pr_only((path.as_posix(),))`; H5 added only normalisation before the call | PASS |

Changed product files are the five the round-2 report names: `open_pr_usecase.py`, its test, the
delivery test, the controller wiring test, and the skill plus its test. The round-1 spec record and
`report-build-8-3.md` are documentation.

## Unrun list

- `TC-8.3-01`, `TC-8.3-02`, `TC-8.3-03`: **NOT RUN**. The VM run is the leader's UAT phase; this
  verifier ran no case and wrote no run folder.
- AC 4's live half: the merged head is observed only by TC-8.3-02. The gate half passed.
- `## Verification` in `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md` is
  still "Not run yet". Filled after the UAT run.
- H4's merge-base choice and H6's skill text have gate tests, but no live observation; TC-8.3-01/02
  cover them only indirectly.
- `factory-lab` was found **running** at `192.168.64.50`. This verifier did not start it and did not
  stop it, because the leader owns the VM and another role may hold it. Nothing else was left running.
