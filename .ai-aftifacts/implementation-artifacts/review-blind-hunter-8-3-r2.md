# Blind Hunter review — Story 8.3, round 2

Target: `git diff 11f6009..f617615` on `feat/8-3-plan-names-spec`, with `f7dafd3..f617615` for context.
Lens: blind hunter, no spec-first reading; r2 asked what the round-1 fixes may have broken.
Model: `deepseek-v4.1-flash`, effort `high`. Date: 2026-11-29.

Read for this review: the diff, `open_pr_usecase.py` at `f617615`, `read_back.py`, `plan_pr_only.py`,
`git_api.py`, `git_cli_api.py` (`clone_local`, `push`, `merge_base`, `file_at`, `ls_tree`), `own_branch.py`,
`branches.py`, `github_writes.py`, `factory-plan.schema.json`, the r1 reports and triage, the r2 build report,
`skills/factory-po/SKILL.md`, `TC-8.3-02`, `TC-8.3-03`, `TC-3.5-01`, `TC-6.2-02`, `TC-2.11-02`,
`tests/uat/harness/story-3-7/setup.py`.

## Gates re-run (host, tree at `4201c16`, product head `f617615`)

| Gate | Result |
| --- | --- |
| `pytest runtime/celestia/modules/github_writes runtime/celestia/shared/domain/rules/test_read_back.py` | `76 passed` |
| `pytest runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` | `18 passed` |
| `pytest delivery/usecases/test_execute_request_usecase.py -k merge_and_stamp_the_new_unit` | `1 passed` |
| `ruff format --check` on the changed packages | `137 files already formatted` |
| `ruff check` on the changed packages | `All checks passed!` |

The full suite was not re-run here; the r2 report's `5914 passed` stands unverified by this review.

Real-git probe (scratch bare origin, clone, linked worktree, branch pushed as
`git push origin HEAD:refs/heads/plan/x`): `ls-tree`, `show origin/plan/x:<path>` and `merge-base` all answer
from the worktree, and the push creates/updates `refs/remotes/origin/plan/x`. H1's ref choice is sound.

## Probes, answered

| Probe | Answer |
| --- | --- |
| `origin/<branch>` when the branch is local-only | `merge_base` answers `None`, `_head_units` answers `CF101` with "commit the plan and push the branch". The message is right for a real GitHub PR, which cannot have a head that is not on the remote. The **UAT cases** that open a Plan PR on an unpushed branch were not updated — M1. |
| `origin/<branch>` when the remote ref is stale | A push from the worktree updates the remote-tracking ref (probed), and the Factory never pushes a Plan branch from another clone, so the check reads the tree GitHub opens the PR at. No defect. |
| `CF101` on a head with no plan, fix Story adding no unit | Correct for a pushed branch: the plan index is at the head whatever units changed, so a fix-Story Plan PR passes with an empty spec part (`test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit`). The failing case is the unpushed one — M1, and `TC-6.2-02` is exactly that fix-Story case. |
| Merge-base compare's cost and failure | Cost is one `merge-base` plus one `show` per open; negligible. `None` (no history, or a missing ref) degrades to "no units", which names every head unit; the gate then refuses the PR anyway (`_merge_base` → `CF402`), so no silent bad merge. No defect. |
| Normalisation changing the message a User reads | `PurePosixPath` drops `./`, `//` and a trailing `/` and keeps `..` (refused on its own). The body and the "holds neither it nor a file under it" refusal name the normalised spelling; the "not a Plan path" refusal still quotes `unit.path`, so the plan's own text is never lost. No defect. |
| `_bmad_installed` reading the head tree of the right repo | It is `ls-tree -r` of the work clone's `origin/<branch>` — the product branch the PR opens at, which is the tree the User approves. The tracked-only limit predates r2 (the PO worktree is a clone: untracked files were never visible). No defect. |

## Findings

**High: 0. Medium: 1. Low: 2.**

### Medium

1. `tests/uat/testcases/TC-3.5-01-the-read-back-opens-the-plan-pr.md:61` and
   `tests/uat/testcases/TC-6.2-02-the-po-adds-a-fix-story-by-plan-pr.md:78` — both open a Plan PR on a branch
   that is never pushed: `git -C "$FACTORY_HOME/work/po" checkout -q -b plan/epic-4` (`:61`, then `:63` runs
   `celestia pr open`), and TC-6.2-02 commits the plan but never pushes `plan/epic-3` (the story-3-7 harness
   `work()` only branches from `origin/staging`, `setup.py:188-202`). With r2 the check reads
   `origin/<branch>`, so both answer `CF101` ("`factory-plan.yaml` is not in `origin/plan/epic-4`") where they
   used to open the PR; TC-3.5-01 is a `PASS` regression case (run `2026-11-02-09`) and TC-6.2-02 is the
   Epic's own fix-Story case. Only TC-8.3-03 was updated for the pushed tip. Fix: push after the commit
   (`git -C "$PO" push origin plan/epic-3`, `git -C … push origin plan/epic-4`) and say so in both cases, and
   add a use-case test where the ref itself is missing so the refusal the cases now hit is pinned.

### Low

2. `tests/uat/testcases/TC-8.3-03-an-unwritable-path-is-refused.md:189` — `The fixture plan was never pushed`
   is false since `:74-75` pushes it to `plan/uat-bad-path`; a reader checking what reached the product repo
   gets the opposite answer. Fix: "The fixture plan reaches only `plan/uat-bad-path`, never `staging`, and the
   branch is deleted locally and remotely." Note: the working tree already carries that wording as an
   uncommitted edit made while this review ran; the finding stands against `f617615` and needs committing.

3. `tests/uat/testcases/TC-8.3-03-an-unwritable-path-is-refused.md:74-75` (and the cleanup at `:174-175`) —
   `gh auth git-credential` is invoked from a plain shell, while every other guest command that reaches `gh`
   wraps it (`TC-8.2-03-a-moved-head-is-refused.md:114` uses `zsh -lic "…"`; `current-situation-epic-8.md:33`
   says the guest needs a login shell for `gh`). The Given push then fails before `celestia pr open`, and the
   cleanup's swallowed `|| true` leaves the new remote branch behind, which the case's precondition only
   checks locally. Fix: wrap both pushes in `zsh -lic "…"` and drop `|| true` on the delete, or assert it.

## What I checked and did not report

- The local-only refusal itself: `CF101` names the ref and tells the PO to push. Right for a real PR; the
  defect is the cases, not the code.
- `_fork_units` maps "no shared history" and "the ref would not read" to the same empty base
  (`open_pr_usecase.py:131-136`). A missing `origin/staging` would name every head unit as affected, but the
  work clone fetches staging at start and the gate refuses a branch with no history (`CF402`), so no reachable
  wrong body today.
- A folder `path` passes on any file under it (`:157`); that is H5's rule as triaged, and the symlink gap is
  the triaged deferral, not a new defect.
- `read_back`'s hard-coded `.claude/skills/bmad-spec/` text and `BMAD_SKILL` in the use case are the same
  literal in two layers (Duplicated Code); it predates r2 and serves one caller each.
- TC-2.11-02 also opens a Plan PR on an unpushed, plan-less branch, but its `Then` still expects the pre-3.5
  body (no `**What I understood**`), so it was already stale before this Story and is not r2's regression.
- T2's pinned merge SHA, the new `_plan_files` ref keys and the wiring test's `PLAN_FILES` all read the same
  ref they assert; the mutation table's r2 entries match the code.

## Verdict for the leader

No high finding. Fix M1 before the UAT run: as it stands, a rerun of the Epic's regression cases answers
`CF101` and reads as a product break rather than a missing case step.
