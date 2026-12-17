# Review 1.20 — Edge Cases Hunter, round 1

- Story: 1.20 "Shared Role worktrees follow the current staging" (`epics.md:838-856`).
- Diff: `18ad4d9d^..18ad4d9d`. Current code read at `705544b1`.
- Later commits on the touched files (`69a49623` … `961b4477`) do not change `_refresh_role_worktree` or `_stale_worktree`. Story 9.6 (`70c206cd`, `eb0d3102`) adds a per-Role skill check that reads the Role worktrees after the refresh; EC1 names its effect.
- Lens: forgotten corner cases only.
- Model: Opus 5.5, effort high.

## Verdict

**FAIL.** EC1 breaks AC 4 in the Factory's own merge flow. EC2 and EC3 break the spec rule "the start still succeeds when a worktree is stale".

| Severity | Count | Ids |
| --- | --- | --- |
| high | 1 | EC1 |
| medium | 3 | EC2, EC3, EC4 |
| low | 1 | EC5 |

## Proof method

Scratch tree from `git archive 705544b1`. One probe file beside the Story tests, using the Story's own helper `_started_home` (real git repos, real `GitCliApi`). Command:

```
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/modules/control/usecases/test_ec_probe.py -s -q
```

Result: 5 passed. Each probe asserts or prints the defect. Output lines are quoted under each finding. The scratch tree is removed.

## Findings

### EC1 — high — a squash-merged Agent commit keeps the worktree stale forever

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:380-384` (at `705544b1`):

```python
        if head != staging:
            # `HEAD` is contained in `origin/staging` only when it is the merge base of the two.
            if self._git.merge_base(worktree, REMOTE_STAGING_BRANCH, HEAD) != head:
                self._stale_worktree(problem, worktree, f"a commit that origin/staging lacks ({head[:7]})")
                return
```

**Corner case.** The Agent's commit reaches `staging` under another SHA. Every Plan PR and Retro PR merges by squash: `github_gh_api.py:334` `arguments = ["pr", "merge", str(number), "--squash", "--match-head-commit", sha]`, called from `execute_request_usecase.py:2298`. The PO skill (`skills/factory-po/SKILL.md:417`) tells the PO to work "on a `plan/<slug>` branch, and commit". No Role skill tells the Agent to go back to `origin/staging` after the merge.

**What happens.** After the PO's first Plan PR merges, `work/po` `HEAD` is the PO's own commit. It is never an ancestor of `origin/staging`. Every later start opens `worktree-stale:po` again and never resets `work/po`. The Story's goal (skills and project files follow `staging`) stops working for the PO, the Review Lead and the Operations Director after their first merged PR. AC 4 ("a later start after the Agent commits its work … the worktree resets again and the health problem is removed") fails in the normal flow.

**Proof.** Probe `test_probe_squash_merged_plan_stays_stale`: the PO commits `plan.md` on `plan/x`; `staging` gets the same file under a new SHA; `main` moves; two starts run.

```
PROBE squash: ['worktree-stale:po'] ['worktree-stale:po'] True
PROBE diff vs origin/staging: ' intent.md | 1 -\n 1 file changed, 1 deletion(-)\n'
```

The plan is fully on `staging`; the only difference is the newer `intent.md`. The problem stays after both starts, and `HEAD` stays on the PO commit.

**Seen in the field.** `tests/uat/run/` holds this problem from a real court:

```
worktree-stale:po … /Users/admin/.celestia/bmad-labs-celestia-factory-test/work/po was not reset to origin/staging. It holds a commit that origin/staging lacks (8719073). …
```

`tests/uat/run/2026-12-07-01/log.md:27` also lists `worktree-stale:po` at the end of the court.

**Made worse by Story 9.6.** `_check_skills` (`start_factory_usecase.py:294-300`) refuses the start `CF614` when a Role worktree lacks a skill that `staging` declares: `role_skill_message` says "push or discard its work so it can follow origin/staging". With EC1, the work is already pushed and merged, so "push" cannot clear it. The first `staging` change that adds a declared skill then blocks every start until the User discards the worktree by hand.

**Test gap.** `test_should_remove_the_stale_problem_when_a_later_start_resets_the_worktree` deletes an uncommitted file. It does not commit, push or merge, so AC 4's "after the Agent commits its work" has no test.

**Suggested fix.** A design decision, through `bmad-correct-course`. A pure content check does not work: the runner's `approved_by:` commit sits only on the PR branch, so the local plan file differs from `staging`. Options:
1. Treat `HEAD` as merged when the runner recorded a merge of a PR whose pushed head contains `HEAD` (`merge:<pr>:<sha>` in the records, with `HEAD` an ancestor of `<sha>` in the gate clone).
2. After a squash merge, the merge path resets the author's clean Role worktree to `origin/staging` (it knows the PR's head SHA).
Add a test that commits, pushes, squash-merges, then starts.

### EC2 — medium — a left-over `index.lock` refuses the whole start

`start_factory_usecase.py:385`:

```python
            self._git.reset_hard(worktree, REMOTE_STAGING_BRANCH)
```

**Corner case.** An Agent's `git` command crashed or was killed in `work/po` and left `.git/worktrees/po/index.lock`. `git status` still answers clean (it skips the index write), so the refresh reaches `reset_hard`.

**What happens.** `GitCliApi._local` raises `FactoryError(ErrorCode.UNKNOWN, …)`. Nothing catches it in `_prepare_work_clone`, so the start refuses before any Agent launches. Before this Story the start skipped an existing worktree and went on. The spec says "the start still succeeds when a worktree is stale".

**Proof.** Probe `test_probe_index_lock_refuses_start`:

```
PROBE lock: ErrorCode.UNKNOWN git reset failed: fatal: Unable to create '…/home/work/.git/worktrees/po/index.lock':
```

**Suggested fix.** In `_refresh_role_worktree`, catch `FactoryError` from the git calls and open `worktree-stale:<role>` with the git message as the blocker. Add a test with a lock file.

### EC3 — medium — an unregistered worktree folder refuses the whole start

`start_factory_usecase.py:369`:

```python
        changes = self._git.status(worktree)
```

**Corner case.** `work/po` exists with its `.git` file, but its admin entry `work/.git/worktrees/po` is gone (removed by hand, or lost in a partial repair). `GitCliApi.is_repository` (`git_cli_api.py:58-59`, `return (path / ".git").exists()`) says yes, and `worktree_prune` keeps nothing to prune.

**What happens.** `status` runs before the "cannot read" branch at line 377, and `_local` raises. The start refuses `UNKNOWN`. The spec's Implementation Notes say "A missing `HEAD` or `origin/staging` SHA (a worktree git cannot read) is treated as a blocker, not as a clean tree". The code reaches that branch only when `status` succeeds, so an unreadable worktree crashes the start instead.

**Proof.** Probe `test_probe_unregistered_worktree_refuses_start`:

```
PROBE unregistered: ErrorCode.UNKNOWN git status failed: fatal: not a git repository: (null)
```

**Suggested fix.** Same as EC2: one `try`/`except FactoryError` around the refresh, which opens the stale problem with the git message. Add a test.

### EC4 — medium — a live Agent's edit between the check and the reset is lost

`start_factory_usecase.py:369-385`: `status`, then `ref_sha` twice, then `merge_base`, then `reset_hard`. Four git processes run between the clean check and the reset.

**Corner case.** `celestia start` keeps a shared Agent whose session is live (`_launch_shared_agents`, "Keep each shared Agent whose registered session is live"). `_prepare_work_clone` runs before that, so the refresh acts on a worktree an Agent may be writing to at that moment.

**What happens.** An Agent write to a tracked file after `status` and before `reset_hard` is discarded by `git reset --hard`, with no problem opened and no log line. A commit made in that window is orphaned (only the reflog keeps it). This breaks the spec rule "an Agent commit and a dirty tree are never dropped". The window is short (tens of ms), so this is rare, but it is silent.

**Proof.** Probe `test_probe_write_between_check_and_reset_is_lost` writes `README.md` from inside `merge_base` (the Agent's write in the window):

```
PROBE toctou: 'product\n' []
```

The Agent's text `agent edit\n` is gone, and no problem is open.

**Suggested fix.** Do not refresh the worktree of a Role whose session is live or whose session lock is held (the same test `_launch_shared_agents` uses); open no problem for it, and let the next start refresh it. Or move the refresh after the live check. Either way needs a test with a live session.

### EC5 — low — the stale problem stays open after the User deletes the worktree

`start_factory_usecase.py:356-358`:

```python
            if not self._git.is_repository(worktree):
                self._git.worktree_add_detached(work, worktree, REMOTE_STAGING_BRANCH)
                continue
```

**Corner case.** `worktree-stale:po` is open. The User follows the message ("Push or discard its work, then start again") and discards by deleting `work/po`.

**What happens.** The start recreates `work/po` on `origin/staging`, but `continue` skips `self._health.remove(problem)`. `celestia status` reports a stale worktree that is fresh. A second start clears it. The spec chose this on purpose ("The absent-worktree path does not close a stale problem: only a real reset closes it"), but the problem then reports something false for one start.

**Proof.** Probe `test_probe_problem_survives_recreated_worktree`:

```
PROBE recreated: ['worktree-stale:po']
```

**Suggested fix.** Remove the problem after `worktree_add_detached`: a new worktree on `origin/staging` is the cleanest state there is.

## Checked, no finding

| Corner case | Result |
| --- | --- |
| Detached `HEAD` vs a branch | Both read through `rev-parse HEAD`. A contained branch is moved to `origin/staging` by the reset; no commit is lost. |
| Untracked-only files | `status` uses `--untracked-files=all`, so they count as dirty. Safe. |
| Ignored files | Not in `status`; `reset --hard` keeps them. Safe. |
| Stash | A stash is a ref, not in the worktree; `reset --hard` keeps it. |
| `origin/staging` missing | `ref_sha` answers `None`, so the problem opens; the fetch before it raises on failure, as before this Story. |
| Lab worktree vs Role worktree | The loop walks `SHARED_ROLES` only; `work/lab-*` is never touched. |
| Two starts racing on the key | The key is fixed per Role, `add` keeps `since`, so a repeat is harmless. The health file's read-modify-write without a lock is pre-existing, shared by every caller, and not this Story's. |

## Blocking and deferral

| Id | Blocks the Story? | Reason |
| --- | --- | --- |
| EC1 | Yes | AC 4 fails in the normal Plan and Retro flow, and the field shows it. Needs a `bmad-correct-course` decision on what "merged" means. |
| EC2 | Yes | Breaks the spec rule "the start still succeeds when a worktree is stale". Fix is small (shared with EC3). |
| EC3 | Yes | Same rule; the spec's own "cannot read" note is unreachable for this case. |
| EC4 | Can defer | Rare window. Blocker for deferral: a design call on refreshing a live Agent's worktree, with a ticket. |
| EC5 | Can defer | Self-heals on the next start. |
