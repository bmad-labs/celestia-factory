# Verification report: Story 1.20

Verifier: `verifier-1-20` (Opus 5.5, effort medium). Branch `verify/1-20`. SHA tested: `51aba0f6` on `fix/1-20-worktree-refresh` (base `9e8f2e7b`).

## Gates at `51aba0f6`

| Command | Result |
| --- | --- |
| `ruff format --check` | 1188 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7603 passed, 0 failed (882 s) |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

## Falsification

Copy: `git archive 51aba0f6` into the scratchpad folder `.../scratchpad/mut`. Script: `.../scratchpad/tools/mutate.py`. Each mutant runs `test_start_factory_usecase.py`, `test_merge_record.py` and `test_skill_check.py` (122 tests), then the file is restored.

| Mutant | Change | Red | Red tests (sample) |
| --- | --- | --- | --- |
| M1 | `_held_by_staging`: any non-ancestor HEAD counts as held | 6 | `..._unpushed_commit_...`, `..._pushed_commit_alone_when_no_merge_was_recorded`, `..._commit_came_after_the_merged_head`, `..._record_only_says_already_merged` |
| M2 | drop the live-Role skip (`if role in running`) | 3 | `..._agent_session_is_live` (2), `..._running_agent_when_its_worktree_lacks_a_named_skill` |
| M3 | drop the per-worktree `FactoryError` catch in the refresh | 2 | `..._git_cannot_write_the_worktree`, `..._worktree_is_not_registered` |
| M4 | never remove the problem on create | 1 | `test_should_close_the_stale_problem_when_the_start_creates_the_worktree` |
| M5 | drop the `FactoryError` catch on the create step | 1 | `..._a_role_folder_is_not_a_worktree` |
| M6 | count an "already merged" record as a merged head | 2 | `..._record_only_says_already_merged`, `test_should_answer_none_when_the_record_proves_no_merge[record5]` |
| M7 | no `worktree_detach` before the reset | 1 | `test_should_leave_a_named_branch_and_detach_the_worktree_when_the_start_resets_it` |
| M8 | `CF614` message drops the stale note | 2 | `..._stale_worktree_lacks_a_named_skill`, `..._running_agent_...` |
| M9 | every Role checks every Role's needs | 1 | `test_should_check_each_role_needs_in_its_own_worktree_only` |
| M10 | ancestor check inverted | 15 | AC 1, AC 2, AC 4 tests |

10 of 10 mutants killed.

**Red-first re-run.** Copy `.../scratchpad/redfirst`: tests at `51aba0f6`, `start_factory_usecase.py` and `skill_check.py` from `9e8f2e7b`. Result: 14 failed, 101 passed. Every row the builder marks "failed on base" is in the 14 (A1 squash ×2, A3 ×2, A4 ×3, A5 ×2 plus the rule test, A7, A8, BH6, deferred `:541`). The builder reported 11; the 3 extra are R2 tests (`a_role_folder_is_not_a_worktree`, `running_agent_...`, the stale-note rule test) added after that count.

## AC map

Tests in `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` unless named.

| AC / row | Test (file:line) |
| --- | --- |
| AC 1 clean resets | `test_should_reset_a_clean_role_worktree_to_staging_when_the_start_runs` `:1011` |
| AC 2 uncommitted | `test_should_leave_a_dirty_role_worktree_and_open_the_stale_problem_when_the_start_runs` `:1027`; staged file `:1210` |
| AC 2 unmerged commit | `test_should_leave_a_worktree_with_an_unpushed_commit_when_the_start_runs` `:1046`; pushed, unmerged `:1152` |
| AC 3 missing worktree | `test_should_create_a_missing_role_worktree_on_staging_when_the_start_runs` `:1084` |
| AC 4 later reset | `test_should_remove_the_stale_problem_when_a_later_start_resets_the_worktree` `:1067` |
| A1/A2 squash merge | `:1119` squash-merged commit, `:1136` commits before the merged head; neighbours `:1152`, `:1169`, `:1427`; rule `shared/domain/rules/test_merge_record.py` |
| A3 live Agent | `:1249`, `:1267` |
| A4 git failure | `:1280` (`index.lock`), `:1298` (unregistered), `:1461` (folder is not a worktree) |
| A5 `CF614` names the stale worktree | `:1318`, `:1479`; `test_skill_check.py:280` |
| A6 already at staging closes the problem | `:1185` |
| A7 one remedy per blocker | `:1402` |
| A8 create removes the problem | `:1197` |
| A9 test gaps | unreadable HEAD `:1374`, unreadable `origin/staging` `:1388`, missing worktree skips reset `:1354`, staged file `:1210` |
| BH6 detach | `:1226` |
| deferred `:541` per-Role needs | `:1337` |
| unreadable requests log | `:1442` |

Deferrals: both builder deferrals are in `deferred-work.md` (`:558` User-merged PRs, `:561` batch `rev-list`), each with a blocker and an unblock condition.

## UAT

Harness gate: Control YES (real `celestia` CLI and launchd runner in the guest GUI session, `git`), Observation YES (git refs, worktree files, `registry/health.json`, runner log). VM `factory-lab`, headless. Home: demo home (leader decision B). UAT Runners: Sonnet 5.5, effort low; attempts 3 and 4 used fresh sessions, attempt 2 reused the attempt-1 session.

Case fixes before the run: VG6 (no "AC 5"; parts cite AC 1+3, AC 2, AC 4), VG7 (AC 3 via a removed `work/review-lead`; unmerged-commit case via `work/architect`), squash-merged step added (Part C), harness gate stated, demo home named in the preconditions.

| Case | Result | Evidence |
| --- | --- | --- |
| TC-1.20-01 Part A (AC 1, AC 3) | PASS | `tests/uat/run/2026-12-17-02/evidence/tc-12001-*-a.*` |
| TC-1.20-01 Part B (AC 2) | PASS | `tests/uat/run/2026-12-17-02/evidence/tc-12001-*-b.*` |
| TC-1.20-01 Part C (AC 4, squash merge) | PASS | `tests/uat/run/2026-12-17-02/evidence/tc-12001-*-c.*`, `tc-12001-pr.json` |

I re-read the evidence and re-checked in the guest: heads equal `origin/staging` where expected, both stale messages carry path, blocker and remedy, PR #223 merge commit `391a7fcd` does not contain `6547e3f7` as an ancestor, and branch `uat/1-20-squash` answers 404.

Stand-in: Part C seeds the `request.done` `merge:223:<sha>` record by hand. The run does not observe the runner writing it.

Attempts 1 to 3 failed on the case, never on the product: a stale `main` in the demo checkout, a precondition that ignored `celestia stop` booting the launchd job out, and one start where two are needed to load a new deploy. Attempt 4's first Part C try lost `:r` to zsh; the case now uses `${ARCH_SHA}`. The first try is still useful: with no merge and no record, `worktree-stale:architect` stayed open. Details, timings, Agent actions and every SHA changed: `tests/uat/run/2026-12-17-02/summary.md`.

State left: demo home on runtime `5fc765b9`, worktrees at `391a7fcd`, `staging` `0d59bae0` → `391a7fcd`, `main` `1d748d12` → `83ba593f`; launchd job loaded; VM off.

Process note: I updated `tests/uat/test-plan.md` with a short Python replace, not the edit tool.

## Verdict

**PASS.** Four gates green at `51aba0f6`. 10 of 10 mutants killed; red-first holds (14 new tests fail on base). Every AC and triage row A1 to A9 has a named test. Both deferrals are recorded with blocker and unblock. TC-1.20-01 passes AC 1 to AC 4 on the VM, with one stand-in (the seeded merge record).
