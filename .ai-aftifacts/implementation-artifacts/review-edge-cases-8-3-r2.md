# Edge cases hunter — Story 8.3, round 2

Target: `git diff 11f6009..f617615` on `feat/8-3-plan-names-spec`. Lens: `edge-case-hunter`; scope is the
diff hunks and the callees they reach (`git_cli_api`, `plan_pr_only`, `read_back`, `YamlPlanRepository`,
the PO skill). No edits made. Each finding below was reproduced against the real use case with the
project's fakes, not read off the source only.

## Counts

| Severity | Count |
| --- | --- |
| HIGH | 1 |
| MEDIUM | 1 |
| LOW | 2 |
| Total | 4 |

## Corner answers

| Corner | Answered? | Where |
| --- | --- | --- |
| A branch with no remote ref yet | Yes, with the right message | `_head_units` reads `origin/<branch>`, gets no text, refuses `CF101` "commit the plan and push the branch"; `merge_base` on the absent ref returns `None` (`git_cli_api.py:217-220`), so no `CF000` from `ls_tree` |
| A branch whose remote ref is behind the local one | Yes in behaviour, no in remedy | the file in `HEAD` only is refused; the message says "commit it", which the PO already did — F3 |
| Plan index absent at the base, present at the head | Yes | `_fork_units` returns `[]` for a base with no plan text, so every head unit is affected and named; reproduced: one unit opens and is listed |
| Folder `path` with exactly one file | **No** | F1 — any file under the folder passes, and the body then says the PR holds `SPEC.md` |
| `..` inside a glob that matches | Yes | `".." in path.parts` runs before `plan_pr_only`, so `.ai-aftifacts/specs/../planning-artifacts/epics.md` is refused as "not a Plan path" |
| A normalised path that no longer matches the plan's own text | Yes, harmless | `named` differs from `unit.path` only by `./` and a trailing `/`; the refusal names the plan's raw text in the first rule and the normalised text in the second, and `head` holds the normalised one |
| A fix-Story PR that adds no unit | Yes | affected units `[]` → no path check, no spec part, plan still required at the head; pinned at `test_open_pr_usecase.py:477` |
| A glob metacharacter in `path` (`.ai-aftifacts/specs/*/SPEC.md`) | Refused, dead-end remedy | refused as "holds neither it nor a file under it", which no commit can satisfy — same message defect as F3 |
| Two units, one folder one file | Yes | both named, folder without its trailing slash; reproduced |
| A blank plan file at the head | Refused, wrong reason | F4 — the message says the index "is not in" the ref |

## Findings

| # | Sev | Location | Trigger | Fix |
| --- | --- | --- | --- | --- |
| F1 | HIGH | `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:157` | A quick unit whose `path` is its spec folder (AD-6 "a quick-flow spec folder") opens the Plan PR when the head holds only `stories.yaml` or `.memlog.md`; `read_back` then tells the User "the PR already holds the `SPEC.md` it wrote", and AC 2 ("`SPEC.md` included") is false in the head the User approves | Require the spec itself for a folder: `needed = named if PurePosixPath(named).suffix else f"{named}/SPEC.md"`, then `if needed not in head: raise CF101`; keep the one-file floor only for a project unit. Add the case `held=(".ai-aftifacts/specs/spec-reset/stories.yaml",)` next to `test_open_pr_usecase.py:401`, which today knows only the `SPEC.md` spelling |
| F2 | MEDIUM | `skills/factory-po/SKILL.md:407` | "The branch must already hold every file the plan names, `SPEC.md` included: commit them before you run `celestia pr open`" — the check now reads the pushed tip, so a PO that follows this section alone commits, pushes nothing, and is refused; step 3 (`:451`) is the only line that says push | Say it in the section the PR step points at: "commit them **and push the branch** before you run `celestia pr open`" |
| F3 | LOW | `open_pr_usecase.py:160-162` | "commit it before `celestia pr open`, or correct the plan" is unactionable for the committed-but-unpushed spec file that `test_open_pr_usecase.py:321` pins, impossible for a folder path, and impossible for a glob path | Name the real remedies: "commit it and push the branch" for a file, "commit a file under it and push the branch" for a folder |
| F4 | LOW | `open_pr_usecase.py:126` | A plan file that is present at the head but blank (the `"   \n"` parameter of `test_open_pr_usecase.py:340`) draws "`…factory-plan.yaml` is not in `origin/<branch>`", so the PO looks for an absent file that is already pushed | Split the two: "`…` is not in `<ref>`" when `file_at` is `None`, "`…` in `<ref>` holds no plan text" when the text is blank |

F2 and F3 are one trap with two owners: the skill the PO follows, and the refusal it reads when it
follows it. Both must change; either one alone leaves the loop.

## Verified, no finding

- The pushed-tip read: a spec committed and not pushed is refused, and `origin/<branch>` is the ref
  `celestia push` updates (`git_cli_api.py:197-198` pushes `HEAD:refs/heads/<branch>` on `origin`).
- `merge_base` and `file_at` return `None` on a git failure instead of raising (`git_cli_api.py:217-220`,
  `:245-247`), so the missing-base and missing-ref corners do not surface as `CF000`.
- `_refuse_unwritable_paths` runs before `find_pr`, so a refusal never comes after GitHub was written to.
- `bmad_installed = BMAD_SKILL in head` states a fact about the tree the User approves; the path
  `.claude/skills/bmad-spec/SKILL.md` is the one this repo installs.
- `is_absolute`, the `..` rule and `plan_pr_only` agree: no traversal escapes the Plan row.
- Every caller of `OpenPrUseCase(` is unchanged; `ls_tree` and `_refuse_unwritable_paths` signatures fit
  their call sites.

## Deletion check

`_bmad_installed` and the module constant `HEAD` are removed, not deprecated. The behaviour they carried
(the `bmad-spec` source sentence) is re-established from the head list. Nothing orphaned; no reference to
either symbol remains in `runtime/`, `tests/` or `skills/`.

## Claims check

The build report's fix claims hold: H1 reads `origin/<branch>`, H2 refuses a head with no plan text, H4
compares against `merge_base(origin/staging, head_ref)`, H5 normalises once and refuses `..`, H6 changed
the retry text. H5's claim — "a path the head holds nothing at is accepted when a file sits under it" — is
accurate and is the defect in F1.
