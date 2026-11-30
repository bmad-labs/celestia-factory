# Verify report — Story 8.3, the plan names the spec

**Verdict: PASS.**
Target `11f6009` (`feat(plan): name the spec the PO writes, and refuse a path the plan cannot carry`),
base `f7dafd3`, branch `feat/8-3-plan-names-spec`. Independent verifier; no product code edited.

Work tree for the gates and the mutations: `/tmp/verify-8-3` (`git worktree add`, detached at
`11f6009`). Every mutation was applied there, the named test run, and the file restored from a
backup; `git status --short` in that worktree is empty after the four mutations.

## 1. Four gates at `11f6009`

Run from `/tmp/verify-8-3`:

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5904 passed in 360.32s (0:06:00)

$ node --test "installer/**/test_*.mjs"
ℹ tests 36
ℹ pass 36
ℹ fail 0
```

Counts match the baseline in the brief: 5,904 pytest, 36 node. The builder's report says the same
counts at the same commit.

## 2. Falsification — four mutations, four red tests

Each mutation was the smallest edit that removes the behaviour, applied to a copy of the committed
file in `/tmp/verify-8-3`, then restored.

### (a) Path check accepts a path outside AD-23's Plan row

Mutation `open_pr_usecase.py:121`: `if plan_pr_only((unit.path,)) is not None:` → `if False:`.

```
$ pytest "...::test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs" -q
>       with pytest.raises(FactoryError) as raised:
E       Failed: DID NOT RAISE FactoryError
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:322: Failed
FAILED ...::test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs
1 failed in 0.22s
```

### (b) "The path must be in the head" check skipped

Mutation `open_pr_usecase.py:128`: `if unit.path not in head:` → `if False:`.

```
$ pytest "...::test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path" -q
>       with pytest.raises(FactoryError) as raised:
E       Failed: DID NOT RAISE FactoryError
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:302: Failed
FAILED ...::test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path
1 failed in 0.24s
```

### (c) `**The spec**` section dropped

Mutation `read_back.py:38`: `if spec_paths:` → `if False:`.

```
$ pytest runtime/celestia/shared/domain/rules/test_read_back.py -q
runtime/celestia/shared/domain/rules/test_read_back.py:75: ValueError
FAILED ...::test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed[True-`bmad-spec` comes from `.claude/skills/bmad-spec/`]
FAILED ...::test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed[False-BMAD is not installed in this repo]
2 failed, 5 passed in 0.03s
```

### (d) A project-kind unit enters the spec part

Mutation `open_pr_usecase.py:86`: `if unit.flow == QUICK_FLOW` → `if True`.

```
$ pytest "...::test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one" -q
E           - `.ai-aftifacts/planning-artifacts/epics.md`...
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:389: AssertionError
FAILED ...::test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one
1 failed in 0.20s
```

The seventh test is the one the builder added in deviation 2. It is the only test that dies on the
`QUICK_FLOW` filter, so the deviation is justified by a mutation, not by preference.

## 3. Acceptance criteria map at `11f6009`

| AC (`epics.md`) | Test | File:line | Result |
| --- | --- | --- | --- |
| 1 names the `path` and the `bmad-spec` source before the ask (`:2095-2097`) | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:348` | PASS |
| 1 same, composed body | `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed` (2 params) | `runtime/celestia/shared/domain/rules/test_read_back.py:66` | PASS |
| 2 the head already holds the files (`:2099-2100`) | `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head` | `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:274` | PASS |
| 2 the head missing a named file is refused | `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` | same file `:290` | PASS |
| 3 an unwritable `path` is `CF101` naming it (`:2102-2103`) | `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs` | same file `:309` | PASS |
| 3 the PO corrects the plan | same skill test as AC 1, asserts `"Correct the plan"` in `### The Plan PR` | `test_po_skill_plan_approval.py:348` | PASS |
| 4 the merged commit is the approved head (`:2105-2106`) | `test_should_refuse_cf401_when_the_record_names_another_sha` (existing) | `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:611` | PASS |
| 4 a later commit needs a new answer | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` (existing) | `test_po_skill_plan_approval.py:113` | PASS |

Rerun of those eight node ids at `11f6009`: `8 passed in 1.03s`.

No GAP in the four criteria. AC 2's "no later commit is needed for the spec alone" is the
head-absence rule plus the skill's commit sentence; the live half is TC-8.3-02, not yet run.
AC 4 carries no new code, which matches the plan's "no duplicate gate test".

## 4. UAT cases `tests/uat/testcases/TC-8.3-*.md`

Three files, one scenario in each (`### TC-8.3-0n`), `NOT RUN`, indexed at
`tests/uat/test-plan.md:513-515`.

Greps, both empty:

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.3-*.md | grep -v '  $'
$ grep -rn -- '/Users/\|/private/\|/tmp/' tests/uat/testcases/TC-8.3-*.md
```

Every `Given`/`When`/`Then`/`And` line ends with two spaces; no machine path appears. `$PROJECT_ROOT`
and `$RUN_DIR` are defined and used in all three cases. No `kill-server`. `send-keys` lines all carry
`-l` (TC-8.3-01 `:99`, TC-8.3-02 `:70`, TC-8.3-03 `:107`); the only other `send-keys` line is the
`Enter` key. `bash -n` on every fenced `bash`/`sh` block:

```
TC-8.3-01 block 1 exit 0
TC-8.3-01 block 2 exit 0
TC-8.3-02 block 1 exit 0
TC-8.3-02 block 2 exit 0
TC-8.3-03 block 1 exit 0
TC-8.3-03 block 2 exit 0
TC-8.3-03 block 3 exit 0
```

### Defect found and fixed in place

`TC-8.3-03` cleanup deleted the whole registry:
`rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" ...`. That removes `registry/runtime.json`,
which `current-situation-epic-8.md` and TC-8.1-01 say must stay: a launchd plist pins the tree the
runner booted with, so a later `celestia start` reuses the old runner. Fixed to mirror TC-8.1-01:
remove `locks/`, `doorbell/`, `env/` and the five named records, keep `runtime.json`, with the reason
in a comment.

Second, smaller fix: the "Given" comment said the writable-path rule "is the only rule that can
refuse it". The fixture path is also absent from the head, so the globs rule is only the first rule
that refuses it. Comment corrected; the check order makes the assertion unchanged.

Edit is in the working tree, uncommitted: `M tests/uat/testcases/TC-8.3-03-an-unwritable-path-is-refused.md`.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No request-model field | `git diff --name-only f7dafd3..11f6009 -- 'runtime/celestia/modules/github_writes/models/*'` is empty | PASS |
| No new error code | `runtime/celestia/utils/error_codes.py` not in the diff; the raise uses `ErrorCode.INPUT_INVALID` (`open_pr_usecase.py:123`, `:130`) | PASS |
| No design file | no file under `.ai-aftifacts/planning-artifacts/` in the diff | PASS |
| No plan schema | `*schema.json` not in the diff; `factory-plan.yaml` schema untouched | PASS |
| No `_api.json` | `*_api.json` not in the diff | PASS |
| Globs come from `plan_pr_only`/AD-23, not copied | `open_pr_usecase.py:25` imports `PLAN_INDEX, plan_pr_only`; `:121` calls `plan_pr_only((unit.path,))`. `plan_pr_only.py:17-34` holds the tuple. The only spec-like string in the use case is the human message at `:125`, not used as logic | PASS |

Changed files are the 14 the plan names: the spec record, `runner_app.py`, two construction-site
tests, `open_pr_usecase.py` and its test, `read_back.py` and its test, the PO skill test, the PO
skill, the test plan and the three TCs.

## Unrun list

- `TC-8.3-01`, `TC-8.3-02`, `TC-8.3-03`: **NOT RUN**. The VM run is the leader's UAT phase; this
  verifier ran no case and wrote no run folder.
- AC 4's live half: the merged head is observed only by TC-8.3-02. The gate half passed.
- `## Verification` in `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md` is
  still "Not run yet". Filled after the UAT run.
- `factory-lab` was found **running** at `192.168.64.50` when this report was written. This verifier
  did not start it and did not stop it, because the leader owns the VM and another role may hold it.
  Nothing else was left running by this verification.
