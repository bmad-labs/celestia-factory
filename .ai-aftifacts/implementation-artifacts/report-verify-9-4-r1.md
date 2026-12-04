# Verify report r1 — Story 9.4: A setup Story reaches `main`

Verifier `verifier-9-4`, independent of the builder. Object: branch `feat/9-4-setup-story-reaches-main`,
head `52d9c01f`, base `main` at `48d90174`. One commit on the branch (`feat(9-4): send a setup Story to main`),
no `Co-Authored-By` trailer.

No product code, record or test was edited. The mutation export was a detached worktree at `52d9c01f`; it
is clean after every mutation. The one throwaway reproducer file was deleted. No merge, push, court or VM
call was made.

**Verdict: FAIL — one reachable AC3 gap (F1).** Four gates green at 6216. Seven falsifying mutations red the
test they target. AC1, AC2, AC4 and AC5 hold. AC3 holds on the clean-sync path and fails after a refused
sync that the User repairs by hand, which is the exact repair the new Escalation recommends.

## 1. Four gates

Run from the export at `52d9c01f`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1137 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6216 passed**, 0 failed, 413.78 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0`, 5.39 s |

The counts match the Story record exactly: `spec-9-4-a-setup-story-reaches-main.md:110-113` and
`report-build-9-4.md:50-53` say 1137 formatted, 6216 passed, 36 Node pass. The red-before evidence in
`spec-9-4-...md:93-104` names the dispatch assertion the fix changed, and that test now passes.

## 2. Falsifying mutations

One mutation at a time in the export; each file restored with `git checkout -- <path>`. Single test ids,
not the full suite.

| AC | Mutation | Result |
| --- | --- | --- |
| 1 | `dispatch_story_usecase.py:241`: setup starts from `_start(command.story_id)` (the claim) instead of `_main_start()` | RED — `test_should_create_a_setup_worktree_from_main_and_record_kind_setup_when_the_story_kind_is_setup` |
| 2 | `github_writes.py:153`: return `False` instead of the recorded setup branch | RED — `test_should_push_the_recorded_setup_branch_when_a_setup_storys_worktree_owns_it` |
| 3 | `protected_path.py:158`: `story_pr_offenders` returns `()` | RED — `test_should_grade_bronze_when_a_setup_pr_carries_sprint_status` |
| 3 | `sync_staging_handler.py:211`: drop the `_write_setup_done(...)` call | RED — `test_should_write_the_setup_storys_status_only_done_when_main_holds_its_merged_pr` |
| 4 | `sync_staging_handler.py:203`: drop the `_ask_to_merge(...)` call | RED — `test_should_open_one_sync_conflict_escalation_naming_the_paths_when_main_does_not_merge` |
| 4 | `execute_request_usecase.py:161`: remove `SYNC_STAGING` from `BUILT_ACTIONS` | RED — `test_should_run_the_sync_again_when_the_delivery_manager_requests_sync_staging` |
| 5 | `dispatch_story_usecase.py:234`: `setup = True` for every Story | RED — `test_should_add_the_story_worktree_from_the_claim_sha_when_a_story_is_claimed` |

Seven mutations, seven red. A variant of the AC4 mutation (a fresh `request_id` per refusal instead of one
keyed on both heads) also reds the same test: it asserts the second refusal carries `first_id`
(`test_sync_staging_handler.py:1365-1368`).

## 3. Acceptance criteria

| AC | Where | Verdict |
| --- | --- | --- |
| 1 | `dispatch_story_usecase.py:234-241` names `setup/<slug>` and starts at the fetched `origin/main`; `:356-358` records `kind: setup`; `set_run_state_usecase.py:448,457-460` records `origin/main` for a setup claim. Tests: dispatch `:202,230`; claim `test_set_run_state_usecase.py:342` | PASS |
| 2 | `protected_path.py:92-98,206-211` adds the two Setup globs on a `setup/*` branch only; `github_writes.py:139-153` accepts only the one recorded setup branch; `own_branch.py:56-72` reads the record; `open_pr_usecase.py:77-80` passes it; `PR_BASES["setup"] == "main"` at `github_writes.py:40`. Tests: protected-path table `:195` and `:593,639`; push `test_push_own_branch_usecase.py:214,232`; PR base `test_open_pr_usecase.py:301,334` | PASS |
| 3 | `_write_setup_done` (`sync_staging_handler.py:247-267`) reads the Plan in the merged tree, matches the squash subject `f"{story.id}:"`, writes spec and sprint lines (`:269-309`), and commits before the one push (`:211-213`). The setup PR is graded by `story_pr_offenders` (`execute_request_usecase.py:478-484`). Tests: bronze `test_execute_request_usecase.py:5787`; done/not-done `test_sync_staging_handler.py:1371,1394,1414`; build result `test_read_build_result_usecase.py:1435` | **PASS on the clean path, FAIL on F1** |
| 4 | `_ask_to_merge` (`sync_staging_handler.py:216-241`) opens one `decision` Escalation with the conflicts in `context` (`:222-226`) and a request id keyed on both heads (`:231`); the retry is `execute_request_usecase.py:321-322,408-419`, with `SYNC_STAGING` in `BUILT_ACTIONS` (`:161`). Tests: `test_sync_staging_handler.py:1347`; `test_execute_request_usecase.py:5767` | PASS |
| 5 | The feature path is unchanged: `dispatch_story_usecase.py:234-241` keeps `story_branch` and `_start`; `test_dispatch_story_usecase.py:185` still names the claim SHA; the full suite green covers the existing push and `pr open` tests | PASS |

### Spot checks

- **One push, not two.** `_write_setup_done` runs inside `_merge_and_push` before the single
  `self._git.push(merge, STAGING_BRANCH, token)` (`sync_staging_handler.py:211-213`). The merged-`done` test
  records each push and asserts `git.pushes == ["staging"]` (`test_sync_staging_handler.py:1391`); the
  already-done test asserts the same at `:1432`. The only second push is the existing `PUSH_REJECTED` retry,
  which re-fetches and merges once (`:175-188`), and its test still expects exactly two pushes.
- **The `decision` Escalation's conflicting paths.** `context` is built from the merge's `conflicts` list
  (`:222-226`); the test feeds `["src/app.py", "README.md"]` and asserts the joined text
  (`test_sync_staging_handler.py:1350,1363`). The kind is `EscalationKind.DECISION`, so no new enum and no
  contract change. The health problem `sync:main-staging` still opens in `execute` (`:98-101`).

## 4. Finding F1 — AC3 misses the refusal-then-retry path (blocking)

`_write_setup_done` returns early when the watch cursor equals the new `main` head:

```python
# sync_staging_handler.py:254
if previous is None or previous == head:
    return
```

`previous` is the watch cursor (`:88`), and the watch stores the new head **whatever the sync answered**
(`watch_github_usecase.py:120-127`, AD-7). So when the sync that first sees a merged Setup PR refuses
`CF609`, the cursor already names that head. The User follows the Escalation's own option ("I merged main
into staging by hand", `:236`) and asks `celestia request sync-staging`; the retry has `previous == head`,
writes no `done`, and pushes nothing. The next sync starts at the same head, so the Story stays
`ready-for-dev` on `staging` forever while `main` holds its merged PR.

Reproducer (deleted after the run; it used the Story's own test helpers): a setup origin where `main` holds
the squash merge and `staging` holds the spec, then one conflicting `README.md` change on each side; cursor
`first`, first sync raises `CF609`; set the cursor to the new `main` head (what the watch saves); merge
`main` into `staging` by hand and push; run `SyncStagingCommand` again. Result, observed:

```text
first sync: CF609 (expected)
retry: clean, target._git.pushes == []
staging spec: status: ready-for-dev
```

So AC3's "after the User merges it the runner writes the Story's `done` on `staging`" does not hold when the
merge first lands in a refused sync. No Story test covers this path, and the record's deferred list
(`spec-9-4-...md:8-16`) does not disclose it. Suggested fix direction: match the commits on `main` that
`staging` does not hold (`commits on head not reachable from staging`), or keep a second cursor of the last
successfully synced `main` head, instead of reusing the watch cursor as the lower bound. Either keeps the
one-push rule.

Related, accepted: a fresh install with no cursor writes no `done` (`:254`); the record defers it and argues
no Setup PR can predate the first stored head (`spec-9-4-...md:11-12`).

## 5. UAT and the Story record

- Case label: `TC-9.4-01` in `tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md`; its row is in
  `tests/uat/test-plan.md:631`. Status **NOT RUN**, which matches the record.
- What it needs: the VM `factory-lab` up, a court that answers, a `kind: setup` Story at the front of its
  unit, a real Dev turn that writes a config or workflow file, the User's squash merge of the PR on GitHub,
  then `celestia request sync-staging` and read-back of `worktrees.json`, the PR's base and files, the
  `staging` spec and the `done` commit subject. It spends real Claude Code tokens.
- The record's counts (1137 / 6216 / 36) and its `NOT RUN` line match this run.
- The build report's claims match the diff: one Conventional Commit, no AI trailer, one push order, the
  `CF611` test seam disclosed at `spec-9-4-...md:13-14`.

## 6. Smells and low notes

- `branch_is_ours` gained an optional `setup` flag; it has one real caller
  (`read_build_result_usecase.py:323`) and one table test, so it is not speculative.
- `own_branch.py:56-72` reads `worktrees.json` once per candidate worktree inside `own_worktree`'s glob.
  The Lab holds few worktrees; no behaviour risk.
- L1: the setup-PR Ticket Tree guard is a **bronze grade** plus the Protected hook, not a refusal at the
  grade. The named test asserts bronze (`test_execute_request_usecase.py:5807`), and the hook refuses the
  write earlier (AC2 test). The plan's sentence "refused before the merge" (`plan-9-4.md:18`) reads stronger
  than the code. Not a defect against the approved test map; the Leader should know the difference.
- L2: `test_runner_app.py:1589-1594` removes `sync-staging` from `BUILT_ACTIONS` to keep the `CF611` test
  meaningful. Disclosed in the record; the seam proves the refusal, not a missing action.
