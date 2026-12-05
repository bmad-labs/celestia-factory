# Review — Edge Cases Hunter, Round 3, Story 9.4

Lens: edge cases only. Object: `git diff 470d9b84..4cfa0bbd` on
`feat/9-4-setup-story-reaches-main`; context `git diff 48d90174..4cfa0bbd`.
No code changed. Severity: high / medium / low. Status: real / theoretical.

Round-2 rows that are fixed are not re-reported. A row is named below only when its fix leaves a
reachable hole (r2 M2) or when the fix moves the weakness to another trigger (r2 M3, r2 H1).

## Summary

8 findings: 1 high, 4 medium, 3 low.

The new merge proof (`_branch_content_merged`) reads a remote branch that GitHub deletes on merge,
so the documented refused-sync retry can lose the `done` for good. The missing-record wait has no
bound and no message. A missing record also trashes a live setup worktree at dispatch. A reused
`CF609` request id replays the refusal and runs no sync.

## Findings

### H1 — The content proof dies when the head branch is deleted on merge

- **Severity:** high. **Real.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:288-290`
  - `            tip = self._git.ref_sha(self._gate, f"refs/remotes/origin/{branch}")`
  - `            if tip is None:`
  - `                return False`
- **Related:** `runtime/celestia/shared/api/impl/git_cli_api.py:78`
  - `        self._network(path, ["fetch", "--prune", "origin"], token)`
  - `sync_staging_handler.py:266` — `subjects = self._git.commit_subjects(self._gate, staging_sha, head)`
- **Failing scenario:** the User merges the setup PR with "Delete branch" (GitHub's default
  auto-delete), then a sync refuses on a conflict, then the User merges `main` into `staging` by hand
  and pushes. On the retry `staging_sha..head` is empty, so the subject match finds nothing, and the
  only remaining proof is the recorded branch. `_fetch` has run `--prune`, so
  `refs/remotes/origin/setup/<slug>` is gone, `tip is None`, and the Story's `done` is never written.
  Every later sync repeats the same empty range, so the Story stays `ready-for-dev` and the Delivery
  Manager re-dispatches work already in `main`. The docstring (`:257-260`) says the content proof
  "survives a retry after a refused sync and a hand-merge"; it does not survive a deleted branch.
- **Smallest fix:** base the subject scan on the last successful sync head (the `previous` cursor
  `execute` already reads at `:93`) instead of `staging_sha`, so a retry still sees the merge subject;
  keep the content check only as a fallback. When a recorded branch is absent or differs, log a
  WARNING naming the Story.

### M1 — A later commit on the same path makes a merged Story unprovable, silently

- **Severity:** medium. **Real.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:298-304`
  - `            return all(`
  - `                self._git.file_at(self._gate, tip, path)`
  - `                == self._git.file_at(self._gate, REMOTE_MAIN_BRANCH, path)`
- **Failing scenario:** two setup Stories both change `config/stack.toml` (or a workflow file), or a
  maintainer resolves a conflict in the merge. Story A merges, then Story B merges and changes one of
  A's paths; a sync was refused in between and the User hand-merged `staging`. On the retry the range
  is empty, A's subject is missed (a hand-written title), and A's branch tip no longer equals current
  `main` at that path, so A is treated as unmerged with no log, no health problem and no `done`. The
  same happens when the maintainer keeps the title but edits the content during the merge. r2 H1 asked
  for a WARNING naming the Story when neither fact holds; r3 did not add it.
- **Smallest fix:** the H1 fix (scan the last successful head) also closes A's case. At minimum, log a
  WARNING and open a health problem naming the Story, the branch and the unproven path.

### M2 — A missing `worktrees.json` entry waits forever, with no message

- **Severity:** medium. **Real.** (r2 M2's fix over-corrected.)
- **Where:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:338-341`
  - `            recorded = recorded_setup_branch(self._worktrees_document(), worktree)`
  - `            if recorded is None:`
  - `                return None`
- **Related:** `:298-301`
  - `        proof = self._pr_at_head(worktree, story_id, head)`
  - `        if proof is None:`
  - `            return None`
- **Failing scenario:** a live setup worktree holds an open PR at the HEAD, but its entry is absent
  (a hand-made checkout, an entry dropped by a refresh, a path that moved). `_pr_at_head` answers None
  on every pass, `_await_pr` returns before `pr_wait_outcome`, so the `build_pr_wait_min` clock never
  decides anything. No result is written, no `blocked` reason, no health problem. The Dev turn ends
  with no record, reconcile re-dispatches into the same worktree, and the next attempt waits the same
  way. The same missing fact makes `celestia push` answer `CF206` (`own_branch` with
  `setup_branch=None` accepts only `story/`), so the Agent cannot clear the state either.
- **Smallest fix:** keep a wait clock for the unknown state too, and after `build_pr_wait_min` write a
  `blocked` result with a reason that names the missing entry, plus a health problem. A WARNING on the
  first unknown read makes it visible sooner.

### M3 — A missing record trashes a live setup worktree at dispatch

- **Severity:** medium. **Real.** (r2 M3's fix moved the weakness.)
- **Where:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:114-116` and `:197`
  - `        reuse = (`
  - `            branch is not None and branch == recorded if setup else branch_is_ours(command.story_id, branch)`
  - `        )`
  - `            self._trash(worktree, command.story_id)`
- **Failing scenario:** the worktree folder exists on `setup/old-slug` but the record is absent or the
  file is unreadable at that pass. `recorded` is None, so `reuse` is False even though the folder is
  live and on a `setup/` branch. `_worktree` moves it to the trash, and `_create` starts the title's
  slug (`setup/new-slug` after a title edit) from `origin/main`. The old commits stay on the old
  branch and uncommitted work stays in the trash folder; the Story continues on a second branch. The
  Implementation Note claims "a title edit never moves a live worktree"; with no record it does.
- **Smallest fix:** when the record is absent and the folder is a repository on a `setup/` branch,
  refuse with a message that names the missing record, or reuse that branch. Only a record naming
  another branch should make the worktree a leftover.

### M4 — A reused request id replays a `CF609` and runs no sync

- **Severity:** medium. **Real.**
- **Where:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:387-402`
  - `            if record.kind == REFUSED and str(record.fields.get("code", "")) in RETRYABLE:`
  - `                continue`
- **Related:** `:172-174` — `RETRYABLE = frozenset(code.code for code in ErrorCode if code.status is`
  `Status.FAILED or code is ErrorCode.PLAN_INVALID)`; `CF609` is `Status.REFUSED`
  (`utils/error_codes.py:218-225`). `sync_staging_handler.py:241-244` tells the DM to
  "merge main into staging by hand, push staging, then ask `celestia request sync-staging` again".
- **Failing scenario:** the sync refuses with `CF609`; the User merges by hand; the DM asks again with
  the same request id (the catalog says "Retry with the same key after a cut call", and the
  escalation does not ask for a new id). `_outcome_of` finds the stored `REFUSED` record, `CF609` is
  not retryable, and `_sync_staging` is never called. The answer is the same `CF609`, so AC4's retry
  does nothing until the DM invents a new id. The success variant is milder: a reused id replays
  "main and staging agree at <old head>" after `main` moved, and runs no sync.
- **Smallest fix:** add `STAGING_CONFLICT` to `RETRYABLE` (the remedy is a human action, then the same
  ask must run), or make the escalation say "with a new request id" and make the success answer name
  the head it proved.

### L1 — A pushed branch with no own commit counts as merged

- **Severity:** low. **Theoretical.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:295-297`
  - `            if base == tip:`
  - `                # The branch tip is an ancestor of `main`: a normal merge, not only a squash.`
  - `                return True`
- **Failing scenario:** a setup branch is pushed while it still points at `main`'s head (a stray push,
  or a re-opened Story whose old branch tip is already an ancestor of `main`). `merge_base` answers
  the tip, so the sync writes `done` for a Story that shipped nothing. A merge-commit merge and a
  no-work branch are indistinguishable by ancestry alone.
- **Smallest fix:** drop the shortcut and let the changed-path check decide; an ancestor with no
  changed paths answers False. Or require a recorded branch tip that differs from the `origin/main`
  head the claim recorded.

### L2 — No `staging` branch yet makes the subject scan read all of `main`

- **Severity:** low. **Theoretical.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:266`
  - `            subjects = self._git.commit_subjects(self._gate, staging_sha, head)`
- **Related:** `shared/api/impl/git_cli_api.py:246` — `span = head if base is None else f"{base}..{head}"`
- **Failing scenario:** `origin/staging` does not exist, so `staging_sha` is None (`:198`).
  `commit_subjects` then reads every subject in `main`'s history, and an old merge of the same Story id
  (a re-opened Story, a reverted merge) marks the Story `done` on the first sync. In the normal flow
  the setup spec is not on `main` (a setup PR carries no Ticket Tree file), so `_done_on` finds no spec
  and writes nothing; a repaired history or a quick-flow spec on `main` makes it write.
- **Smallest fix:** pass `head` (an empty range) when `staging_sha is None`, or the last successful
  sync head; the first sync then relies on the branch fact only.

### L3 — A corrupt or absent record fails the duplicate-branch guard open

- **Severity:** low. **Mostly theoretical.**
- **Where:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:104-111`
  - `        document = load_worktrees(self._snapshots)`
  - `        if setup:`
  - `            branches = setup_branches(document)`
  - `            self._check_setup_branch(story, intended, branches)`
- **Related:** `shared/domain/rules/setup_worktree.py:34-35` — `if not isinstance(document, Mapping):`
  `return {}`
- **Failing scenario:** with an unreadable `worktrees.json`, `branches` is `{}`, so two setup Stories
  whose titles share one slug are not refused. The second dispatch either finds the branch checked out
  in the first worktree (raw `CF999`) or starts from the first Story's commits. The window is narrow:
  the first dispatch's `_record_worktree` rewrites a valid file, so the next dispatch sees the entry;
  a permanent read fault (disk, permissions) keeps it open.
- **Smallest fix:** compare the candidate slug against each setup Story's title slug as well as the
  recorded branches, and refuse when `refs/heads/setup/<slug>` already exists for another Story.

## Checked, no finding

- A setup Story whose recorded slug differs from its title slug: dispatch, reuse, push, `pr open` base,
  build-result proof and the sync all take the record; a title edit keeps the branch.
- A maintainer merge with a hand-written subject and unchanged content: the content proof matches.
- Two setup merges in one sync window: both subjects match, `_done_on` reads the tree after the first
  `done`, the second commit carries the sprint line, one push (the new mutating read does not change
  this).
- A corrupt `worktrees.json` followed by a valid one: one guarded read per pass, the next pass reads
  again; the sync still matches by subject.
- A `story/` push from a setup worktree with another Story id: `CF206`; a setup worktree with a record
  also refuses its own `story/` branch (X1).
- r2 M1 (malformed read), r2 M3 (guard reads the record), r2 L1 (no-branch dispatch is not refused),
  r2 H1's canonical separator: fixed as described, except the holes above.
- Still open from round 2, untouched by r3: r2 L2, `_grade_base` still grades an unknown base as
  `staging` (`execute_request_usecase.py:657`).
