# Review 1.20 — Blind Hunter, round 1

- Story: 1.20 Shared Role worktrees follow the current staging (`epics.md:838-856`)
- Diff: `18ad4d9d^..18ad4d9d` (merged by `803baa19`). Current code read at `705544b1`.
- Lens: Blind Hunter. Diff read with no trust in the spec.
- Model: Opus 5.5, effort high. Date: 2026-12-17.

## Scope and method

- Read the Story diff: `start_factory_usecase.py`, `test_start_factory_usecase.py`, `tests/uat/test-plan.md`, the spec, the UAT case.
- Later commits touched both code files (`961b4477` … `69a49623`). `_refresh_role_worktree` and `_stale_worktree` are unchanged at `705544b1` (`start_factory_usecase.py:361-395`). Story 9.6 added `_check_skills`, which reads the Role worktrees after the refresh (`start_factory_usecase.py:293-300`).
- Read the contract: `designs/04-egress-api/git.md:26` (Role worktree row), the Plan PR merge path (`execute_request_usecase.py:918`, squash merge), the PO skill (`skills/factory-po/SKILL.md:417-422`, work on `plan/<slug>`, push, open PR).
- Ran the Story tests in an exported copy (`git archive 705544b1`): 8 Story-related tests pass.
- Added one probe test in the scratch copy only (deleted after). It reproduces BH1. Result below.

## Probe for BH1

Probe steps, on real git repos through `_started_home`:

1. In `work/po`: `git switch -c plan/x`, commit `plan.md`, push `HEAD:refs/heads/plan/x`.
2. Put the same `plan.md` content on `staging` as a new commit. This is what a squash merge of the Plan PR does.
3. Run `celestia start` again (`target.execute`).

Observed output:

```
PROBLEMS [('worktree-stale:po', '.../home/work/po was not reset to origin/staging. It holds a commit that origin/staging lacks (8797145). The start left it alone. Push or discard its work, then start again.')]
HEAD==staging False
```

The Agent committed, pushed, and the runner merged. The worktree still does not move, and the problem stays open.

## Findings

| Id | Severity | Location |
| --- | --- | --- |
| BH1 | high | `start_factory_usecase.py:382` |
| BH2 | medium | `test_start_factory_usecase.py:1070` |
| BH3 | medium | `start_factory_usecase.py:369-385` |
| BH4 | medium | `start_factory_usecase.py:293-300` |
| BH5 | low | `start_factory_usecase.py:391-392` |
| BH6 | low | `start_factory_usecase.py:385` |
| BH7 | low | `start_factory_usecase.py:356-358` |
| BH8 | low | `designs/04-egress-api/git.md:26` |
| BH9 | low | `tests/uat/test-plan.md:661`, `sprint-status.yaml:58` |
| BH10 | low | `start_factory_usecase.py:369`, test file |

### BH1 — high — a squash-merged Agent commit keeps the worktree stale forever

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:382`

```python
            if self._git.merge_base(worktree, REMOTE_STAGING_BRANCH, HEAD) != head:
                self._stale_worktree(problem, worktree, f"a commit that origin/staging lacks ({head[:7]})")
```

- What is wrong: the Factory merges every Plan, Retro and Blueprint PR with a squash merge (`execute_request_usecase.py:918`, `:967`, `:1022`). A squash merge writes a new commit. The Agent's own commit on `plan/<slug>` never becomes an ancestor of `origin/staging`. The ancestor test therefore fails after every merged PR. The PO skill makes the PO work on `plan/<slug>` in its own worktree (`skills/factory-po/SKILL.md:417`) and has no step that returns the worktree to `origin/staging`.
- Effect: after the PO's first merged Plan PR, `work/po` never follows `origin/staging` again. AC4 ("a later start after the Agent commits its work … the worktree resets again and the health problem is removed") fails in the real flow. The Story goal (skills reach the PO, Architect, DM, Review Lead, Operations Director) fails after each Role's first PR. Probe above.
- Fix: count the work as safe when no remote ref lacks it, not when `origin/staging` holds it. Example: stale only when `git for-each-ref --contains HEAD refs/remotes/origin` is empty (the commit exists on no remote branch). Then move the worktree with a detached checkout (see BH6). The epic text "a commit `origin/staging` lacks" conflicts with AC4 under squash merges; reword AC2 with `bmad-correct-course` to "a commit no remote branch holds". Add a test that commits, pushes, squash-merges, and starts again.

### BH2 — medium — the AC4 test proves "work deleted", not "Agent committed its work"

`runtime/celestia/modules/control/usecases/test_start_factory_usecase.py:1070`

```python
    (home / "work/po/plan.md").unlink()
```

- What is wrong: AC4 in `epics.md:854-855` is "a later start after the Agent commits its work". The test deletes the uncommitted file, so it tests the dirty-to-clean path only. The spec reworded AC4 to "the Agent's work is gone", and its AC table says "Gap: none". The commit path (BH1) has no test, so the suite gives a false pass for AC4.
- Fix: add a test where the Agent commits, pushes and the commit reaches `origin/staging` the way the runner does it (squash), then a start resets the worktree and closes the problem. Keep the unlink test as an extra case.

### BH3 — medium — the reset can run under a live shared Agent and drop an edit

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:369-385`

```python
        changes = self._git.status(worktree)
        ...
            self._git.reset_hard(worktree, REMOTE_STAGING_BRANCH)
```

- What is wrong: `celestia start` keeps a live shared Agent (`_launch_shared_agents`, `start_factory_usecase.py:410-415`). The refresh runs before that, with no check that the Role's session is live. A live Agent can write a tracked file after `status` returns empty and before `reset --hard`. The reset then drops that edit. This breaks the spec rule "a dirty tree is never dropped". A live Agent can also see its project files and skills change under it in the middle of a turn.
- Fix: skip the refresh for a Role whose registered session is live or whose lock is held (the same test `_launch_shared_agents` uses), and leave the problem state unchanged for that Role. Add a test with a live registered session.

### BH4 — medium — a stale worktree can refuse the whole start with CF614

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:293-300`

```python
        for role in SHARED_ROLES:
            worktree = self._home.work / role
            role_missing = missing_skills(
                found.needs, lambda name, folder=worktree: self._skills.exists(folder, name)
            )
            if role_missing:
                raise FactoryError(ErrorCode.SKILL_MISSING, role_skill_message(role_missing, worktree))
```

- What is wrong: the spec says "the start still succeeds when a worktree is stale". Story 9.6 now reads each Role worktree after the refresh. A stale worktree that lacks a newly declared skill refuses the start with `CF614`. With BH1, every Role worktree is stale after its first merged PR, so the first new skill on `staging` blocks every start until the User resets the worktree by hand.
- Fix: fix BH1 first; then confirm with the owner of 9.6 that a refusal is the intended result for a stale worktree, or open the `worktree-stale:<role>` problem and continue. Add a test for a stale worktree plus a new skill need.

### BH5 — low — the remedy text is wrong for both blockers

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:391-392`

```python
            f"{worktree} was not reset to {REMOTE_STAGING_BRANCH}. It holds {blocker}. "
            "The start left it alone. Push or discard its work, then start again."
```

- What is wrong: an uncommitted change cannot be pushed; it must be committed first. A commit that was pushed does not clear the problem (BH1); only a merge without squash would. The User follows the text and the problem stays.
- Fix: name the real remedy for each blocker. For a change: "commit and push it, or discard it". For a commit: say what clears it after the BH1 fix. Same text in `skill_check.py:99-100` (`role_skill_message`).

### BH6 — low — the reset moves the Agent's branch and keeps the worktree attached

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:385`

```python
            self._git.reset_hard(worktree, REMOTE_STAGING_BRANCH)
```

- What is wrong: when the Agent's worktree is on its own branch (`plan/<slug>`) and `HEAD` is an ancestor of `origin/staging`, `reset --hard` moves that branch to `origin/staging`. The worktree stays on the branch. The docstring of `_prepare_work_clone` (`start_factory_usecase.py:338`) says every worktree is on a detached HEAD. The next `celestia push` of that branch name then pushes `staging` content under the Agent's branch.
- Fix: move the worktree with a detached checkout of `origin/staging` (`git checkout --detach origin/staging` after the clean check), not a branch reset. Add a test on a named branch.

### BH7 — low — a recreated worktree keeps an open stale problem

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:356-358`

```python
            if not self._git.is_repository(worktree):
                self._git.worktree_add_detached(work, worktree, REMOTE_STAGING_BRANCH)
                continue
```

- What is wrong: a User who deletes a stale worktree to "discard its work" gets a fresh worktree on `origin/staging`. The `worktree-stale:<role>` problem stays open, and the start summary reports it, until one more start. The spec chose this ("only a real reset closes it"), but a fresh worktree on `origin/staging` is the cleanest state there is. The absent-worktree test (`test_start_factory_usecase.py:1080`) starts with no open problem, so it cannot see this.
- Fix: call `self._health.remove(problem)` after `worktree_add_detached` too. Open the problem before the test removes the folder.

### BH8 — low — the design row still says "only when absent"

`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/git.md:26`

```
| Role worktree | `git worktree add --detach <work>/<role> origin/staging`, only when absent; ...
```

- What is wrong: the code resets an existing worktree. The spec named this design gap for `bmad-correct-course`; the design is unchanged at `705544b1`. The health key `worktree-stale:<role>` is in no design file.
- Fix: file the correction with `bmad-correct-course`, including the BH1 rule change.

### BH9 — low — the Story is merged with no UAT run and a stale tracker

`tests/uat/test-plan.md:661`, `.ai-aftifacts/implementation-artifacts/sprint-status.yaml:58`

```
| TC-1.20-01 | ... | Critical | PENDING | ...
  1-20-shared-role-worktrees-follow-staging: backlog
```

- What is wrong: the code is on `main` since `803baa19`. The UAT case never ran, the spec status is `in-review`, and the tracker says `backlog`. TC-1.20-01 also does not test BH1: Part B uses an uncommitted file only.
- Fix: add a Part C to TC-1.20-01: commit on `plan/<slug>`, push, merge with squash, start, expect a reset and a closed problem. Run it on the VM in the close-out.

### BH10 — low — test and edge gaps

- `start_factory_usecase.py:369`: `self._git.status(worktree)` uses `_local`, which raises `FactoryError` `UNKNOWN` on a non-zero exit (`git_cli_api.py:337-338`). A worktree with a `.git` file but a broken admin folder aborts the whole start before the `head is None` guard (`:377`) can open the problem. The guard covers only a case `status` already raised on.
- `test_start_factory_usecase.py:1007`: the reset test asserts `work/po` only. The other four Role worktrees are not checked.
- No test for CLEAN_CURRENT with an open problem (no reset, problem closed) and no test for the `head is None` branch.
- Fix: catch the `status` failure and open the problem with the git error; assert all five Roles in the reset test; add the two missing cases.

## Blockers and deferrals

| Id | Blocks the Story | Reason |
| --- | --- | --- |
| BH1 | yes | AC4 fails in the Factory's real flow; the Story goal fails after each Role's first PR. |
| BH2 | yes | The AC4 test gives a false pass; it must hold the commit path that BH1 fixes. |
| BH3 | yes | It can drop an Agent's edit, which the Story says never happens. |
| BH4 | no, defer | Interaction with Story 9.6. Blocker for deferral: BH1 fixed, then the owner of 9.6 confirms CF614 is intended for a stale worktree. |
| BH5 | no, defer | Wording. Blocker: fix with BH1, since the right text depends on the new rule. |
| BH6 | no, defer | Needs a named-branch Agent worktree whose head is already in `staging`. Blocker: fix with BH1, same code line. |
| BH7 | no, defer | Clears on the next start. Blocker: none. |
| BH8 | no, defer | Doc drift. Blocker: `bmad-correct-course` approval by the User. |
| BH9 | no, defer | Process. Blocker: VM run in the Epic 1 close-out. |
| BH10 | no, defer | Test and edge gaps. Blocker: none. |

## Counts

- high: 1
- medium: 3
- low: 6

## Verdict

FAIL. BH1 breaks AC4 and the Story goal in the real squash-merge flow. BH2 hides it. BH3 can drop an Agent's edit.
