# Verify report — the Wiki publish owns its gate worktree

Branch `fix/reconcile-claimed`, head `f376d915`, base `main` at `48d90174`. Worktree
`/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/opencode/cf-fix-reconcile`. Four changed
files: the fix report, `publish_wiki_handler.py`, its test file, `branches.py`. No other change.

**Verdict: PASS.** The code does what the report says. The four gates pass, the regression test is red
before the fix and stays red under the mutation, and the side effects hold. One report claim is
incomplete: the live-court dispatch was caused by the board sync clearing `merge/`, not by this fix.
The fixed tree was never deployed in the guest. See "Live court".

## Gates

Run in the verify worktree, in the order AGENTS.md gives.

| # | Gate | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | **6203 passed**, 0 failed (503 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Count matches the fix report exactly.

## Red before the fix

Method: keep the branch's test file, put back the `48d90174` handler only
(`git show 48d90174:<path> > <path>`), run the one regression test.

```text
FAILED .../test_publish_wiki_handler.py::test_should_launch_the_dev_when_a_sent_back_story_is_reclaimed_after_a_refused_wiki_publish
1 failed
runtime/.../test_publish_wiki_handler.py:644: assert 0 == 1
```

`test_publish_wiki_handler.py:644` is:

```python
assert sum(isinstance(command, LaunchSessionCommand) for command in bus.commands) == 1
```

Same failure mode the fix report quotes.

## Mutation

On the fixed handler, make publish reset `merge/` again:
`worktree = self._gate / WIKI_WORKTREE` → `worktree = self._gate / MERGE_WORKTREE`
(`publish_wiki_handler.py:221`).

```text
runtime/.../test_publish_wiki_handler.py:644: assert 0 == 1
1 failed in 0.12s
```

Mutation kills the test. Handler restored; `git status` clean; the 15 tests in the file pass again.

## Side effects

| Check | Evidence |
| --- | --- |
| Publish still reads the Wiki and writes the publish tree | `publish_wiki_handler.py:95` reads `factory_wiki_pages(self._wiki)`; `:105` `self._copy(worktree, prefix, pages)` writes into the tree `_worktree` returns, now `gate/wiki` |
| Plan read still uses `gate/merge` | `runner_app.py:528`, `:884`, `:899`, `:919-920` build `YamlPlanRepository(home.gate / MERGE_WORKTREE, ...)` |
| Board sync still uses `gate/merge` | `sync_staging_handler.py:97` drift read, `:114` `_wake_dm`, `:185` `_merge_and_push` reset+merge; unchanged by the diff |
| No second worktree left behind | `_worktree` (`:221-227`) reuses `gate/wiki` when it is a repository, else `worktree_prune` + one `worktree_add_detached`. Scratch real-git run: two publishes → `worktree list` = main + `merge` + `wiki`, no duplicate; the `wiki` folder is one persistent checkout, the same pattern as `readiness/` and `approve/` |
| A refused publish no longer touches `merge/` | Regression test asserts `read_spec_status(merge / STORY_SPEC) == "draft"` after `PLAN_PATH_REFUSED` (`test:645`). Scratch real-git run: fixed algorithm leaves `merge` at `draft`, `wiki` at `done`; the pre-fix algorithm on `merge` moves it to `done` |

Real-git scratch check (`/tmp`, removed after):

```text
== fixed: wiki worktree twice ==
gate        [master]
gate/merge  (detached)   merge spec: status: draft
gate/wiki   (detached)   wiki spec:  status: done   files: index.md
== pre-fix: algorithm on merge instead ==
merge spec after publish: status: done
```

## Live court

VM `factory-lab` started, read, stopped; `tart-box status` says `factory-lab is off`.

| Fact | Source |
| --- | --- |
| The guest ran the pre-fix tree: `a00a65aa` handler has 0 `WIKI_WORKTREE`, 2 `MERGE_WORKTREE`; `gate/` holds `state merge readiness approve`, no `wiki` | guest `runtime/a00a65aa.../.../publish_wiki_handler.py`, `ls gate/` |
| A refused publish still reset `merge/` at 21:03:51 and left it on `origin/wiki/2026-12-04` | runner.err.log traceback `CF412 ... factory-plan.yaml ... nothing was pushed`; merge reflog `21:03:50 reset: moving to origin/wiki/2026-12-04` |
| The board sync then cleared it at 21:03:54 | merge reflog `21:03:54 reset: moving to origin/staging`, then `merge origin/main` → `ee410bb` |
| A claimed Story with `lab_loop 1` did dispatch a Dev | run log `21:04:09.325 claimed → building, lab_loop 1`; Dev transcript `d65ca271…` first `timestamp 2026-12-04T21:03:57.957Z` in the `todo-cli.1` worktree |
| The poisoned snapshot still reads `done` | `git show dfe12c6:.ai-aftifacts/specs/spec-todo-cli/stories/1-package-store-entry-point.md` → `status: 'done'`; `origin/staging` at `8e73e01` → `status: 'draft'` |

The fix report says "a fresh runner with an empty registry dispatched the same claimed run in one
tick". The registry was empty (21:08:58 `sessions: []`), and the dispatch did happen. But the log shows
the board sync reset `merge/` to `origin/staging` three seconds before the launch. The clean tree, not
the fix, enabled that dispatch: the guest kept running `ad64a7f` (the 21:05 traceback still names that
tree), and the deployed `a00a65aa` carries the old handler. The live symptom therefore matches the
diagnosis (a clean plan tree dispatches the claimed Story) but does not exercise this fix.

## Report claims checked

| Claim | Result |
| --- | --- |
| Publish moves to `gate/wiki/`, `merge/` stays on `origin/staging` | True (`publish_wiki_handler.py:203-227`, `branches.py:21`) |
| Four gate counts (6203 passed) | True |
| Plan read and board sync keep `gate/merge` | True |
| No guard weakened, no design file edited | True; diff touches no rule or design file |
| Live court dispatched the claim after the fix | Not proven. The guest never ran the fix; the board sync cleared `merge/` at 21:03:54 |
| Design layout names `gate/` as `state/` + `merge/` | True: `designs/01-project-structure/README.md:129`. It also omits `readiness/` and `approve/`. Documentation gap, not a code defect |

## Safe to merge

Yes. The change is two lines of path plus one constant; it removes exactly the write that poisoned the
plan read, and the regression test fails without it and under the reverted path. No guard, contract or
design file changes.

Follow-ups, none blocking merge:

- Correct the fix report's live-court sentence: the enabler was the sync reset at 21:03:54, not the fix.
- Deploy the fixed tree and rerun the live court once, so a refused publish is shown to leave `merge/`
  on `origin/staging` in the guest.
- The `gate/` layout line in `designs/01-project-structure/README.md:129` needs `wiki/` (and already
  lacked `readiness/`, `approve/`); propose it with `bmad-correct-course`.
