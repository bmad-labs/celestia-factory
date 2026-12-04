# Fix report — a send-back re-dispatches no Dev

Branch `fix/reconcile-claimed`, base `48d90174`. Run observed:
`tests/uat/run/2026-12-05-03/`, product `bmad-labs/celestia-factory-test`, runtime tree `ad64a7f`.

## Cause

`PublishWikiHandler._worktree` detached and reset the gate's `merge/` worktree to the publish base
(`publish_wiki_handler.py:219-226` before the fix):

```python
        merge = self._gate / MERGE_WORKTREE
        if self._git.is_repository(merge):
            self._git.worktree_detach(merge)
            self._git.reset_hard(merge, base)
```

The plan is read from that same folder:
`DispatchStoryUseCase` and `SetRunStateUseCase` get
`YamlPlanRepository(home.gate / MERGE_WORKTREE, ...)` (`runner_app.py:521-528`, `:884-920`).
`YamlPlanRepository._with_spec` sets each Story's status from the spec at that tree
(`yaml_plan_repository.py:59-62`).

From 20:38 the publishing loop cut a Wiki publish every minute. `_cut` reset `merge/` to
`origin/wiki/2026-12-04` and committed the pages; then `_check_paths` refused the commit because it
also changed `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`
(`publish_wiki_handler.py:106`, `:181-189`). The refusal runs after the reset, so `merge/` stayed on
the Wiki branch. That branch holds a snapshot where `todo-cli.1`'s spec is `status: 'done'`
(`git show origin/wiki/2026-12-04:.ai-aftifacts/specs/spec-todo-cli/stories/1-package-store-entry-point.md`),
while `origin/staging` `8e73e01` holds `status: 'draft'`.

`DispatchStoryUseCase.execute` answered `DispatchPresenter(story_id, False)` for that `done` status
(`dispatch_story_usecase.py:96-97`) before any session launch. The presenter is not an error, so:

- `SetRunStateUseCase._dispatch` saw no exception and logged nothing (`set_run_state_usecase.py:201-210`).
- `ReconcileRunsUseCase` treated `not dispatched` as a refusal to retry later
  (`reconcile_runs_usecase.py:110-112`), and the next tick read the same poisoned tree.

Evidence:

| Fact | Source |
| --- | --- |
| Send-back at 20:46:45 returned OK; no `session.started` after 20:42:12 | DM transcript `3f73de28…jsonl`; `labs/lab-1/agents/lab-1-dev/sessions.jsonl` |
| No dispatch refusal in the runner log; only `publishing.loop` failures from 20:38 | `logs/runner.err.log` |
| The Dev session ended `story-end` at 20:42:12 (no live guard involved) | same log, `:113-114` |
| `gate/merge` reflog shows `reset: moving to origin/wiki/2026-12-04` every minute from 20:38 | `git -C gate/merge reflog` |
| `origin/wiki/2026-12-04` holds `todo-cli.1` `status: 'done'`; `origin/staging` holds `draft` | `git show` of both commits |
| A fresh runner with an empty registry dispatched the same claimed run in one tick | guest log 21:03:57, `session.started d65ca271` |

The runner restart at 20:54 did not help: the next publishing tick reset `merge/` again, and the
reconcile pass read `done` again. The guard itself is correct (AD-6 forbids re-dispatching a `done`
spec); the tree it read was wrong.

## Fix

The Wiki publish owns its worktree: `gate/wiki/`, detached at the publish base. `merge/` stays where
the board sync leaves it, on `origin/staging`, so the claim path reads the Story's real status.

- `shared/domain/constants/branches.py`: new `WIKI_WORKTREE = "wiki"`.
- `publishing/commands/handlers/publish_wiki_handler.py`: `_worktree` uses `gate/wiki/`; docstrings
  name the separation.
- Existing publish tests read their files from `gate/wiki/`.

No guard is weakened and no design file is edited.

## Regression test

`test_should_launch_the_dev_when_a_sent_back_story_is_reclaimed_after_a_refused_wiki_publish` in
`runtime/celestia/modules/publishing/commands/handlers/test_publish_wiki_handler.py`.

It builds the run log `claimed → building → build-result in-review → validating → claimed, lab_loop 1`,
no live Dev, a refused Wiki publish into the gate, and then runs the real `ReconcileRunsUseCase` with
the real `DispatchStoryHandler`/`DispatchStoryUseCase`. It asserts one `LaunchSessionCommand` and that
the merge tree still reads `draft`.

Red before the fix:

```text
>       assert sum(isinstance(command, LaunchSessionCommand) for command in bus.commands) == 1
E       assert 0 == 1
```

With the spec assertion first, the same case failed with `assert 'done' == 'draft'` at
`read_spec_status(merge / STORY_SPEC)`.

## Gates

| # | Gate | Count |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6203 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Blockers and open items

- The design package names the gate clone as `state/` + `merge/`
  (`designs/01-project-structure/README.md` "Layout on the User's Mac"). It also omits the existing
  `readiness/` and `approve/` worktrees. `gate/wiki/` follows that pattern; the layout line is a
  documentation gap for the User to correct with `bmad-correct-course`.
- The UAT scenario still needs a live rerun after this and the duplication fix; the run folder was
  not edited.
- The guest court was booted to read the runner log. Its launchd runner dispatched the pending claim
  at 21:03:57 (session `d65ca271`, head `5985cf6`) before `celestia stop`; the guest state now holds
  that extra `building` record. No product repo, design file or `tests/uat/run/` file was changed.
