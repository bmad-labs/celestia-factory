# Verification Gap review — Story 9.16, round 1

Diff `4ee21aff...01d4dc64`, branch `feat/epic-9-reliability`, read at `01d4dc64`. Lens:
`verification-gap.md` (bmad-code-review). Scope: the AC → test map, the first red test, the three
builder mutants, absence-only tests, and the named ACs (release report, setup-branch acceptance,
live Dev).

## Checks that hold

- **First red test is red before the fix.** Exported worktree at `01d4dc64` in `/tmp`, removed the
  `_remove_created` call in `dispatch_story_usecase.py:151-152`, ran the module: 2 failed, 50 passed.
  `test_should_leave_no_branch_and_no_worktree_when_the_launch_is_refused_for_a_live_name` fails at
  `refs/heads/setup/…` still present (`test_dispatch_story_usecase.py:794`);
  `test_should_remove_the_setup_worktree_when_the_launch_fails_after_the_spec_copy` fails on the
  untracked spec left on disk. Worktree removed after the check.
- **Builder mutant spot-check is true.** Removed the `branch_delete` call in `_remove_created`: the
  same test fails on `refs/heads/setup/dispatch-a-fresh-dev-agent-per-story` still in
  `CheckingOutGit.refs`. Restored, worktree removed.
- **Suite green at the reviewed commit:** the seven changed test modules, 517 passed.
- **Named checks present and able to fail:** the release notice test seeds the setup Story and PR
  #80 and asserts both in the summary (`test_announce_release_usecase.py:108-139`); the open setup
  PR refusal is `test_should_refuse_cf101_when_an_open_setup_pr_is_asked_to_merge`; the live-Dev
  rule sees another Story in `test_should_find_the_lab_dev_when_it_holds_another_story`.
- **No absence-only test found.** The refusal and "not ready" tests assert the AC's own negative;
  the leftover-branch test also asserts the branch and folder exist before the refusal.
- **AC only the UAT proves:** none of the five ACs relies on the UAT for its deterministic half. The
  DM-side halves are UAT-only: the claim-idle line in `skills/factory-delivery-manager/SKILL.md:111`
  (AC 3) and the `factory:release` issue body that lists the open setup Story "not yet on `main`"
  (AC 5).

## Findings

### The R14 case — spec already `done`, run still `validating` — has no test

- **Severity:** medium (false pass).
- **Changed surface:** `sync_staging_handler._write_setup_done` now answers `(story_id, pr)` for a
  proven merge whether or not `_done_on` wrote a commit
  (`sync_staging_handler.py:261-302`), and `_merge_and_push` moves the run after the push
  (`:227`).
- **Impacted consumer:** the 2026-12-06 R14 evidence: `86034cbd todo-cli.setup-readme: done` was
  written by an earlier sync, the run stayed at `validating` (`spec-9-16:28-33`).
- **Existing test evidence:** `test_should_write_the_merged_run_state_when_the_sync_writes_a_setup_done`
  (`test_sync_staging_handler.py:1692-1706`) uses the default `spec_status="ready-for-dev"`, so
  `_done_on` writes a `done` commit. The only spec-already-done test
  (`test_should_write_no_done_when_the_setup_storys_spec_already_says_done`, `:1435`) seeds no run
  record, so `_write_merged_states` returns at `run.state is None` and writes nothing.
- **Missing verification:** a test where the spec already says `done`, the merge is proven by
  `_branch_content_merged`, and the run must move from `validating` to `merged`.
- **Demonstration:** make `_write_setup_done` append to `merged` only when `_done_on` actually wrote
  a commit. All five new sync tests stay green; the R14 run stays at `validating`, and the sync's
  records disagree with GitHub exactly as in the reported journey.
- **Consequence:** the defect the Story exists to close can return undetected.
- **Disposition:** `patch` — add
  `test_should_write_the_merged_run_state_when_the_setup_spec_already_says_done`
  (`_setup_origin(..., spec_status="done")`, run seeded at `validating`, assert `RunState.MERGED`).

### Cleanup keeps the worktree this dispatch made when the branch already existed

- **Severity:** medium (the test pins the behaviour the AC wants gone).
- **Changed surface:** `dispatch_story_usecase.execute` gate at `:151`:
  `if created is not None and new_branch:` — the worktree created by this attempt is removed only
  when the branch was new.
- **Impacted consumer:** a dispatch that finds the recorded `setup/` branch already in
  `refs/heads/` (crash, manual worktree delete) and then fails at `_launch`.
- **Existing test evidence:** `test_should_keep_a_branch_that_existed_before_when_the_launch_fails`
  (`test_dispatch_story_usecase.py:828-847`) asserts `("worktree_remove", world.worktree) not in
  world.git.calls`, so it protects the leftover worktree, not only the branch.
- **Missing verification:** an assertion that the worktree is removed while the branch and its
  commits survive.
- **Demonstration:** the code path leaves the created folder on disk (`_forget_worktree` drops only
  the `worktrees.json` entry, `:435-454`). No test fails, because the one test asserts the folder
  stays.
- **Consequence:** a refused dispatch can leave a worktree the AC says must be removed; the branch
  is the only thing that had work worth keeping.
- **Disposition:** `patch` — remove the worktree whenever this attempt created it, keep
  `branch_delete` behind `new_branch`, and change the test to assert `worktree_remove` is called
  and `branch_delete` is not.

### The sync's merged record is not asserted beyond `to`

- **Severity:** low.
- **Changed surface:** `sync_staging_handler._write_merged_states` writes `agent=RUNNER` (through
  `Record.create`), `from`, `sha`, optional `lab_id` and `pr` (`:355-391`).
- **Existing test evidence:** `test_should_write_the_merged_run_state_when_the_sync_writes_a_setup_done`
  reads the run only through `Run.from_records`, so it sees `to` and `sha`, not the writer or `pr`.
  The `_merged_pr` path does run with a seeded run in
  `test_should_write_the_setup_done_when_the_merged_branch_was_deleted` (`:1894`), but that test
  asserts only the spec `done`; the `pr` field on the record is written and never read.
- **Missing verification:** `agent == "runner"` and `pr == <number>` on the written record.
- **Demonstration:** change the writer or drop `fields["pr"]`; the suite stays green. The UAT pass
  condition (`s1-<story>-last-state.json` holds `"agent":"runner"`) would fail only on the VM.
- **Consequence:** a record that disagrees with the UAT's own pass condition ships clean.
- **Disposition:** `patch` — one assertion on `moved.agent`/`record.agent` and one `pr` case in the
  existing sync test.

## Other findings

- `execute_request_usecase._answer_merged` docstring says the setup path "never boards the Story as
  a runner merge", but the branch calls `self._board_merged(story_id)` (`:1163`). Read the sentence
  as "writes no `merging` record" or drop the call; as written the docstring and the code disagree.
