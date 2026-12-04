# Review — Edge Cases Hunter, Round 2, Story 9.4

Lens: edge cases only. Object: `git diff 52d9c01f..470d9b84` on
`feat/9-4-setup-story-reaches-main`; context `git diff 48d90174..470d9b84`.
No code changed. Severity: high / medium / low. Status: real / theoretical.
Round-1 rows that are fixed are not re-reported. A row is named below only when its fix leaves a
reachable hole.

## Summary

7 findings: 1 high, 3 medium, 3 low.

The `done` fix (U1) still trusts one exact squash subject, and the PR title builder lets a Dev send a
title the sync cannot match, so AC3 fails silently on a correct squash merge. The reuse fix (U6) now
reads `worktrees.json` on every build-result read, and that read can raise past the loop and can turn a
live setup PR into `blocked`. The duplicate-slug fix (U5) compares titles, not the branch a Story
actually holds.

## Findings

### H1 — A correct squash merge can still carry a subject the sync never matches

- **Severity:** high. **Real.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:266`
  - `            if not any(subject.startswith(f"{story.id}:") for subject in subjects):`
- **Related:** `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:195-197`
  - `        if request.story_id is None or request.title.startswith(request.story_id):`
  - `            return request.title`
  - The Dev skill tells the Agent only that the title "starts with that id"
    (`skills/factory-dev/SKILL.md:73`).
- **Failing scenario:** the Dev sends `title: "4-2 Set up CI"`. `_title` returns it unchanged because
  it starts with the id; the squash subject is `4-2 Set up CI (#7)`. The sync requires `4-2:`, so it
  writes no `done`, logs nothing and opens no health problem. The spec stays `ready-for-dev`, so the DM
  can re-dispatch a Story whose work is already in `main`. The same miss happens on a GitHub
  "Create a merge commit" (`Merge pull request #7 from ...`), on "Rebase and merge", and on a squash
  whose message the User edits. U1 made the history read wider; it did not close the format hole, and
  round-1 H2 assumed an unedited squash always matches.
- **Smallest fix:** make `_title` produce exactly `<id>: <title>` (strip an existing id prefix, then add
  the colon), and in the sync also treat a merged PR on the recorded `setup/<slug>` branch as proof, with
  a WARNING naming the Story when neither the subject nor the PR is found.

### M1 — A corrupt `worktrees.json` now fails the build-result entry for every Story

- **Severity:** medium. **Real (fault-triggered).**
- **Where:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:352` (call at
  `:328`)
  - `        except FactoryError, OSError:`
- **Failing scenario:** `JsonSnapshotRepository.read` raises `json.JSONDecodeError` (a `ValueError`) for
  malformed JSON and its own `ValueError` for a non-object body. Neither is caught, and the call at
  `:328` now runs for every Story, not only setup ones. `_pr_at_head` raises before its own
  `try`, `_pass` does not catch it, and `execute_loop` catches only `(FactoryError, OSError)`
  (`:163`). The whole `delivery.build-result` entry fails every loop, no PR is proved for any Story, no
  `story-end` is sent, and `timer:delivery.build-result` opens after the failure threshold.
- **Smallest fix:** `except (FactoryError, OSError, ValueError)`, and read the snapshot only when
  `branch` starts with `setup/`.

### M2 — A missing or unreadable record is read as "no PR", not "wait"

- **Severity:** medium. **Real.**
- **Where:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:328`
  - `        if not branch_is_ours(story_id, branch, self._recorded_setup_branch(worktree)):`
  - `:343-353`: `_recorded_setup_branch` answers None for a read fault, a missing entry, or a non-setup
    entry alike.
- **Failing scenario:** a setup worktree whose `worktrees.json` entry is absent (a worktree made before
  the entry existed, a record dropped by a refresh, a hand-made checkout) or unreadable at the read
  moment. `_pr_at_head` returns False, not None, although its docstring (`:320-324`) says a failed read
  answers None so the caller waits. After `build_pr_wait_min` the live, open PR is written `blocked` with
  reason `no PR at <head>`, and the DM re-dispatches work that is already done.
- **Smallest fix:** treat "record could not be read" as a failed read (None) and only a record naming
  another branch as False.

### M3 — The duplicate-slug guard checks titles, but the branch can hold another slug (U5 fix incomplete)

- **Severity:** medium. **Real.**
- **Where:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:163-167`
  - `            if other.id != story.id and other.kind == SETUP and slug_of(other.title) == slug`
- **Related:** `_create` reuses any local branch with the name
  (`dispatch_story_usecase.py:261-268`): `if self._branch_missing(branch): ... start = ...`, then
  `worktree_add(..., branch, start)`.
- **Failing scenario:** Story A is claimed on `setup/set-up-ci`, then the PO edits A's title to
  "Configure CI". A's branch and local ref keep the old slug. A new setup Story titled "Set up CI"
  normalizes to `set-up-ci`, which no longer equals A's current title slug, so the guard passes. A's
  worktree is gone or on another branch, the local `refs/heads/setup/set-up-ci` still exists, and
  `_create` checks out A's branch with `start=None`. The new Story starts from A's commits (merged or
  not) and pushes them; if A's worktree still holds the branch, git refuses the add with a raw
  `CF999`, not the `CF610` the plan needs.
- **Smallest fix:** compare the new slug against each setup Story's recorded `branch` in
  `worktrees.json` as well as its title, and refuse with `CF610` when the local
  `refs/heads/setup/<slug>` exists for another Story.

### L1 — A Story that creates no branch is refused when another Story takes its title slug

- **Severity:** low. **Real.**
- **Where:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:104-106` (reuse is
  computed at `:108`)
  - `        if setup:`
  - `            self._check_setup_slug(story, slug)`
- **Failing scenario:** a live setup worktree on `setup/x` and the plan adds a second setup Story with
  slug `x`. The first Story is re-dispatched after its run ends (park, pause, lost session). Its worktree
  is reusable and it creates no branch, but the check runs first and refuses it with `CF610`. Neither
  Story can proceed until the plan changes, including the one that already has the branch.
- **Smallest fix:** run `_check_setup_slug` only when `reuse` is false.

### L2 — An unknown PR base is silently graded against `staging` (U3 fix incomplete)

- **Severity:** low. **Theoretical.**
- **Where:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:657`
  - `        base_name = MAIN_BRANCH if base_branch == MAIN_BRANCH else STAGING_BRANCH`
- **Failing scenario:** a setup PR stacked on another setup branch (`setup/b` into `setup/a`) or a PR
  opened into any branch other than `main`/`staging`. The grade diffs it from `staging`, so `changed`,
  the contracts, the tests and the risk flags describe commits the PR does not carry. The merge path
  would refuse the shape later; the grade and the DM cycle are spent first.
- **Smallest fix:** refuse a base that is neither `main` nor `staging` with `CF101` instead of
  defaulting.

### L3 — An old merge subject marks a re-opened Setup Story `done`

- **Severity:** low. **Theoretical.**
- **Where:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:259` and
  `:266`
  - `            subjects = self._git.commit_subjects(self._gate, None, head)`
- **Failing scenario:** a setup Story was merged to `main` once, then its spec is re-opened
  (`ready-for-dev`) for more work, or the merge is reverted (a revert keeps the original commit in the
  history). The whole-history scan finds the old subject and writes `done` while the new attempt is
  building, so the DM drops a Story that is not finished and `main` does not hold the reverted files.
- **Smallest fix:** no design change is needed for the normal flow; at minimum log the WARNING H1 asks
  for so the false positive is visible, and skip the write when the Story's current spec status is
  `blocked`.

## Checked, no finding

- `main` with 500 commits: one `git log` per sync, no per-commit read, no range loss.
- `staging` already holds part of `main`: the whole-history base plus the no-op merge path still writes
  and pushes the `done` (tested).
- Two Setup merges in one sync: the second `_done_on` reads the first `done` commit's tree; the Epic
  line moves on the last Story only; one push.
- A Setup Story whose slug changes twice: the worktree is reused by folder, not by slug.
- A `done` commit with a trailing newline change: `split("\n")`/`join` and `write_text` preserve the
  file's line endings.
- A setup branch with the id in the name (`setup/4-2-ci`): the exact recorded-branch comparison accepts
  it and rejects `setup/other`.
- A duplicate slug with equal current titles: `CF610`, naming both Stories.
- A `done` Setup Story whose title slug a new Story repeats: the local `setup/<slug>` branch survives the
  worktree removal, so the refusal is correct.
- An Escalation retried at the same heads: the request id is stable, `same_ask` returns the first issue,
  and no `CF104`.
- A setup PR that carries its own spec: refused by the hook and by `story_pr_offenders` (U2 fixed).
