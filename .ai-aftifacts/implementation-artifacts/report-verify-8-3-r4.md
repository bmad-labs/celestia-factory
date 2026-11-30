# Verify report — Story 8.3, round 4 (final)

**Verdict: PASS.**
Target `f165d04` (`fix(plan): a quick unit must hold the SPEC.md its read-back promises`), base
`f7dafd3`, branch `feat/8-3-plan-names-spec`. Independent verifier; no product code edited.
Builder report: `report-build-8-3-r4.md`.

Work tree for the gates and the mutations: `/tmp/verify-8-3-final` (`git worktree add`, detached at
`f165d04`). Each mutation was applied there, the named test run, the file restored from
`/tmp/vr4bak/opu.py`; `git status --short` in that worktree is empty after the three mutations.

## 1. Four gates at `f165d04`

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5919 passed in 355.22s (0:05:55)

$ node --test "installer/**/test_*.mjs"
ℹ tests 36
ℹ pass 36
ℹ fail 0
```

Counts match the round-4 baseline in the brief: 5,919 pytest, 36 node.

## 2. Falsification — three mutations, three red

### K1 — any named file accepted for a quick unit

Mutation `open_pr_usecase.py:161`: `if wanted in head:` → `if named in head or wanted in head:`.
Test `test_should_refuse_cf101_naming_the_spec_when_a_quick_unit_names_another_file`:

```
                wanted = named if named.endswith("SPEC.md") else f"{named}/SPEC.md"
                if named in head or wanted in head:
                    continue
E       Failed: DID NOT RAISE FactoryError
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:464: Failed
FAILED ...::test_should_refuse_cf101_naming_the_spec_when_a_quick_unit_names_another_file
1 failed in 0.17s
```

The fixture holds `stories.yaml` at the unit path; under the r3 rule that is enough, so the PR opens.
The test is the one that decides the Story.

### K2 — the message picked from `path.suffix` again

Mutation `open_pr_usecase.py:160`: `wanted = named if named.endswith("SPEC.md") else f"{named}/SPEC.md"`
→ `wanted = named if path.suffix else f"{named}/SPEC.md"`.
Test `test_should_name_the_spec_file_when_the_unit_path_is_a_dotted_folder`:

```
E        +    where FactoryError('`.ai-aftifacts/specs/spec-v1.2` is the spec work unit spec-reset names, and the pushed branch does not hold it; commit that file and push the branch before `celestia pr open`, or correct the plan') = <ExceptionInfo ...>.value
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:484: AssertionError
FAILED ...::test_should_name_the_spec_file_when_the_unit_path_is_a_dotted_folder
1 failed in 15.67s
```

A dotted folder (`spec-v1.2`) has suffix `.2`, so the suffix rule names the folder and never its
`SPEC.md`.

### K3 — the project-flow presence check skipped

Mutation `open_pr_usecase.py:169`: `if named in head or any(entry.startswith(f"{named}/") for entry in head):`
→ `if True:`.
Test `test_should_refuse_cf101_naming_the_epics_path_when_a_project_unit_path_is_absent`:

```
E       Failed: DID NOT RAISE FactoryError
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:499: Failed
FAILED ...::test_should_refuse_cf101_naming_the_epics_path_when_a_project_unit_path_is_absent
1 failed in 16.33s
```

The quick branch's `SPEC.md` rule no longer stands in for a project unit.

## 3. Acceptance criteria map at `f165d04`

| AC (`epics.md`) | Test | File:line | Result |
| --- | --- | --- | --- |
| 1 names the `path` and the `bmad-spec` source before the ask (`:2095-2097`) | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:349` | PASS |
| 1 same, composed body | `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed` (2 params) | `runtime/celestia/shared/domain/rules/test_read_back.py:66` | PASS |
| 2 the head already holds the files (`:2099-2100`) | `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head` | `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:287` | PASS |
| 2 a local commit never pushed is not the head | `test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed` | same file `:322` | PASS |
| 2 a folder path without its `SPEC.md` | `test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories` | same file `:414` | PASS |
| 2 a quick unit that names another file holds no `SPEC.md` | `test_should_refuse_cf101_naming_the_spec_when_a_quick_unit_names_another_file` | same file `:452` | PASS |
| 2 a dotted folder names its `SPEC.md` in the refusal | `test_should_name_the_spec_file_when_the_unit_path_is_a_dotted_folder` | same file `:471` | PASS |
| 3 an unwritable `path` is `CF101` naming it (`:2102-2103`) | `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs` | same file `:357` | PASS |
| 3 a project unit whose path the head lacks is refused | `test_should_refuse_cf101_naming_the_epics_path_when_a_project_unit_path_is_absent` | same file `:489` | PASS |
| 3 the PO corrects the plan | skill test asserts `"Correct the plan"` | `test_po_skill_plan_approval.py:349` | PASS |
| 4 the merged commit is the approved head (`:2105-2106`) | `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it`, pinned at `:1728` | `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:1712` | PASS |
| 4 a later commit needs a new answer | `test_should_refuse_cf401_when_the_record_names_another_sha` (existing) | same file `:611` | PASS |
| 4 the PO re-asks at a moved head | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` | `test_po_skill_plan_approval.py:113` | PASS |

Rerun of ten node ids at `f165d04`: `10 passed in 1.63s`. No GAP in the four criteria.
The live half of AC 2 and AC 4 is TC-8.3-02, not yet run.

Observation, not a defect under any criterion: for a quick unit whose `path` is a non-`SPEC.md` file
(`…/stories.yaml`), the refusal names `…/stories.yaml/SPEC.md`, a path that cannot exist. The same
message ends with "or correct the plan", and K1's purpose is the refusal, so this is wording only.

## 4. UAT cases

Story cases: `tests/uat/testcases/TC-8.3-*.md`, three files, one scenario each, `NOT RUN`, indexed at
`tests/uat/test-plan.md:513-515`. J4's two cases `TC-3.5-01` and `TC-6.2-02` were checked with them.

Greps on the Story cases, both empty:

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.3-*.md | grep -v '  $'
$ grep -rn -- '/Users/\|/private/' tests/uat/testcases/TC-8.3-*.md tests/uat/testcases/TC-3.5-01-*.md tests/uat/testcases/TC-6.2-02-*.md
```

No `kill-server`; every `send-keys` line carries `-l` except the `Enter` key; the pushes in
TC-3.5-01, TC-6.2-02 and TC-8.3-03 still precede their `pr open`, and TC-8.3-03's `gh` and push lines
still run under `zsh -lic` (unchanged since round 3; the r4 diff touches no case). `bash -n` on every
fenced `bash`/`sh` block, all five files:

```
TC-8.3-01 block 1 exit 0      TC-8.3-02 block 1 exit 0      TC-8.3-03 block 1 exit 0
TC-8.3-01 block 2 exit 0      TC-8.3-02 block 2 exit 0      TC-8.3-03 block 2 exit 0
                                                            TC-8.3-03 block 3 exit 0
TC-3.5-01 block 1 exit 0      TC-6.2-02 block 1 exit 0
TC-3.5-01 block 2 exit 0      TC-6.2-02 block 2 exit 0
TC-3.5-01 block 3 exit 0      TC-6.2-02 block 3 exit 0
                              TC-6.2-02 block 4 exit 0
```

Pre-existing, not fixed: `TC-6.2-02` names `/tmp/cfuat-37` twice (`:11`, `:24`). It predates this
Story and J4 did not add it; editing it would change a case the leader may run as-is.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No request-model field | `git diff --name-only f7dafd3..f165d04 -- 'runtime/celestia/modules/github_writes/models/*'` is empty | PASS |
| No new error code | `runtime/celestia/utils/error_codes.py` not in the diff; the raises use `ErrorCode.INPUT_INVALID` (`open_pr_usecase.py:125`, `:151`, `:164`, `:172`) and `ROLE_NOT_ALLOWED` at `:75` | PASS |
| No design file | no file under `.ai-aftifacts/planning-artifacts/` in the diff | PASS |
| No plan schema | `*schema.json` not in the diff | PASS |
| No `_api.json` | `*_api.json` not in the diff | PASS |
| Globs still come from `plan_pr_only` | `open_pr_usecase.py:25` imports it, `:149` calls `plan_pr_only((path.as_posix(),))`; r4 split the presence rule by flow and did not copy a glob | PASS |

## Unrun list

- `TC-8.3-01`, `TC-8.3-02`, `TC-8.3-03`: **NOT RUN**. The VM run is the leader's UAT phase; this
  verifier ran no case and wrote no run folder.
- AC 4's live half: the merged head is observed only by TC-8.3-02. The gate half passed.
- `## Verification` in `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md` is
  still "Not run yet". Filled after the UAT run.
- `TC-3.5-01` and `TC-6.2-02`: static-checked only; their live re-observation is the next UAT run.
- `factory-lab` was found **running** at `192.168.64.50`. This verifier did not start it and did not
  stop it, because the leader owns the VM and another role may hold it. Nothing else was left running.
