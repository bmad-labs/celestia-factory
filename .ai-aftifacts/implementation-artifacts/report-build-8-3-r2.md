# Build report — Story 8.3, round 2

**Branch**: `feat/8-3-plan-names-spec`, base `f7dafd3`  
**Fix commit**: `f6176154f1a4c80d4cb92b8c268d3e8b0293610e` —
`fix(plan): check the pushed head, and refuse a plan the head does not hold`  
**Previous head**: `4258f06` (build report r1), product head `11f6009`  
**Triage**: `.ai-aftifacts/implementation-artifacts/triage-8-3-r1.md`, H1-H6 and T1-T3.  
**Phase**: implement only. No VM run; the UAT cases stay `NOT RUN`.

## Per id

| id | What changed | Where |
| --- | --- | --- |
| H1 | The check reads the pushed head, not local `HEAD`: `head_ref = f"origin/{request.branch}"` feeds both the plan read and `ls_tree`. | `open_pr_usecase.py:86-95` |
| H2 | `_units_at` returns `None` for a commit with no plan text; `_head_units` answers `CF101` naming `PLAN_INDEX` and the ref. Only `_fork_units` degrades to "no units". | `open_pr_usecase.py:120-143` |
| H3 | `_bmad_installed` is gone. The flag is `BMAD_SKILL in head`, read from the same `ls_tree` of the pushed head, so the body states a fact about the tree the User approves and the absent branch is exercised by every default fixture. | `open_pr_usecase.py:36`, `:95` |
| H4 | The base side is `merge_base(origin/staging, head_ref)`, the commit the merge gate reads (`_merge_base`), not the `origin/staging` tip. | `open_pr_usecase.py:131-136` |
| H5 | The path is normalised once by `_plan_path` (PurePosixPath: `./` and a trailing `/` gone), an absolute path or a `..` segment is refused as "not a Plan path", and a path the head holds nothing at is accepted when a file sits under it (a folder), with the message "holds neither it nor a file under it". | `open_pr_usecase.py:145-169`, `:201-203` |
| H6 | `## Plan`'s summary now names the unit `path` and the `bmad-spec` source; the retry comment posts "your summary and your gaps" and states that the runner's two parts stay in the body. | `SKILL.md:72-76`, `:451-459` |
| T1 | `_plan_files` keys the plan and the held files on the pushed ref (`origin/plan/epic-2`); `fork` is FakeGit's default merge base and `staging` its tip. A `HEAD:` key is now only what an unpushed commit adds. | `test_open_pr_usecase.py:40-77` |
| T2 | The Plan merge test pins the SHA the gate merges: `merge[2]` equals the branch's approval commit, that commit differs from the pre-approval head, and `git show <sha>:<PLAN_INDEX>` holds `approved_by`. | `test_execute_request_usecase.py:1726-1730` |
| T3 | G3, G5, G6, G7 and G8 each gained their assertion (see the test table). | `test_open_pr_usecase.py`, `test_po_skill_plan_approval.py` |

Supporting edits the fix needed, not in the triage:

- `test_github_writes_controller.py:15-35`: the wiring test's `FakeGit` now carries a plan at the pushed ref
  and at the merge base, because a Plan PR with no plan at the head is refused (H2).
- `_target` defaults `files` to `_plan_adds_nothing()`, so a test that opens a plan PR without stating a
  plan still opens one; four older plan tests keep their bodies unchanged.
- `test_po_skill_plan_approval.py:225-236`: the retry-comment test asserts the new sentence, because H6
  changed the text it read.
- `tests/uat/testcases/TC-8.3-03-an-unwritable-path-is-refused.md`: the fixture branch is pushed before
  `celestia pr open`, because the check now reads the pushed tip; without a push the case would answer
  `CF101` for the missing plan instead of the bad path. Cleanup already deletes the branch locally and
  remotely. The verifier's uncommitted edit to this case is kept and committed with it.

No error code, request field, design file, plan schema or `_api.json` change. The symbolic-link row is not
fixed.

## Tests, before and after

| Run | pytest | node |
| --- | --- | --- |
| `11f6009` | 5,904 | 36 |
| `f617615` | **5,914** | **36** |

+10 cases: eight new tests, two of them parametrized twice. The four gates, pasted:

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5914 passed in 358.59s (0:05:58)

$ node --test "installer/**/test_*.mjs"
ℹ tests 36
ℹ pass 36
ℹ fail 0
```

## Mutation per test

Each mutation was applied to the committed file, the named test run, and the file restored from a copy in
`/tmp/r2-backup` (not `git restore`: the work was uncommitted when the first mutation ran).

| Test | File:line | Mutation | Result |
| --- | --- | --- | --- |
| `test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head` | `test_open_pr_usecase.py:287` | `bmad_installed = BMAD_SKILL in head` → `True` | red: the body then claims BMAD is installed (G1) |
| `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` | `:303` | `if named not in head and not any(...)` → `if False` | red (proven in r1; the r2 head-ref mutation also kills it) |
| `test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed` | `:321` | `head_ref = f"origin/{request.branch}"` → `"HEAD"` | red (H1, T1) |
| `test_should_refuse_cf101_naming_the_plan_when_the_pushed_head_holds_no_plan[None]`, `[   \n]` | `:340` | `if units is None:` → also `return []` | red, both params (H2) |
| `test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs` | `:356` | `plan_pr_only(...) is not None` → `False` | red (kept from r1, re-run) |
| `test_should_refuse_cf101_as_outside_the_plan_paths_when_the_unit_path_climbs_out` | `:376` | `or ".." in path.parts` → `or False` | red (H5: the message becomes the absence one) |
| `test_should_read_a_unit_path_the_head_holds_under_another_spelling[./…]` | `:401` | `named = path.as_posix()` → `named = unit.path` | red (H5: `./` no longer matches the tree) |
| `test_should_read_a_unit_path_the_head_holds_under_another_spelling[.ai-aftifacts/specs/spec-reset]` | `:401` | `not any(entry.startswith(f"{named}/") ...)` → `and True` | red (H5: a folder path can never be in `ls_tree -r`) |
| `test_should_name_the_bmad_spec_folder_when_the_repo_installs_it` | `:413` | `bmad_installed = BMAD_SKILL in head` → `False` | red (H3) |
| `test_should_name_only_the_added_unit_when_staging_already_holds_another` | `:428` | `_affected_units` returns every head unit (r1 mutation) | red; the id-only compare stays green here because the ids differ, which is why the G3 test below exists |
| `test_should_name_the_unit_again_when_the_plan_moves_its_path` | `:443` | compare by `unit.id` only | red (G3) |
| `test_should_check_the_merge_base_not_the_staging_tip_when_staging_holds_the_unit` | `:459` | `fork = merge_base(...)` → `fork = REMOTE_STAGING_BRANCH` | red (H4) |
| `test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit` | `:477` | every head unit affected (r1 mutation) | red (kept) |
| `test_should_refuse_cf101_naming_the_second_path_when_the_second_added_unit_is_absent` | `:491` | `for unit in units:` → `units[:1]` | red (G5) |
| `test_should_name_both_added_quick_units_when_the_plan_adds_two` | `:510` | `spec_paths = tuple(...)[:1]` | red (G6) |
| `test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one` | `:525` | `unit.flow == QUICK_FLOW` → `True` | red (kept) |
| `test_should_merge_and_stamp_the_new_unit_when_its_decision_record_names_it` | `test_execute_request_usecase.py:1712` | `_merge_pr(pr, head, …)` → `_merge_pr(pr, sha, …)` | red at `:1728` (`merge[2] != approval`) (T2) |
| `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` | `test_po_skill_plan_approval.py:349` | delete step 3's "Commit every file the plan names, `SPEC.md` included, before the PR opens" | red (G7) |
| same | same | delete "do not ask the User again for a path the plan got wrong" | red (G8) |
| same | same | restore the `## Plan` summary to "every work unit and Story" | red (H6) |
| `test_should_name_the_comment_fields_when_the_plan_pr_already_exists` | `:225` | `text` (your summary and your gaps) → (the new read-back) | red (H6) |

## Not fixed, with the reason

| Finding | Reason |
| --- | --- |
| Symbolic-link `path` (blind hunter low 6) | Triage rules it out; a tracked symlink is a blob in `ls-tree`, so no case can tell it from a regular file without a second checkout. |
| Base plan unreadable or invalid (F7, blind hunter low 8) | Not triaged. `_fork_units` degrades a missing or blank base plan to "no units" as H2 asks, but a base plan that fails the schema still raises `CF610`. The gate's `_merge_base` reads the same plan, so the message names the plan either way. A separate change should catch it if the leader wants a Soft base. |
| Two affected quick units with one `path` (F5) | Not triaged; `read_back` prints the path twice. No product rule forbids it (`plan_problem` has no repeated-path rule), and adding one is a plan-schema-adjacent change. |
| Project unit `path` absent from the head (blind hunter low 11) | Not triaged. The same code path is covered for quick units; a project unit's path is `epics.md`, and no fixture refusal case exists. |
| `TC-8.3-02` asserts `stories.yaml` (blind hunter low 12) | The runner checks the unit `path`, not its folder's other files; the case proves a PO-skill rule on top of AC 2. Not triaged, and changing the case now would change what the leader runs. |
| `find_pr` after the refusal hides an open PR (F10) | Not triaged; AC 3 wants the refusal before the lookup so a retry opens nothing. |
| `flow` outside the `(id, path)` key (blind hunter low 9) | Not triaged. A unit that changes flow without changing id or path is not named again; the gate's `stay_refusal` reads the unit, so a mismatch is refused at merge, not at open. |

## Smell check on this diff

- **Long Method**: `execute` grew four lines and one comment; the work sits in five named private methods.
  No.
- **Duplicated Code**: `_head_units` and `_fork_units` both call `_units_at`, which is the one read.
  No.
- **Primitive Obsession**: `bmad_installed: bool` still travels into `read_back` (accepted in r1). The new
  `head: Sequence[str]` is a path list, not a domain type; a wrapper would serve one caller.
- **Dead Code**: `_bmad_installed` and `HEAD` are removed, not deprecated.
