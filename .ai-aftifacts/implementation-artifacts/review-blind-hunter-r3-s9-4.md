# Review — Blind Hunter, round 3, Story 9.4

- Lens: Blind Hunter only. No other lens used.
- Object: `git diff 470d9b84..4cfa0bbd` on `feat/9-4-setup-story-reaches-main`; context `git diff 48d90174..4cfa0bbd`.
- Model: deepseek-v4.1-flash, effort high. Session `review-blind-hunter-r3-s9-4`.
- No product file was edited. Probes ran in a detached throwaway worktree at `4cfa0bbd`; it was removed after the run.

Question asked of every hunk: **what wrong implementation still passes these tests?**

## Note on the round-2 source

`.ai-aftifacts/implementation-artifacts/triage-9-4-r2.md` does not exist at `4cfa0bbd`, in the
working tree, or on any branch (`git log --all -- <path>` is empty). Round-2 rows were therefore
taken from `report-verify-9-4-r2.md` and `review-edge-cases-hunter-r2-s9-4.md`. U1–U9, M1–M3 and
L1–L3 are not re-reported below, except where the 4cfa0bbd fix is wrong or incomplete.

## Summary

9 findings: **1 high, 4 medium, 4 low**. The highest is F1: the AC-4 retry loses the AC-3 `done`
when GitHub deletes the merged setup branch, a normal repository setting.

## Findings

### F1 — High — the retry loses the `done` when the merged setup branch was deleted

`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:290`

```python
            if tip is None:
                return False
```

The retry after a refused sync proves the merge only by the content of
`refs/remotes/origin/<branch>` (`:289`) or by a subject in `staging_sha..head` (`:266`). On the
retry, staging already holds `main`, so that range is empty; the branch is the only proof. GitHub's
"Automatically delete head branches" setting removes the branch after the User merges the PR.
`fetch --prune` then removes `origin/setup/<slug>`, `tip is None`, and no `done` is ever written.
No health problem and no Escalation names the miss. AC-4's documented recovery therefore breaks
AC-3, and the DM can re-dispatch a merged Story.

Test gap that hides it: `test_sync_staging_handler.py:1507-1550` keeps `setup/stack` on the origin
for the retry. Probe `test_probe_retry_after_the_setup_branch_is_deleted` (same test, plus
`git push origin --delete setup/stack` before the retry) leaves the spec at `status: ready-for-dev`.

Smallest fix: persist the matched Story ids (or the merged `main` head) in a snapshot when a
refused sync or a clean sync finds the subject, and read that record on the retry. A second option:
on the retry, find the squash commit in the whole `main` history and require the paths that commit
changed to still hold its content in `main`. Either keeps the proof after the branch is gone.

### F2 — Medium — a revert still marks the Story `done`, because a subject is enough and an ancestor is enough

`sync_staging_handler.py:274`

```python
            merged = any(mentions_story(subject, story.id) for subject in subjects)
```

`sync_staging_handler.py:295-297`

```python
            if base == tip:
                # The branch tip is an ancestor of `main`: a normal merge, not only a squash.
                return True
```

The docstring above both (`:255-256`) says "Two facts prove one merge, never a coincidence", and
the Story record says the merge is proven "from two facts". The code is an OR: any subject match
writes `done` and never checks the content. A squash merge that is reverted on `main` before the
sync keeps the original subject in `staging_sha..head`, so `done` is written while `main` does not
hold the files. The `base == tip` shortcut does the same for a PR merged with a merge commit and
then reverted: the tip is still an ancestor, so the shortcut answers True without reading a file.
Both were reproduced in probes: `main` holds no `config/stack.toml`, and the spec on staging says
`status: done`.

Smallest fix: when `worktrees.json` records a branch, require `_branch_content_merged` even after a
subject match; use the subject alone only when no branch is recorded. Drop the ancestor shortcut,
or verify the paths the merge commit brought in (diff its two parents) still hold the tip's content
in `main`.

### F3 — Medium — a valid JSON body with a malformed `worktrees` field crashes dispatch, after the session starts

`runtime/celestia/shared/domain/rules/setup_worktree.py:37`

```python
    for entry in document.get("worktrees", []):
```

`runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:339`

```python
            if other.get("path") != entry["path"] and not _same_story(other, entry)
```

`load_worktrees` checks only the top-level object (`setup_worktree.py:29`). `{"worktrees": 5}`
passes that check and raises `TypeError: 'int' object is not iterable` at `setup_worktree.py:37`,
called from `dispatch_story_usecase.py:108`, before any guard. `{"worktrees": ["bogus"]}` passes
and raises `AttributeError: 'str' object has no attribute 'get'` at `dispatch_story_usecase.py:339`.
That line runs at `:137`, outside the `except (FactoryError, OSError)` block (`:133`), after the
worktree is created and the Dev session is launched. The next dispatch sees a live session and
answers `CF602`, so the Story is stuck and the file is never repaired. The new malformed test
(`test_dispatch_story_usecase.py:1030`) writes `[]`, which the guard does catch.

Smallest fix: in `load_worktrees`, require `worktrees` to be a list and every entry to be a
`Mapping`; answer no document otherwise. Also use `isinstance(other, Mapping)` in
`_record_worktree` and `_forget_worktree`. Add tests for the scalar field and the scalar entry.

### F4 — Medium — a transient read fault wipes every other `worktrees.json` entry

`runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:335`

```python
        document = document or {}
```

The one guarded read at `:104` answers None on any `OSError` or `ValueError`. `_record_worktree`
then replaces the whole file with only the new entry (`:341-347`). A setup worktree recorded in the
lost entries can no longer push its branch (`CF206`) and its build result waits forever. The
repository archives the old file, but the live state is lost. Probe
`test_probe_transient_read_error_keeps_the_other_entries` (one `OSError` on the first read, a valid
file with a `staging` entry) shows the `staging` entry gone after a successful dispatch.

Smallest fix: when the pre-read is None, re-read at record time; write only when a document is
obtained. On an I/O fault, refuse the dispatch before `_worktree` and let the next loop retry. Never
build a replacement document from an unknown read.

### F5 — Medium — the duplicate-branch guard misses a local branch with no record

`runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:108-110`

```python
            branches = setup_branches(document)
            recorded = branches.get(story.id)
            intended = recorded or setup_branch(slug)
```

`dispatch_story_usecase.py:281-283`

```python
        if self._branch_missing(branch):
            start = self._main_start() if setup else self._start(command.story_id)
        self._git.worktree_add(self._home.work, worktree, branch, start)
```

The guard reads only `worktrees.json`. `RefreshWorktreesUseCase` drops an entry when its folder is
gone, but the local `refs/heads/setup/<slug>` survives `worktree_remove`. A second Story with the
same title slug therefore sees no record, `_branch_missing` is False, and `worktree_add` adopts the
first Story's branch with `start=None`. If the first worktree still holds that branch, git answers a
raw `CF999` instead of `CF610`. This is the round-2 M3 scenario; the record-only fix does not close
it. Probe `test_probe_duplicate_branch_with_no_record_is_adopted` (two setup Stories, one slug, a
local `refs/heads/setup/...`, no record) raises no `CF610`.

Smallest fix: before `_create`, refuse `CF610` when `refs/heads/<intended>` exists and no record
for this Story names it. Keep the "a branch that exists keeps its work" rule for `story/` branches
only.

### F6 — Low — a setup worktree with no record can push and open a `story/` branch

`runtime/celestia/shared/domain/rules/github_writes.py:153-155`

```python
        if setup_branch is not None:
            return branch == setup_branch and branch.startswith(SETUP_BRANCH_PREFIX)
        return branch.startswith(f"story/{story}-")
```

The gate decides "setup" only from the record. An absent or unreadable record (`setup_worktree.py:46-57`
answers None) falls through to the story rule. The worktree's HEAD is on `setup/<slug>` and holds
the setup commits; a `story/<id>-` branch created at that HEAD can be pushed and opened as a story
PR to `staging`, carrying the `config/` and workflow commits the Protected hook allowed earlier on
the setup branch. The Story record accepts this fallback ("A worktree with no setup record keeps its
story rule"), but the consequence is a bypass of the setup→main path. It needs a record loss
(a crash between launch and `_record_worktree`, or a torn file).

Smallest fix: pass the plan Story kind into `own_branch`, or treat a worktree whose current branch
starts `setup/` as setup and refuse `story/` branches. A record that is absent must not silently
grant the story rule to a worktree that was created for setup.

### F7 — Low — the shared guarded read is not used by the other `worktrees.json` readers

`runtime/celestia/shared/domain/rules/setup_worktree.py:4`

```text
is the record that proves which Story owns it. Every reader takes one guarded read: an absent, unreadable
```

The new helper is used by dispatch, the sync and the build result only. `RefreshWorktreesUseCase`
(`refresh_worktrees_usecase.py:47`, `:63`), `ParkStoryUseCase` (`park_story_usecase.py:60`) and
`ListWorktreesUseCase` (`list_worktrees_usecase.py:27`) still call `self._snapshots.read(WORKTREES)`
with no guard. A malformed file still raises out of `delivery.worktrees`, the first loop timer,
every 60 s, leaving `timer:delivery.worktrees` open and the file unrepaired. The new tests call the
three guarded use cases directly, so they cannot see this. The claim in the docstring, and the
commit message "a malformed one logs once", is true only for the new readers.

Smallest fix: route those reads through `load_worktrees` (return on None), or move the guard into
the snapshot repository so every reader gets it.

### F8 — Low — the first sync scans the whole `main` history, contrary to the record

`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:266`

```python
            subjects = self._git.commit_subjects(self._gate, staging_sha, head)
```

`staging_sha` is None when `origin/staging` does not exist (`:198-199`), and `commit_subjects` then
reads every subject of `head` (`git_api.py:141-147`). The handler docstring (`:255-256`) and the
spec say "a whole-history subject alone never matches". On the first sync it does. An old commit on
`main` whose subject starts with a setup Story id can write that Story `done` before its PR exists.
No test covers a repository with no `staging`.

Smallest fix: when `staging_sha is None`, pass an empty subject tuple and rely on the content proof,
or state the first-sync exception in the record and add a test.

### F9 — Low — three tests do not discriminate the behavior they name

1. `test_sync_staging_handler.py:1660` `test_should_write_the_setup_done_when_the_squash_subject_has_no_colon`.
   It also supplies `worktrees.json` (`:1668-1670`), so the content proof writes the `done`. With
   `mentions_story` reduced to `<id>:` only, all 7 setup tests still pass (mutation run).
2. `test_sync_staging_handler.py:1507` `test_should_write_the_setup_done_on_the_retry_after_a_refused_sync`.
   With a wrong implementation that falls back to `commit_subjects(gate, None, head)` when the
   range is empty, all 7 setup tests still pass (mutation run). The test cannot tell the branch
   content proof from a whole-history fallback.
3. `test_read_build_result_usecase.py:1502` `test_should_wait_when_a_setup_worktrees_record_is_missing`
   uses `NamedSnapshots({})`, so the whole file is absent. With an implementation that answers
   `False` when the document exists but has no entry for the worktree, the 5 selected tests still
   pass (mutation run). The round-2 M2 scenario (entry absent) is not covered.

Smallest fix: (1) drop the `worktrees.json` record from that test, as the clean test does; (2) give
the retry test a subject without the Story id; (3) add a test with a document that holds another
worktree's entry and no entry for this one.

## Checked, no finding

- Snapshot wiring: the new `test_runner_app` test fails when `snapshots=snapshots` becomes
  `snapshots=None` (mutation run), and `DeliveryController` holds one `ReadBuildResultUseCase` for
  both `hook.stop` and `delivery.build-result` (`delivery_controller.py:23,50,55`). The loop and
  the hook share the wired instance.
- Unknown read in `_pr_at_head`: the code answers None for a missing record and False for a
  different recorded branch (`read_build_result_usecase.py:337-343`). The named tests pass.
- The setup branch prefix and the `kind: setup` filter in `setup_branches` are consistent.
- One read per pass: `execute` and `execute_loop` reset the cache, and the malformed test sees one
  warning.
- The `_done_on` one-push rule and the third-path refusal are unchanged and still tested.
- A clean squash merge with a colon subject and a clean merge with no colon both write the `done`.

## Round-2 rows verified as fixed (not re-reported)

U1 (range base), U2 (own spec denied), U3 (grade base), U4 (quick flow), U5 (duplicate slug with a
record), U6 (reuse by record), U7 (third path), U8a/U8b, U9a/U9b, M1 (guarded read), M2 (unknown
waits), L1 (guard order), L3 (range instead of whole history, except F8). M3 is only partly fixed;
see F5.

## Smell pass on this diff

Shotgun Surgery — no; the new rule file owns the record logic. Feature Envy — no. Data Clumps —
`head` and `staging_sha` still travel together; acceptable at this size. Long Method — no.
Divergent Change — no. Duplicated Code — one: the guarded read is copied only into three readers,
and the other four readers were left behind (F7). Large Class — no. Long Parameter List —
`SyncStagingHandler` is unchanged. Primitive Obsession — `kind` stays a bare string, as the rest of
the plan code does. Message Chains — no. Dead Code — none. Speculative Generality — no.

## Verified / not verified

Verified by reading the source at `4cfa0bbd`, running the three target test modules (180 passed), and
running seven probes in a detached worktree:

- `{"worktrees": 5}` and `{"worktrees": ["bogus"]}` crash dispatch (F3).
- A transient read error drops another entry (F4).
- A squash merge then a revert writes `done` (F2).
- A `--no-ff` merge then a revert writes `done` (F2).
- The retry with a deleted head branch writes no `done` (F1).
- Two setup Stories with one slug and no record start on the other Story's branch (F5).
- The three mutation runs in F9 stay green.

Not verified: the full four gates (the verifier runs them), the full pytest suite, the live court,
and UAT `TC-9.4-01`. No VM was started. The temporary worktree was removed; no object file changed.
