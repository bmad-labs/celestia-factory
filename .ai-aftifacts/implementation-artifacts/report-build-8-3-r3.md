# Build report — Story 8.3, round 3

**Branch**: `feat/8-3-plan-names-spec`, base `f7dafd3`  
**Fix commit**: `aab13f5a6a2719e8700783446fe8fb697ab3d329` —
`fix(plan): require the spec file the read-back promises`  
**Previous head**: `4201c16` (r2 report), product head `f617615`  
**Triage**: `.ai-aftifacts/implementation-artifacts/triage-8-3-r2.md`, J1-J5.  
**Phase**: implement only. No VM run; the UAT cases stay `NOT RUN`.

## Per id

| id | What changed | Where |
| --- | --- | --- |
| J1 | A folder `path` now needs `<path>/SPEC.md` in the pushed head. The check is `named in head or spec in head`, so `stories.yaml` alone no longer satisfies it, and the read-back's "the PR already holds the `SPEC.md` it wrote" is true of the approved head. | `open_pr_usecase.py:156-159` |
| J2 | The refusal branches on the path: a file path says "`<path>` … does not hold it; commit it and push the branch"; a folder path says "`<folder>` is the folder … holds no `<folder>/SPEC.md`; commit that file and push the branch". `PurePosixPath.suffix` chooses the branch, and a spec folder id can hold no dot (`spec-[a-z0-9-]+`), so the file half never takes a folder. | `open_pr_usecase.py:160-172` |
| J3 | `### The Plan PR` says "commit and push them before you run `celestia pr open`. It reads the pushed head, so a commit the push never carried leaves the PR refused." Step 3 says "Commit and push every file the plan names". | `SKILL.md:407-410`, `:453-454` |
| J4 | `TC-3.5-01` second part pushes `plan/epic-4` after the branch is created; `TC-6.2-02` pushes `plan/epic-3` after the fix-Story commit. Both are local bare origins, so a plain `git push` is enough. | `TC-3.5-01:62-63`, `TC-6.2-02:79-80` |
| J5 | `TC-8.3-03` runs the Given push and the cleanup's remote delete under `zsh -lic`, the shape `TC-8.2-03:114` uses, so `gh`'s credential helper resolves in the guest. | `TC-8.3-03:73-75`, `:173-175` |

The verifier's uncommitted `TC-8.3-03` wording edit is kept and committed with this change.

Supporting edits: the G7 assertion moved from "Commit every file …" to "Commit and push every file …"
(`test_po_skill_plan_approval.py:373-376`), because J3 changed the sentence it reads, and the file-half
refusal test gained `assert "commit it" in raised.value.message` (`test_open_pr_usecase.py:318`) for J2.

No error code, request field, design file, plan schema or `_api.json` change. The two "Not fixed" rows
(E2 glob remedy, E3 "is not in" wording) are untouched.

## Tests, before and after

| Run | pytest | node |
| --- | --- | --- |
| `f617615` | 5,914 | 36 |
| `aab13f5` | **5,916** | **36** |

+2: `test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories` (J1) and
`test_should_refuse_cf101_naming_the_spec_to_commit_when_the_folder_path_is_absent` (J2). The four gates,
pasted:

```
$ uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

$ uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5916 passed in 353.69s (0:05:53)

$ node --test "installer/**/test_*.mjs"
ℹ tests 36
ℹ pass 36
ℹ fail 0
```

## Mutations

Each mutation was applied to the committed file, the named test run, and the file restored from
`/tmp/r3-backup`, never `git restore` (the work was uncommitted).

| Test | File:line | Mutation | Result |
| --- | --- | --- | --- |
| `test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories` | `test_open_pr_usecase.py:414` | `named in head or spec in head` → `named in head or any(entry.startswith(f"{named}/") …)` (the r2 folder rule) | red (J1) |
| `test_should_refuse_cf101_naming_the_spec_to_commit_when_the_folder_path_is_absent` | `:434` | the folder message "commit that file" → "commit it" | red (J2 folder half) |
| `test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path` | `:303` | the file message "commit it" → "commit the file" | red (J2 file half) |
| `test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks` | `test_po_skill_plan_approval.py:349` | "commit and push them before" → "commit them before" | red (J3) |
| same | same | delete "It reads the pushed head, so a commit the push never carried leaves the PR refused." | red (J3) |
| same | same | step 3 "Commit and push every file" → "Commit every file" | red (J3) |

The two unchanged tests that the J1/J2 code also serves were re-run green: the folder param of
`test_should_read_a_unit_path_the_head_holds_under_another_spelling` (a folder that holds `SPEC.md`) and
`test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed`.

J4 and J5 change UAT case text, not a test, so no mutation reddens them. They were checked by `bash -n` on
every fenced block of the three touched cases (9 blocks, all exit 0) and by reading that each push precedes
the `celestia pr open` call it feeds.

## Not fixed

| Finding | Reason |
| --- | --- |
| E2, the refusal remedy for an unpushed commit or a glob path | J2 fixes the folder half of the message and the file half now says "commit it and push the branch". A glob path that names no single file is a plan-writing error the read-back covers; a third message variant would invent a rule no criterion asks for. |
| E3, "is not in" reads oddly when the index is present but blank | The refusal names the plan index, so the User sees which file is wrong. A wording pass over every refusal belongs to the CLI's own Story. |

## Smell check on this diff

- **Long Method**: `_refuse_unwritable_paths` grew one branch and one local; it is 26 lines with two
  refusals. No.
- **Duplicated Code**: the two refusal strings share their remedy clause but not their subject; a helper
  that builds both would take five parameters to save two lines. No.
- **Primitive Obsession**: `path.suffix` decides file versus folder. The plan's id and path shapes make the
  two disjoint, so a type would add nothing. Accepted.
- No Dead Code: the r2 folder rule was replaced, not kept beside the new one.
