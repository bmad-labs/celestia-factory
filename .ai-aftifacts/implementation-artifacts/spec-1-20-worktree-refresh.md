---
title: '1.20 Refresh a shared Role worktree at start'
type: 'bugfix'
created: '2026-11-09'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'b416e547c62b2ff5cc246282eabaf497e006d8cf'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/git.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `StartFactoryUseCase._prepare_work_clone` resets `work/staging/` on every start but makes each
shared Role worktree only once, so `work/po` and the others keep the `main` of their first creation. In the
2026-11-09 UAT `work/po` sat at `9446dbb` while `main` was `5f8b584`, and the PO read a skill with no
interviews step.

**Approach:** after the existing "make it when absent" step, reset a Role worktree to `origin/staging` when
it holds no uncommitted change and no commit that `origin/staging` lacks. When it holds either, leave it
untouched, log at warning, and open health problem `worktree-stale:<role>` naming the path and the blocker.
A later start that resets it cleanly closes that problem.

## Boundaries & Constraints

**Always:** an Agent commit and a dirty tree are never dropped; `staging/` keeps its reset, its read-only
mode and its temporary write grant, exactly as they are; the reset uses `GitApi` only; the health problem
key is `worktree-stale:<role>`; the start still succeeds when a worktree is stale.

**Never:** no `designs/` edit; no new command, record kind, schema, error code or config key; no change to
`staging/` ordering or to `_launch_shared_agents`; no reset of a worktree the start did not find clean and
contained in `origin/staging`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| CLEAN_BEHIND | worktree clean, `HEAD` is an ancestor of `origin/staging` | `reset_hard` to `origin/staging`; problem closed | N/A |
| CLEAN_CURRENT | worktree clean, `HEAD` equals `origin/staging` | no git write; problem closed | N/A |
| DIRTY | worktree holds 1+ changes | worktree untouched, warning, problem `worktree-stale:<role>` names the path and the count | start continues |
| OWN_COMMIT | worktree clean, `HEAD` has a commit `origin/staging` lacks | worktree untouched, warning, problem names the path and the 7-char SHA | start continues |
| ABSENT | Role folder missing | `worktree_add_detached` on `origin/staging` | N/A |

</frozen-after-approval>

## Round 2 plan (fix round on `fix/1-20-worktree-refresh`, base `9e8f2e7b`)

Source: `triage-1-20-r1.md` rows A1-A9, BH6; decisions 6-8 in `epic-1-close-decisions.md`.
Frozen intent above stays. "A commit `origin/staging` lacks" now means: lacks as a SHA **and** is not
the head of a PR the runner merged (squash-merge writes a new SHA).

**A1 mechanism: the runner's own merge record.** `ExecuteRequestUseCase._done` appends `request.done` to
`requests.jsonl` with `outside_key: "merge:<pr>:<sha>"` after every PR merge (`execute_request_usecase.py:2330`,
`:880-1022`). `<sha>` is the head the Agent asked to merge, and the runner merges with `--match-head-commit <sha>`.
A worktree `HEAD` is held by `origin/staging` when it equals `origin/staging`, is its ancestor, or is
an ancestor-or-equal of a recorded merged `<sha>` (`GitApi.merge_base(worktree, sha, HEAD) == HEAD`).
No new port method. Records read lazily, only when the ancestor test fails; an unreadable log or a
missing object keeps the worktree (safe side). Rejected: patch-id (a content guess; fails when the squash
changes the diff context) and `for-each-ref --contains` (a pushed, unmerged branch would count as held).

**BH6 accepted inside A1:** call `worktree_detach` before `reset_hard`, so a named branch the Agent left
checked out keeps its commits.

## Code Map (round 2)

- `start_factory_usecase.py` `_refresh_role_worktree`/`_stale_worktree`: contained test gains the merge record; whole body guarded by `except FactoryError` (A4); skip a Role in `live_roles` (A3); remedy per blocker (A7); `worktree_add_detached` branch removes the problem (A8); `_prepare_work_clone(pin)` returns `{role: blocker}`.
- `_launch_shared_agents` and the refresh share one `_live_roles(pin)` helper (same test: `agents(pin)` live session or held lock).
- `_check_skills`: per-Role loop pairs `factory-<role>` needs with `work/<role>` (deferred-work.md:541); `CF614` text names the stale blocker (A5, via `role_skill_message(..., blocker)` in `shared/domain/rules/skill_check.py`).
- Tests: `test_start_factory_usecase.py` (real git), `test_skill_check.py`.

## Tasks (round 2)

- [x] Red-first tests for A1/A2, A3, A4 (two), A5, A6, A7, A8, A9 (three), BH6; run on base, record the failures.
- [x] Implement A1-A8, BH6, deferred-work pairing.
- [ ] Gates, review round 2 with three lenses, patch, report.

## Code Map (round 1)

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:207` -- `_prepare_work_clone`; the Role loop gains one `_refresh_role_worktree` call per existing worktree. `staging/` lines stay as they are.
- `runtime/celestia/shared/domain/apis/git_api.py` -- port used unchanged: `status`, `ref_sha`, `merge_base`, `reset_hard`, `worktree_add_detached`. No port addition was needed.
- `runtime/celestia/shared/domain/repositories/health_problem_repository.py` -- `add(key, message, now)` and `remove(key)`; `JsonHealthProblemRepository` keeps `since` on a repeat.
- `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` -- the case file; its local `FakeHealth` gains `add`/`remove`, `_real_target` takes `health`, and the five named cases run on real git repos.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` -- add the five named cases -- they are the contract; four failed before the fix.
- [x] `runtime/celestia/modules/control/usecases/start_factory_usecase.py` -- add `_refresh_role_worktree`, `_stale_worktree`, the `now` callable and `STALE_WORKTREE_PROBLEM`; call the refresh for an existing Role worktree -- one place decides the reset and one place writes the problem.

**Acceptance Criteria:**
- Given a clean Role worktree behind `origin/staging`, when the start runs, then its `HEAD` equals `origin/staging` and no problem is open.
- Given a Role worktree with an uncommitted change, when the start runs, then it keeps its `HEAD` and its file, and `worktree-stale:<role>` names the path and the change count.
- Given a Role worktree with a commit `origin/staging` lacks, when the start runs, then it keeps that commit, and the problem names the path and the 7-char SHA.
- Given the stale problem is open and the Agent's work is gone, when a later start runs, then the worktree resets and the problem is closed.

## Implementation Notes

- `GitApi.merge_base(path, base, head)` answers "`HEAD` is contained in `origin/staging`": the merge base of the two is `HEAD` exactly when `HEAD` is an ancestor. That one call replaces a would-be `is_ancestor` port method.
- The `now` callable joins the constructor with the same default the other control use cases use (`lambda: datetime.now(UTC)`), so `runner_app.py` needs no change.
- A missing `HEAD` or `origin/staging` SHA (a worktree git cannot read) is treated as a blocker, not as a clean tree.
- The absent-worktree path does not close a stale problem: only a real reset closes it.

## Design Notes

**Design gap, for `bmad-correct-course`:** `designs/04-egress-api/git.md:26` says the Role worktree row is
`git worktree add --detach <work>/<role> origin/staging`, **only when absent**. This Story makes an existing
clean worktree follow `origin/staging` too, because a worktree stuck at the `main` of its first creation
gave the Agents a stale Blueprint and stale skills. The row should read "when absent, then reset on each
start unless the worktree holds uncommitted changes or a commit `origin/staging` lacks; health problem
`worktree-stale:<role>` otherwise". No design file was edited in this build.

**Planning gap, for the leader:** `epics.md` holds no Story 1.20 (it ends at Story 1.19) and
`sprint-status.yaml` has no `1-20` key, so this spec and `TC-1.20-01` carry the acceptance criteria. A
build never edits `epics.md`, so the entry and the sprint key are the leader's to add.

## Verification

**Gates**, run on `feat/1-20-worktree-refresh` over the working tree, 2026-11-09:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1086 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5751 passed, 0 failed. 5 of them are new in this Story |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**Falsification.** Before the fix, the five named cases were run against the unmodified use case: 4 failed
(`reset`, `dirty`, `unpushed commit`, `remove the problem`) and 1 passed (`missing worktree`, which the old
code already did). `test_should_move_staging_and_add_only_missing_role_worktrees_when_the_work_clone_exists`
kept passing with `refs` added to its `FakeGit`, so it still holds the "existing worktree, no add" rule.

**AC to test.**

| AC | Seam | Named tests | Gap |
| --- | --- | --- | --- |
| 1 | `_refresh_role_worktree` reset branch | `test_should_reset_a_clean_role_worktree_to_staging_when_the_start_runs` | none |
| 2 and 3 | `_stale_worktree` | `test_should_leave_a_dirty_role_worktree_and_open_the_stale_problem_when_the_start_runs`, `test_should_leave_a_worktree_with_an_unpushed_commit_when_the_start_runs` | none |
| 4 | `_health.remove` on a clean reset | `test_should_remove_the_stale_problem_when_a_later_start_resets_the_worktree` | none |
| 5 | `worktree_add_detached` path | `test_should_create_a_missing_role_worktree_on_staging_when_the_start_runs` | none |

**UAT**, case `TC-1.20-01`, indexed in `tests/uat/test-plan.md`. It has not run: no VM run was made for this
Story.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-1.20-01` | a clean `work/po` advances to the current `origin/staging` after `celestia start`; a dirty one stays, records `worktree-stale:po`, and the summary names it | PENDING |

**Not verified.** No VM run, so the two legs of `TC-1.20-01` are unproved on a real Factory home.
`sprint-status.yaml` has no `1-20` key and `epics.md` has no Story 1.20: the leader owns both.

**Manual checks:**
- `registry/health.json` after a dirty start: one entry, key `worktree-stale:po`, message with the path
- `git -C ~/.celestia/<repo>/work/po rev-parse HEAD` after a clean start: equals `origin/staging`
