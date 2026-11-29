# Build report — Story 8.3, round 4

**Branch**: `feat/8-3-plan-names-spec`, base `f7dafd3`  
**Fix commit**: `f165d04bc16addc8b09624f131db2ea000031ac4` —
`fix(plan): a quick unit must hold the SPEC.md its read-back promises`  
**Previous head**: `b75effe` (r3 report), product head `aab13f5`  
**Phase**: implement only. No VM run; the UAT cases stay `NOT RUN`.

## Per row

| id | What changed | Where |
| --- | --- | --- |
| K1 | A quick unit must hold its `SPEC.md` in the pushed head: `wanted = named if named.endswith("SPEC.md") else f"{named}/SPEC.md"`, and only `wanted in head` accepts. A plan whose `path` is `.ai-aftifacts/specs/spec-reset/stories.yaml` is now refused, so the body's "the PR already holds the `SPEC.md` it wrote" is true of the approved head. | `open_pr_usecase.py:157-167` |
| K2 | `path.suffix` no longer picks the message. The quick-unit refusal names the file the read-back promises (`<path>/SPEC.md` for a folder, `<path>` for a `SPEC.md`), so a dotted folder `spec-v1.2` is told to commit `spec-v1.2/SPEC.md` and never "commit the folder". | `open_pr_usecase.py:162-167` |
| K3 | A project-flow unit's `path` is checked for presence on its own branch of the rule: the path, or a file under it. The quick branch's stricter `SPEC.md` rule no longer stands in for it. | `open_pr_usecase.py:169-176` |

Supporting edits: the file-half refusal test asserts "commit that file" (K2's single message), and the
folder-absent test asserts the new sentence shape. No error code, request field, design file or schema
change.

## Tests, before and after

| Run | pytest | node |
| --- | --- | --- |
| `aab13f5` | 5,916 | 36 |
| `f165d04` | **5,919** | **36** |

+3: `test_should_refuse_cf101_naming_the_spec_when_a_quick_unit_names_another_file` (K1),
`test_should_name_the_spec_file_when_the_unit_path_is_a_dotted_folder` (K2),
`test_should_refuse_cf101_naming_the_epics_path_when_a_project_unit_path_is_absent` (K3). The four gates,
pasted:

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5919 passed in 347.91s (0:05:47)

$ node --test "installer/**/test_*.mjs"
ℹ tests 36
ℹ pass 36
ℹ fail 0
```

## Mutations

Each mutation was applied to the committed file, the named test run, and the file restored from
`/tmp/r4-uc.py`, never `git restore` (the work was uncommitted).

| Test | File:line | Mutation | Result |
| --- | --- | --- | --- |
| `test_should_refuse_cf101_naming_the_spec_when_a_quick_unit_names_another_file` | `test_open_pr_usecase.py:452` | `if wanted in head:` → `if named in head or wanted in head:` (the r3 acceptance) | red (K1) |
| `test_should_name_the_spec_file_when_the_unit_path_is_a_dotted_folder` | `:471` | quick message names `named if path.suffix else wanted` (the r3 suffix guess) | red (K2) |
| `test_should_refuse_cf101_naming_the_epics_path_when_a_project_unit_path_is_absent` | `:489` | project presence check `if named in head or any(...)` → `if True` | red (K3) |

Unchanged tests that the new rule also serves, re-run green: the folder that holds `SPEC.md`
(`another_spelling` second param), the `./`-prefixed `SPEC.md`, the stories-only folder, the
committed-but-not-pushed file, and the project unit whose path is held
(`test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one`).

## Not fixed

Nothing from this round. The two "Not fixed" rows of the r2 triage (E2 glob remedy, E3 "is not in"
wording) remain as triaged and are untouched.

## Smell check on this diff

- **Long Method**: `_refuse_unwritable_paths` is 30 lines with three refusals, each a distinct shape
  (Plan row, quick spec, project path). Splitting them would move one `if` behind a name.
- **Primitive Obsession**: `named.endswith("SPEC.md")` is a string test on the Plan row's own file name.
  A type would carry one bit for one caller.
- **Duplicated Code**: the two presence refusals share a remedy clause, not a subject; a builder for both
  would take four parameters. Accepted.
- **Dead Code**: the `path.suffix` branch is replaced, not kept.
