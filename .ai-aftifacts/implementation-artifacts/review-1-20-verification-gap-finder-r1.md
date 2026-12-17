# Story 1.20 review, round 1: Verification Gap Finder

Commit under review: `18ad4d9d`. State checked: `705544b1`. Scratch copy: `git archive 705544b1`, deleted at the end.

Baseline at `705544b1`: `test_start_factory_usecase.py` 73 passed. The Story's tests are unchanged by later commits except that the file grew (Stories 9-x, talk, auth). Their names and bodies match `18ad4d9d`.

## AC-to-test map

Test file: `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py`. Code: `start_factory_usecase.py:361-395` (`_refresh_role_worktree`, `_stale_worktree`).

| AC (`epics.md:838-856`) | Test | Line |
| --- | --- | --- |
| 1. Clean worktree resets to `origin/staging` | `test_should_reset_a_clean_role_worktree_to_staging_when_the_start_runs` | 1007 |
| 2a. Uncommitted change: left alone, `worktree-stale:po` names the worktree | `test_should_leave_a_dirty_role_worktree_and_open_the_stale_problem_when_the_start_runs` | 1023 |
| 2b. Commit `origin/staging` lacks: left alone, problem opened | `test_should_leave_a_worktree_with_an_unpushed_commit_when_the_start_runs` | 1042 |
| 3. Missing worktree is created on `origin/staging` | `test_should_create_a_missing_role_worktree_on_staging_when_the_start_runs` (real git, line 1080); fake-git order in `...when_every_check_passes` (175) and `...add_only_missing_role_worktrees...` (450) | 1080 |
| 4. Later start resets, problem removed | `test_should_remove_the_stale_problem_when_a_later_start_resets_the_worktree` | 1063 |
| `staging/` unchanged | `test_should_move_staging_and_keep_role_work_when_started_again` | 745 |

All use real git repos (`_started_home`, line 994). Good: no fake hides the reset.

## Mutants

Run in the scratch copy, each against the whole file (73 tests).

| # | Mutant | Red tests | Result |
| --- | --- | --- | --- |
| M1 | skip dirty check (`changes = []`) | 745, 1023, 1063 | 3 failed. Caught. |
| M2 | never remove the problem | 1063 | 1 failed. Caught. |
| M3 | reset despite an unpushed commit (merge-base check `if False`) | 1042 | 1 failed. Caught. |
| M4 | remove the problem only when a reset ran (not when `HEAD == origin/staging`) | none | 73 passed. **Survives.** See VG1. |
| M5 | never reset (`reset_hard` replaced by `pass`) | 1007, 1063 | 2 failed. Caught. |
| M6 | drop the unreadable-SHA guard (`if False`) | none | 73 passed. **Survives.** See VG3. |
| M7 | wrong problem key (`worktree-stale`) | 1023, 1042, 1063 | 3 failed. Caught. |
| M8 | refresh also runs right after `worktree_add_detached` (remove `continue`) | 6 tests red | Caught. The failures are fake-git order tests and Lab tests, not a Role-worktree test (1080 stays green). See VG4. |

The skipped-dirty, never-removed and unpushed-commit mutants named in the brief all go red.

## Findings

### VG1 — medium — test: CLEAN_CURRENT never closes a stale problem

`start_factory_usecase.py:386`: `        self._health.remove(problem)`

Gap: the spec matrix row CLEAN_CURRENT (`HEAD == origin/staging`, "problem closed") has no test. Test 1063 always moves `staging` between the two starts, so it only reaches the `reset_hard` branch. M4 (remove inside the `if`) passes all 73 tests. The user case: the Agent's own commit was merged into `staging` and the worktree already sits on it, or the Agent discards its work while `staging` did not move. The health problem would stay open forever, and `celestia status` would show a false warning.

Suggested test: `test_should_remove_the_stale_problem_when_a_later_start_finds_the_worktree_already_at_staging`. Arrange: `_started_home`, write a file, start (problem opens), delete the file. Do not push to `main`. Act: start. Assert: `health.problems() == []`, `HEAD` unchanged.

### VG2 — low — test: AC 4 wording "after the Agent commits its work" is covered only by deleting a file

`test_start_factory_usecase.py:1063-1077`: `(home / "work/po/plan.md").unlink()`

Gap: the AC says the Agent commits, then the next start resets. The test removes an uncommitted file instead. The path "own commit now contained in `origin/staging`" (`merge_base == head`, `head != staging`) is not tested. Test 1042 only covers the commit that `staging` lacks.

Suggested test: commit in `work/po`, start (stale), push that same commit to `origin/staging`, start again. Assert: `HEAD == staging`, no problem.

### VG3 — low — test: unreadable HEAD or `origin/staging` branch has no test

`start_factory_usecase.py:377`: `        if head is None or staging is None:`

Gap: M6 survives. Without the guard, `head != staging` runs `merge_base(...) != None` and reaches the "commit that origin/staging lacks (head[:7])" path, or crashes on `head[:7]` when `head` is `None`. Suggested test: a fake git whose `ref_sha` returns `None`; assert the problem opens with "cannot read" and no `reset_hard` call.

### VG4 — low — test: "missing worktree" test does not prove the refresh is skipped

`test_start_factory_usecase.py:1080`: `def test_should_create_a_missing_role_worktree_on_staging_when_the_start_runs`

Gap: M8 passes this test. The fake-git order tests (175, 450) do catch the mutant, but only by accident of exact call lists. Acceptable. Suggested: none required.

### VG5 — low — test: staged (`A`) and untracked files count as dirty, but only an untracked file is tested

`git_cli_api.py:214` uses `--untracked-files=all`, so an untracked file blocks the reset. Test 1023 uses an untracked file, so this is covered. A tracked-modified file is not tested. Low risk: same branch (`if changes`).

### VG6 — low — UAT: AC numbers do not exist

`TC-1.20-01...md:32`: `Story 1.20 AC 1 and 5`. Also line 76 `AC 2, 3 and 4` and line 3 `acceptance criteria 1 to 4`. `epics.md` has 4 ACs; there is no AC 5. The ACs are: 1 reset, 2 stale, 3 missing worktree, 4 later reset. Part A should cite AC 1; Part B AC 2 and 4 (the cleanup proves AC 4, not AC 3). Line 3 also says "write the entry before the run", which is leftover planning text from before `epics.md` got Story 1.20.

### VG7 — low — UAT: AC 3 and the unpushed-commit case are not in the UAT

No part creates a missing worktree (AC 3) or a worktree with an own commit (AC 2b). Unit tests cover both on real git, so no gap in coverage overall. Suggest a Note line that says so, or a Part C.

### VG8 — low — design: `designs/04-egress-api/git.md:26` still says "only when absent"

Quoted: `| Role worktree | `git worktree add --detach <work>/<role> origin/staging`, only when absent; ...`. Code resets on every start. The spec (Design Notes) named this as a `bmad-correct-course` item. UAT "Design Ref" points at that row, so it cites a row that disagrees with the case. Check whether the correction was made after `705544b1`; at `705544b1` it was not.

## UAT case check (`TC-1.20-01-a-clean-worktree-follows-staging-and-a-dirty-one-stays.md`, at `705544b1`)

- Names and key: `worktree-stale:po` matches `STALE_WORKTREE_PROBLEM` (`start_factory_usecase.py:73`). Message text `was not reset to origin/staging` and `uncommitted change` match `_stale_worktree` and the count/noun code. OK.
- Paths: `registry/health.json`, `secrets/app-token`, `logs/runner.err.log` (`runner_commands.py:79`), `work/<role>`, `gate` all exist in the code. `Agents running:` matches `start_factory_usecase.py:189`. OK.
- Summary check: the headline ends with `Health problems: <message>.` (presenter `of`), so the grep count 1 in `start-b.out` is correct. Part A count 0 is correct.
- Part B "runner log warns... `1` or more" matches `logger.warning(message)`; the runner writes it to `runner.err.log`. OK.
- `AGENTS.md` section 9 format: Given/When/Then/And lines end with two spaces (verified, all `<SP2>` present); `$PROJECT_ROOT`, `$PRODUCT_ROOT`, `$RUN_DIR` used, no machine path; priority, design ref, preconditions, cleanup present. The Part B cleanup is real and proves AC 4. Part A has no cleanup block: it leaves `uat-12001.md` on `main`, and the Notes say so on purpose. Acceptable; a heading "Cleanup: none" would be clearer.
- Gaps: VG6, VG7, VG8. Status says PENDING (not run), consistent with `tests/uat/test-plan.md`.
- Harness gate (section 9): the case runs on the VM and the preconditions say so. It does not state the harness gate sentence. Low.

## Verdict

PASS with findings: 0 high, 1 medium (VG1), 7 low (VG2-VG8). Every AC has a test, and 6 of 8 mutants go red. The medium gap is a surviving mutant for the CLEAN_CURRENT row of the spec matrix.
