# Blind Hunter — Story 9.16, round 2

Content: fix diff `01d4dc64...13f41314` (the 9.16 fix is `13f41314`; the range also carries the 9.15,
9.17 and 9.18 artifact commits, which no r1 row names). Read at `13f41314`, docs head after it.
Scope: the r1 rows of `triage-9-16-r1.md` only. Context read: the three r1 reviews, the triage,
`report-builder-9-16-fix1.md`, `spec-9-16` (AC1–AC5), `sync_staging_handler.py`,
`dispatch_story_usecase.py`, `refresh_worktrees_usecase.py`, `announce_release_usecase.py`,
`execute_request_usecase.py`, and the new tests.

Finding floor: the fix commit is 37.9 kB → `min(floor(sqrt(37.9) + 1), 10)` = `min(7, 10)` = **7**.
Listed: 7.

Severity: **high** breaks an AC; **medium** product defect or false pass; **low** everything else.

Probes ran in `/tmp/probe_refresh_r2`, removed after (`ls` says the folder is gone). The five changed test
modules are green at `13f41314`: `488 passed in 342.18s`. The full suite and the installer were not rerun
here.

## Findings

1. **high — R1-16-2 is not fixed in the running loop: the kept record is pruned before the next dispatch,
   so the setup Story still answers `CF610` for good.**
   `dispatch_story_usecase.py:143` `keep_record = reuse or (owned and not new_branch)` and `:155-157`:

   ```python
   if created is not None:
       self._remove_created(worktree, created, delete_branch=new_branch or not owned)
   if not keep_record:
       self._forget_worktree(...)
   ```

   For a recorded branch that exists without a worktree (a re-dispatch after the folder was removed), the
   dispatch creates the worktree, the launch fails, `_remove_created` removes the folder and keeps the
   branch, and the record stays. But the runner's refresh drops every entry whose folder has no `.git`:
   `refresh_worktrees_usecase.py:101` `if not (worktree / ".git").exists(): return None`. The refresh runs
   on every loop (`runner_app.py:753`), so the record is gone minutes before the DM retries.
   `_check_setup_branch` (`:191-211`) then sees the branch with no record.
   **Probe:** the new test's own fixture, then `RefreshWorktreesUseCase(git, snapshots, records).execute()`:
   the record went from one entry to `{"worktrees": []}`, and the retry raised
   `CF610 the setup branch 'setup/dispatch-a-fresh-dev-agent-per-story' already exists and no record gives
   it to Story 4-3`. AC 3's "the next dispatch of that setup Story starts" fails. The docstring at `:345-347`
   ("the next dispatch reuses it instead of answering `CF610`") is false. The test
   `test_should_remove_the_new_worktree_and_keep_a_recorded_branch_when_the_launch_fails` passes because it
   calls the second dispatch before any refresh. Fix: keep the worktree for an owned branch, keep the record
   across a removed folder, or re-record before the retry.

2. **medium — R1-16-4 is incomplete: the 200-character cut still drops open setup Stories, and the test
   that names the cap cannot fail.**
   `announce_release_usecase.py:110-113` caps the *names* at two, but the prefix (unit id, SHA, two Story
   ids and their PRs) is unbounded, and `inbox.py:17` cuts the whole text at 200.
   **Probe A:** three open setup Stories with real long ids (`todo-cli.setup-add-github-pull-request-template-md`,
   `todo-cli.setup-add-a-contributing-guide-and-code-of-conduct`, `todo-cli.setup-pr-template`): the summary
   is 200 characters, `"more"` is absent, so the third Story leaves no trace.
   **Probe B (computed):** even **two** long ids give 279 characters and the second PR (`PR #86`) is cut
   away. AC 5 says the notice lists the open setup Story and its PR. The new test passes only because its
   ids are short (`todo-cli.setup-readme`), and `assert len(notice_text) <= 200` is tautological: `summary()`
   already truncated the text (test at `test_announce_release_usecase.py:138-171`). Fix: count first
   (`"3 setup Stories open"`), cap the ids by character budget, or write the list in the item's `ref`.

3. **low — the partial `worktree_add` cleanup deletes the branch while it can still be checked out, so the
   real fault keeps it.**
   `dispatch_story_usecase.py:328-336` calls `branch_delete` inside the `except`, before any worktree removal.
   Git refuses to delete a branch a worktree holds: a probe answered
   `error: cannot delete branch 'b' used by worktree at .../wt`, exit 1. If `worktree add` registered the
   worktree before failing, the branch survives, no record exists, and the next setup dispatch answers
   `CF610` (the R11 window the fix names). The new test
   `test_should_delete_the_branch_when_worktree_add_fails_after_creating_it` uses a fake that registers no
   worktree, so it cannot see this. Fix: `worktree_remove` then `branch_delete`, or `worktree_prune` first.

4. **low — the setup `candidate` branch is computed from a slug that `_worktree` does not use.**
   `intended = recorded or setup_branch(slug)` is set at `:118-119`, then `specs` may change `slug` through
   `spec_slug` (`:134-135`), and `candidate = recorded or setup_branch(slug)` at `:140` reads the new slug
   while `_create` branches on `intended` (`:311`, `:317`). `new_branch`/`owned` then describe another branch:
   a failure can keep the branch this dispatch made and drop its record. Fix: compute `candidate` from
   `intended`.

5. **low — a failed `worktree_remove` drops the record for a new branch, leaving a branch with no owner.**
   `_remove_created` logs a failed removal and continues; `branch_delete` then fails because the branch is
   checked out; the caller still runs `_forget_worktree` because `keep_record` is False for a new branch
   (`:155-157`). The folder and the branch remain, the record is gone, and the next setup dispatch answers
   `CF610`. Fix: forget the entry only when the folder is actually gone.

6. **low — the content-proof docstring still promises a hand-merge that `base == tip → False` now rejects.**
   `sync_staging_handler.py:305-307` says the content proof "survives a retry after a refused sync and a
   hand-merge". After `:318-321` returns False for every tip already in `main`, a normal or fast-forward
   hand-merge has no content proof, and `_merged_pr` needs a merged PR (`:334-356`). A User who merges the
   setup branch by hand gets `found = False`, no `done`, no `merged`: the R14 state stays. The triage asked
   for the merged-PR proof, so the behaviour is intended; the docstring and the AD-7 "hand-merge" claim are
   not. Fix the docstring, or separate the untouched case by a fact (`tip != run.sha`).

7. **low — the AD-24 message also fires for a closed setup PR.**
   `execute_request_usecase.py:1218-1225` tests only `state.merged_at is None`, which is true for OPEN and
   for CLOSED. A closed, unmerged setup PR now reads "the runner never merges a setup PR, because only the
   User merges to `main`", which misnames the reason. AC 2 names only the open PR, and
   `test_should_refuse_cf101_when_an_open_setup_pr_is_asked_to_merge` covers only OPEN. Fix: name the state,
   or keep the old sentence for CLOSED.

## R1 rows: checked, holding

- **R1-16-1:** fixed. `base == tip` now answers False (`:318-321`), the subject proof cannot fire for an
  untouched branch, and `_merged_pr` only accepts a merged PR whose head is the recorded branch. The new
  `test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main` seeds the untouched branch and a
  moved `main`. A squash merge still closes from the content proof; an empty-commit merge closes from the PR
  proof; a branch with an unmerged commit still answers False.
- **R1-16-3:** the R14 pair test is present (`spec_status="done"`, `sprint_text=_sprint("done")`, run
  `validating`) and asserts `RunState.MERGED`; `_done_on` writes nothing on that fixture, so the
  `_done_on`-coupled mutant is killed.
- **R1-16-5:** the unit spec copies before the Story-spec guard (`:390-393`); the new test seeds no Story
  spec and reads the unit file.
- **R1-16-6:** the append is inside `except (FactoryError, OSError)` and the test proves the sync keeps and
  the spec lands on `staging`. The comment "the same key is retried" assumes the failed append wrote
  nothing; a write that persisted and then raised would be refused by `same_content` only if the fields
  match, and they do on this path.
- **R1-16-8 lows:** the open-setup `CF101` names AD-24; the DM skill line no longer cites a command with no
  liveness field; the parked-cap test can now fail (two parked plus one `merged` refuses, naming two); the
  merged record's `agent`/`sha` and `pr` are asserted; the setup merge answer keeps its worktree; the
  `_answer_merged` docstring matches the board call.
- **R1-16-9:** folded into R1-16-2, with finding 1 above as the remaining hole.

## Checked, no defect found

- A squash merge whose branch was deleted still closes through `_merged_pr`; a merged PR whose tip is not
  in `main` (a post-merge commit on the branch) is still found by the PR proof.
- The sync writes `merged` only after the push, skips a run already `merged`, and skips a Story with no run.
- Every run state except `merged` has a row to `merged`; no role can write it.
- `_story_branch` still returns True only for a merged PR from the Story's recorded `setup/` branch, and a
  PR from another Story's `setup/` branch still answers `CF101`.
- The notice's two-name form is in plan order, and a later setup merge writes no second notice (the request
  id still counts Stories).
- `_copy_staging_file` keeps an existing file, and a `..`/absolute `unit.path` cannot read outside the tree.
- The `_remove_created` branch delete is skipped for an owned pre-existing branch; another Story's recorded
  branch is refused by `_check_setup_branch` before any git step.
- `sha` keeps the pushed `staging` tip, pinned by the sync test; the triage accepted it (R1-16-8).
