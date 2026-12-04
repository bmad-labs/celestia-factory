# Review — Edge Cases Hunter, Round 1, Story 9.4

Lens: edge cases only. Object: `git diff 48d90174..52d9c01f` on `feat/9-4-setup-story-reaches-main`.
No code changed. Severity: high / medium / low. Status: real / theoretical.

## Summary

8 findings: 3 high, 3 medium, 2 low. The sync writes the Setup Story `done` from a cursor the watch
advances even when the sync fails, so one refused sync loses that `done` for good. The subject match
also fails for a merge-commit or rebase merge, and a Setup PR is graded against the wrong base while
`staging` lags `main`.

## Findings

### H1 — A refused sync loses the Setup Story `done` forever

- **Severity:** high. **Real.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:88` and `:254`
  - `        previous = main_cursor(watch_snapshot(self._snapshots))`
  - `        if previous is None or previous == head:`
- **Related:** `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:120-127`
  - `            if main_moved(stored, main): self._sync_staging()` … `finally: self._save(..., main, now)`
- **Failing scenario:** `main` moves and carries a merged Setup Story. The sync refuses for any reason
  (a `CF609` conflict on a non-Ticket file, a push rejected twice, a `DONE_DIFF_INVALID`, a plan that
  does not read). The watch saves the new `main` head in its `finally` even though the sync raised.
  The DM follows the escalation's own recommendation — "merge main into staging by hand, push staging,
  then ask `celestia request sync-staging` again" — and the retry reads `previous == head`, so
  `_write_setup_done` returns at the first guard. The Setup Story's spec and sprint line stay not-`done`
  on `staging`, the plan keeps the Story `in-review`, and the DM can re-dispatch a Story whose PR the
  User already merged. No later sync can recover it, because the cursor already passed the merge commit.
- **Smallest fix:** keep a second persisted cursor that moves only after `_write_setup_done` succeeds
  (for example `snapshots.replace("sync.json", {"done_sha": head})`) and use it as `previous`. Never
  use the watch cursor for the `done` scan.

### H2 — A merge-commit or rebase merge never matches the squash subject

- **Severity:** high. **Real.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:265`
  - `            if not any(subject.startswith(f"{story.id}:") for subject in subjects):`
- **Failing scenario:** AC3 says "after the User merges it the runner writes the Story's `done`", and
  AD-7 says no Factory code merges `main` — the User does. GitHub offers "Create a merge commit" and
  "Rebase and merge" beside squash. A merge commit's subject is
  `Merge pull request #7 from <owner>/setup/ci-workflow`; a rebase merge keeps the Agent's commit
  subjects. Neither starts with `4-2:`. The sync writes no `done`, the cursor moves on, and the Story
  is permanently `in-review`. The same happens on a squash when the User edits the squash message, which
  `github.md:74` assumes they do not.
- **Smallest fix:** also match the branch: `f"/{setup_branch(slug_of(story.title))}"` in a merge-commit
  subject. The robust fix is to read the Story's PR from its run record and check `merged_at`.

### H3 — A Setup PR is graded against `origin/staging`, not `main`

- **Severity:** high. **Real.**
- **Where:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:653` (call at `:463`)
  - `        base = self._git.merge_base(self._gate, REMOTE_STAGING_BRANCH, sha)`
- **Failing scenario:** A Setup PR branches from `main` and targets `main` (AD-23 Setup row), but the
  grade diffs it from the merge base with `staging`. While `staging` lags `main` — the normal window
  after the User merges a Setup PR, and the whole time a `CF609` conflict keeps the sync refused — the
  diff includes every commit `main` has and `staging` does not. `changed`, `story_pr_offenders`,
  `always_review_flags`, `dependency_flags` and `quoted` then judge files the PR never touched. A
  workflow-only Setup PR can grade bronze or silver because of a previous Setup or release merge, or
  the recorded `base_sha` can be wrong. The added test builds its scratch repo with `staging == main`,
  so it cannot see this.
- **Smallest fix:** pass `state.base_branch` into `_grade_base` and read
  `f"origin/{state.base_branch}"`; for a Setup PR that is `origin/main`.

### M1 — A Setup Story with no sprint line never gets its spec `done`

- **Severity:** medium. **Real.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:285-291`
  - `            if not done_commit.sprint_has_story(sprint_text, story_id):`
  - `                ... return`
- **Failing scenario:** A quick-flow unit names a `kind: setup` Story. Its id holds a dot, so
  `sprint-status.yaml` holds no line for it (`done_commit.sprint_has_story` docstring: "a quick-flow
  Story has none"). AD-6 says such a Story's `done` is the spec's `status:` line alone. Here the sync
  returns before it writes the spec line, in this Story's turn only, and the Story never reaches `done`.
  The same happens when a project-flow line was renamed or pruned.
- **Smallest fix:** treat "sprint file holds no line" as "no sprint edit": skip `sprint`, keep `after`.

### M2 — `setup/<slug>` carries no Story id, so two Setup Stories collide

- **Severity:** medium. **Real, when two Setup Stories share a slug.**
- **Where:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:235`, `:240-242`
  - `        branch = setup_branch(slug) if setup else story_branch(command.story_id, slug)`
  - `        if self._branch_missing(branch): start = self._main_start() if setup else ...`
  - `        self._git.worktree_add(self._home.work, worktree, branch, start)`
- **Failing scenario:** Two Setup Stories whose titles normalize to one slug ("Set up CI" and
  "Set-up CI"), or a re-run after the local branch survived. The second dispatch finds the branch
  present, passes `start=None`, and attaches a second worktree to the first Story's branch with the same
  `setup/<slug>`. Both Stories push one branch and one PR; the second Story's work can overwrite the
  first's, and the first Story's `done` names a PR that carries the second Story's files.
- **Smallest fix:** in `_create`, when the branch exists and `worktrees.json` does not record that
  branch for this Story, raise a `FactoryError` instead of attaching. No design change.

### M3 — A title change after the claim trashes a live Setup worktree

- **Severity:** medium. **Real.**
- **Where:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:103`
  - `            branch == setup_branch(slug) if story.kind == SETUP else branch_is_ours(command.story_id, branch)`
- **Failing scenario:** The PO edits the Story title in the plan on `staging` after the claim. `slug` is
  recomputed, `branch == setup_branch(slug)` is now false, so `reuse` is false and `_worktree` moves the
  live worktree to `.trash/<time>/`, then creates a new `setup/<new-slug>` from `main`. The old branch
  and its open PR stay on GitHub, so the User can merge two Setup PRs for one Story. This is exactly the
  rule `story_worktree.py:8` states a slug must never trigger ("trashing a worktree because its slug
  differs would throw away work the Lab already has").
- **Smallest fix:** for `kind == setup`, reuse any `setup/` branch whose `worktrees.json` entry names
  this Story, as `own_branch` already does, instead of comparing the slug.

### L1 — The build-result PR proof accepts any `setup/` branch

- **Severity:** low. **Theoretical.**
- **Where:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:323`
  - `        if not branch_is_ours(story_id, branch, setup=True):`
- **Failing scenario:** `branch_is_ours(..., setup=True)` accepts any `setup/*` branch, not this Story's
  recorded one. The docstring says the worktree is the Story's, but nothing checks the recorded
  `story_id`, so under M2 or a stale worktree path another Story's branch can satisfy the proof and
  write `in-review` with another Story's head.
- **Smallest fix:** pass the recorded Setup branch from `worktrees.json`, as `own_branch` does.

### L2 — A `git log` failure refuses a sync that already merged

- **Severity:** low. **Theoretical.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:261`
  - `        subjects = self._git.commit_subjects(self._gate, previous, head)`
- **Failing scenario:** `previous` is no longer an object in the gate clone (a re-clone, a force-pushed
  `main`, a shallow gate). `git log` exits non-zero, `_local` raises `CF999`, and the sync refuses after
  its merge commit is already built but before the push. Combined with H1, the cursor has moved and the
  `done` is lost.
- **Smallest fix:** wrap the call in `(FactoryError, OSError)` and log it as "no Setup Story `done` this
  run", the way the plan read is handled at `:256-260`.

## Notes

- `main` moved since the claim, `a setup Story re-claimed after a crash`, `a `done` commit when the
  Story is already done`, `a second sync in the same loop`, and `a setup Story that edits `_bmad/custom``
  are handled: dispatch reuses the branch, `after is None and sprint is None` returns, and
  `protected_path._row` refuses `_bmad/custom/**` for a setup branch (bronze). No finding.
- `main` ahead by several merges is handled by the subject range, except for H1's cursor loss and L2.
