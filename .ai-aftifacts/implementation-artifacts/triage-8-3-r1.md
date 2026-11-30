# Triage — Story 8.3, round 1

Head: `11f6009` on `feat/8-3-plan-names-spec`, base `f7dafd3`.
Sources: `report-verify-8-3.md`, `review-blind-hunter-8-3-r1.md`,
`review-edge-cases-8-3-r1.md`, `review-verification-gap-8-3-r1.md`.

The verifier passed the AC map, and the reviewers then found that the check which makes criterion 2
true reads the wrong ref. Fix these before any UAT.

## Product

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| H1 | high | `open_pr_usecase.py:119` | The "files are in the head" check reads the **local** worktree `HEAD`, not the pushed tip, so a commit made after the push passes and the PR head still lacks `SPEC.md` — the FR-42 defect the Story removes | Compare the file set at `origin/<request.branch>` (or the PR head ref), not local `HEAD`. A local commit that was never pushed must fail the check |
| H2 | medium | `open_pr_usecase.py:115` | A missing or empty `factory-plan.yaml` at the head is read as "no units", so no spec section, no `CF101`, and an unplanned Plan PR opens — while `YamlPlanRepository` refuses the same file | Refuse `CF101` naming the plan index when the head holds no plan text. Only the **base** ref may degrade to "no units" |
| H3 | medium | `open_pr_usecase.py:135` `_bmad_installed` | It tests the PO worktree, so the body can state "BMAD is not installed" about the wrong repo, and no use-case test drives the `False` branch (G1: `return True` keeps all 27 green) | Test the product repo the branch belongs to, and add a use-case test for the absent branch |
| H4 | medium | `open_pr_usecase.py:110-111` | The base side compares against a stale `origin/staging`, so a unit `staging` has already merged is named as changed and can refuse `CF101` | Compare against the PR's base or the merge-base, as `_merge_plan` does |
| H5 | medium | `open_pr_usecase.py` path check | `file_at` returns `None` on any git failure, so a broken base ref reads as "no unit"; a trailing `/`, `./` or `..` passes the glob and then fails the raw membership test; a folder `path` can never appear in `ls_tree -r`, so "commit that file" is a dead end | Normalise the path once (strip `./` and a trailing `/`), refuse `..`, and for a folder require at least one file under it. Say "commit a file under `<path>`" when the path is a folder |
| H6 | medium | `skills/factory-po/SKILL.md:73`, `:404` vs `:453` | The summary line still asks only for units and Stories, and `:404` says "do not write either part" while the retry comment says otherwise | Name the `path` and the `bmad-spec` source in the summary line, and make `:404` consistent with the retry |

## Tests

| id | Finding | Fix |
| --- | --- | --- |
| T1 | G2: `FakeGit.files` keys only `HEAD:`, so an unpushed commit cannot be made red | H1's test must use a ref key for the pushed branch, and a second case where local `HEAD` has the file and the pushed ref does not |
| T2 | G4: `_merge_pr(pr, sha, …)` can change to the wrong sha with all 251 delivery tests green | Pin the merge sha in the criterion-4 test |
| T3 | G8, G3, G5, G6, G7: `(id, path)` id-only compare, `units[:1]`, `spec_paths[:1]`, the missing "do not ask again", and the deleted step-3 commit copy are green | One assert each |

## Not fixed

| Finding | Reason |
| --- | --- |
| Symbolic-link paths | A symlink inside the plan globs resolves to a real file in the head; `git ls-tree` reports the blob, so the check is already about the tracked path, not the link. No case can tell the two apart without a second checkout |
| Low wording nits in the three reviewer reports | The six above are the ones that decide behaviour; wording follows them |

## Round rule

H1 and H2 decide the Story: with H1 the wrong head passes, with H2 a missing plan opens a PR. After the
fix: gates, the mutants, and a fresh round of the three lenses, because production code changed.
