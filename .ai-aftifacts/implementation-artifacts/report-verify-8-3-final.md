# Verify report — Story 8.3, final round

**Verdict: PASS.**
Target `aab13f5` (`fix(plan): require the spec file the read-back promises`), base `f7dafd3`, branch
`feat/8-3-plan-names-spec`. Independent verifier; no product code edited.
Triage under test: `triage-8-3-r2.md` J1-J5. Builder report: `report-build-8-3-r3.md`.

Work tree for the gates and the mutations: `/tmp/verify-8-3-r3` (`git worktree add`, detached at
`aab13f5`). Each mutation was applied there, the named test run, the file restored from
`/tmp/vr3bak/`; `git status --short` in that worktree is empty after the four mutations.

## 1. Four gates at `aab13f5`

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5916 passed in 359.20s (0:05:59)

$ node --test "installer/**/test_*.mjs"
ℹ tests 36
ℹ pass 36
ℹ fail 0
```

Counts match the round-3 baseline in the brief: 5,916 pytest, 36 node.

## 2. Falsification — four mutations, four red

### J1 — any file under a folder path satisfies the check

Mutation `open_pr_usecase.py:160`: `if named in head or spec in head:` → the r2 rule
`if named in head or any(entry.startswith(f"{named}/") for entry in head):`.
Test `test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories`:

```
E       Failed: DID NOT RAISE FactoryError
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:427: Failed
FAILED ...::test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories
1 failed in 17.38s
```

### J2 — a folder refusal says "commit it"

Mutation `open_pr_usecase.py:162`: `if path.suffix:` → `if True:` (the folder takes the file message).
Test `test_should_refuse_cf101_naming_the_spec_to_commit_when_the_folder_path_is_absent`:

```
E        +    where FactoryError('`.ai-aftifacts/specs/spec-reset` is the path work unit spec-reset names, and the pushed branch does not hold it; commit it and push the branch before `celestia pr open`, or correct the plan') = <ExceptionInfo ...>.value
runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:447: AssertionError
FAILED ...::test_should_refuse_cf101_naming_the_spec_to_commit_when_the_folder_path_is_absent
1 failed in 0.27s
```

### J3 — "and push" dropped from the Plan PR rule

Mutation `skills/factory-po/SKILL.md:407`: `commit and push them before` → `commit them before`.
Test `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks`:

```
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:371: AssertionError
FAILED ...::test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks
1 failed in 0.04s
```

The negative assertion still passes (the old wording is absent); the positive one dies.

### T2 — the merge uses a wrong sha

Mutation `execute_request_usecase.py`: the approval branch's `_merge_pr(pr, head, …)` →
`_merge_pr(pr, sha, …)`. Test `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it`:

```
E         + 5cb4e78364e7994b8aabab857bffb3db8a6f98e2
runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:1728: AssertionError
FAILED ...::test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it
1 failed in 1.47s
```

## 3. Acceptance criteria map at `aab13f5`

| AC (`epics.md`) | Test | File:line | Result |
| --- | --- | --- | --- |
| 1 names the `path` and the `bmad-spec` source before the ask (`:2095-2097`) | `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:349` | PASS |
| 1 same, composed body | `test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed` (2 params) | `runtime/celestia/shared/domain/rules/test_read_back.py:66` | PASS |
| 2 the head already holds the files (`:2099-2100`) | `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head` | `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:287` | PASS |
| 2 a named file absent from the pushed head | `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` | same file `:303` | PASS |
| 2 a local commit never pushed is not the head | `test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed` | same file `:322` | PASS |
| 2 a folder path without its `SPEC.md` | `test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories` | same file `:414` | PASS |
| 2 a folder path absent from the head | `test_should_refuse_cf101_naming_the_spec_to_commit_when_the_folder_path_is_absent` | same file `:434` | PASS |
| 3 an unwritable `path` is `CF101` naming it (`:2102-2103`) | `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs` | same file `:357` | PASS |
| 3 a climbing path is outside the Plan paths | `test_should_refuse_cf101_as_outside_the_plan_paths_when_the_unit_path_climbs_out` | same file `:377` | PASS |
| 3 the PO corrects the plan | skill test asserts `"Correct the plan"` | `test_po_skill_plan_approval.py:349` | PASS |
| 4 the merged commit is the approved head (`:2105-2106`) | `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it`, pinned at `:1728` | `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:1712` | PASS |
| 4 a later commit needs a new answer | `test_should_refuse_cf401_when_the_record_names_another_sha` (existing) | same file `:611` | PASS |
| 4 the PO re-asks at a moved head | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` | `test_po_skill_plan_approval.py:113` | PASS |

Rerun of eleven node ids at `aab13f5`: `11 passed in 6.04s`. No GAP in the four criteria.
The live half of AC 2 and AC 4 is TC-8.3-02, not yet run.

## 4. UAT cases

Story cases: `tests/uat/testcases/TC-8.3-*.md`, three files, one scenario each, `NOT RUN`, indexed at
`tests/uat/test-plan.md:513-515`. J4 also touched `TC-3.5-01` and `TC-6.2-02`; both were checked.

Greps on the Story cases, both empty:

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.3-*.md | grep -v '  $'
$ grep -rn -- '/Users/\|/private/\|/tmp/' tests/uat/testcases/TC-8.3-*.md
```

No `kill-server`; every `send-keys` line carries `-l` except the `Enter` key. `bash -n` on every
fenced `bash`/`sh` block, all five touched files:

```
TC-8.3-01 block 1 exit 0      TC-8.3-02 block 1 exit 0      TC-8.3-03 block 1 exit 0
TC-8.3-01 block 2 exit 0      TC-8.3-02 block 2 exit 0      TC-8.3-03 block 2 exit 0
                                                            TC-8.3-03 block 3 exit 0
TC-3.5-01 block 1 exit 0      TC-6.2-02 block 1 exit 0
TC-3.5-01 block 2 exit 0      TC-6.2-02 block 2 exit 0
TC-3.5-01 block 3 exit 0      TC-6.2-02 block 3 exit 0
                              TC-6.2-02 block 4 exit 0
```

### Pushes precede `pr open`

| Case | Push | `pr open` | Result |
| --- | --- | --- | --- |
| `TC-3.5-01` | `git -C … push -q origin plan/epic-4` at `:63` (the first part's `plan/epic-3` is pushed in the precondition at `:20`) | `:65` | PASS |
| `TC-6.2-02` | `git -C "$PO" push -q origin plan/epic-3` at `:80` | `:98` | PASS |
| `TC-8.3-03` | `zsh -lic "… push -q -u origin plan/uat-bad-path"` at `:75` | `:101` | PASS |

### `TC-8.3-03` `gh` and push lines run under `zsh -lic`

| Line | Command | Inside `zsh -lic` |
| --- | --- | --- |
| `:50` | `gh pr list …` before the call | yes |
| `:75` | `git … push -q -u origin plan/uat-bad-path` (uses the `gh` credential helper) | yes |
| `:121` | `gh pr list …` after the call | yes |
| `:174` | `git … push -q origin --delete plan/uat-bad-path` | yes |

The cleanup's local delete at `:173` is a plain `git branch -D` and needs no credentials.

### Note, not fixed

`TC-6.2-02` still names `/tmp/cfuat-37` twice (`:11`, `:24`). That is a pre-existing machine path in a
case this Story touched only to add the push; changing it is outside J4 and would alter a case the
leader may run as-is. Recorded here, not edited.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No request-model field | `git diff --name-only f7dafd3..aab13f5 -- 'runtime/celestia/modules/github_writes/models/*'` is empty | PASS |
| No new error code | `runtime/celestia/utils/error_codes.py` not in the diff; the raises use `ErrorCode.INPUT_INVALID` (`open_pr_usecase.py:125`, `:151`, `:164`, `:169`) and `ROLE_NOT_ALLOWED` at `:75` | PASS |
| No design file | no file under `.ai-aftifacts/planning-artifacts/` in the diff | PASS |
| No plan schema | `*schema.json` not in the diff | PASS |
| No `_api.json` | `*_api.json` not in the diff | PASS |
| Globs still come from `plan_pr_only` | `open_pr_usecase.py:25` imports it, `:149` calls `plan_pr_only((path.as_posix(),))`; J1/J2 added only the folder and message branches | PASS |

Product files changed across the Story: `open_pr_usecase.py`, its test, the delivery test, the two
construction-site tests, `read_back.py` and its test, the PO skill and its test, `runner_app.py`. The
rest is documentation and the UAT cases.

## Unrun list

- `TC-8.3-01`, `TC-8.3-02`, `TC-8.3-03`: **NOT RUN**. The VM run is the leader's UAT phase; this
  verifier ran no case and wrote no run folder.
- AC 4's live half: the merged head is observed only by TC-8.3-02. The gate half passed.
- `## Verification` in `.ai-aftifacts/implementation-artifacts/spec-8-3-plan-names-the-spec.md` is
  still "Not run yet". Filled after the UAT run.
- J4's two regressions (`TC-3.5-01`, `TC-6.2-02`) are static-checked here; they were last observed
  passing before the pushed-tip check, and the next UAT run is their re-observation.
- `factory-lab` was found **running** at `192.168.64.50`. This verifier did not start it and did not
  stop it, because the leader owns the VM and another role may hold it. Nothing else was left running.
