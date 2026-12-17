# Review 1.20 — Edge Cases Hunter, round 2

- Story: 1.20 "Shared Role worktrees follow the current staging".
- Diff: `9e8f2e7b..ce4e7d19` (`diff-r2.patch`: `start_factory_usecase.py`, `test_start_factory_usecase.py`, `skill_check.py`).
- Lens: forgotten corner cases only. Round-1 findings EC1-EC5 re-checked.
- Model: Opus 5.5, effort high.

## Verdict

**FAIL, narrow.** EC2, EC3, EC5 are fixed. EC1 is fixed for the normal runner merge. EC4 is fixed except a smaller residual window. Round 2 adds two new defects worth a fix before merge (R2-1, R2-2) and three smaller ones.

| Id | Severity | Short |
| --- | --- | --- |
| R2-1 | medium | A replayed merge request records a SHA that never merged; the next start resets that commit away |
| R2-2 | medium | One `git merge-base` per recorded merge per stale Role; the start passes the CLI's 30 s answer limit |
| R2-3 | medium | A Role folder without `.git` still refuses the whole start (`CF` UNKNOWN) |
| R2-4 | low | A live Agent's worktree stays behind with no log line and no health problem |
| R2-5 | low | Residual race: a Role session launched after `_running_roles` is reset under |

## Proof method

Scratch tree from `git archive ce4e7d19`. Probe file beside the Story tests, with the Story's own helpers `_started_home`, `_commit_in`, `_record_merge` (real git, real `JsonlRecordRepository`). The Story's test file passed first: `91 passed`. Scratch tree removed after.

## Round-1 findings

| Id | Status | Evidence |
| --- | --- | --- |
| EC1 squash merge stale forever | Fixed for runner merges | `_held_by_staging` (`start_factory_usecase.py:431-439`) accepts `HEAD` as an ancestor of a recorded `merge:<pr>:<sha>`. Every merge path writes the Agent's requested `sha`, not the runner's `approved_by:` head (`execute_request_usecase.py:919`, `:969`, `:1023`), so the SHA is in the work clone. Tests: `test_should_reset_the_worktree_when_the_runner_squash_merged_the_agents_commit`, `..._made_commits_before_the_merged_head`, `..._a_commit_came_after_the_merged_head`, `..._when_no_merge_was_recorded`. Residual: a merge the runner did not record (User merge on GitHub, a PR head not in the object store) stays stale on the safe side; the remedy now names `git -C <wt> checkout --detach origin/staging`. New defects R1-adjacent: R2-1, R2-2. |
| EC2 `index.lock` refuses start | Fixed | `try`/`except FactoryError` around the whole refresh (`:417-428`). Test `test_should_open_the_stale_problem_and_start_when_git_cannot_write_the_worktree`. A detach that succeeds and a reset that fails leaves a detached, clean `HEAD`; next start retries. No commit lost. |
| EC3 unregistered worktree refuses start | Fixed | Same `except`. Test `test_should_open_the_stale_problem_and_start_when_the_worktree_is_not_registered`. |
| EC4 live Agent edit lost | Mostly fixed | `_running_roles(pin)` skips a Role whose session is live or whose lock is held (`:372-376`). Residual window: R2-5. Silent skip: R2-4. |
| EC5 problem survives recreated worktree | Fixed | `self._health.remove(...)` after `worktree_add_detached` (`:370`). Test `test_should_close_the_stale_problem_when_the_start_creates_the_worktree`. |

## Findings

### R2-1 — medium — a replayed merge request records a SHA that never merged

`execute_request_usecase.py:875-881` (Plan), `:933-937` (Retro), `:1285`, `:1297` (Story):

```python
        if state.merged_at is not None:
            ...
            return self._done(request, submitted, now, f"PR {pr} was already merged", f"merge:{pr}:{sha}")
```

`sha` is the request's SHA. `_check_pr(state, sha)` (`:2169-2176`, "the PR stands at the SHA the request names") runs only after this branch. So a merge request for an already-merged PR at any SHA answers `done` with `merge:<pr>:<that sha>`.

`_merged_heads` (`start_factory_usecase.py:441-455`) trusts every such key as "staging holds this work". Trigger: PR 7 merged at X; the PO commits Y on top in `work/po` and asks to merge PR 7 at Y (a retry, or a wrong PR number). The runner answers "PR 7 was already merged" and writes `merge:7:Y`. Next start: Y is ancestor-or-equal of a "merged" head, so `worktree_detach` + `reset_hard` move `work/po` off Y. Y is not on `staging`. An unpushed Y survives only in the reflog. This breaks "an Agent commit is never dropped".

The start side is shown by the Story's own test `test_should_reset_the_worktree_when_the_agent_made_commits_before_the_merged_head`: it records an unpushed SHA and the start resets to it. The record alone decides.

Guard: in the already-merged branches write `state.head_sha` (the frozen merged head), not the request `sha`; or in `_merged_heads` skip records whose `outcome` is "already merged".

### R2-2 — medium — merge scan cost grows with every merge; the start passes the 30 s answer limit

`start_factory_usecase.py:439`:

```python
        return any(self._git.merge_base(worktree, merged, HEAD) == head for merged in self._merged_heads())
```

One `git merge-base` process per `merge:` key, per Role whose `HEAD` is not in `origin/staging`, and `_merged_heads` re-reads the whole `requests.jsonl` plus archives per Role. Every Story merge also writes a `merge:` key, so the list grows for the life of the product. The start runs in the runner; the CLI waits `RUNNER_ANSWER_TIMEOUT = timedelta(seconds=30)` (`timings.py:74`, "every method answers within that time").

Probe: 5 Role worktrees each with one unmerged commit, 300 `merge:` records, `main` moved.

```
PROBE scan seconds: 22.62 [... five worktree-stale problems ...]
PROBE baseline seconds: 0.89        (same, 0 records)
```

About 15 ms per call. A Role with work in progress (normal for the PO between Plan PRs) pays this on every start. A few hundred more merges passes 30 s and the CLI loses the answer. The long scan also widens the R2-5 window.

Guard: one git call for all heads, for example `git rev-list --ignore-missing -n1 HEAD --not <sha...>` (empty answer means `HEAD` is reachable from a merged head); read the log once per start.

### R2-3 — medium — a Role folder without `.git` still refuses the whole start

`start_factory_usecase.py:368-371`:

```python
            if not self._git.is_repository(worktree):
                self._git.worktree_add_detached(work, worktree, REMOTE_STAGING_BRANCH)
                self._health.remove(STALE_WORKTREE_PROBLEM.format(role=role))
                continue
```

`is_repository` is `(path / ".git").exists()`. A `work/po` folder that exists with files but no `.git` file (partial delete, a copy, a hand repair) goes to `worktree add`, which refuses a non-empty folder. This call is outside the new `try`, so `FactoryError(UNKNOWN)` refuses the start before any Agent launches.

Probe (delete `work/po/.git`, start again):

```
PROBE nogit: ErrorCode.UNKNOWN git worktree failed: Preparing worktree (detached HEAD f4d44b4)
```

The round-2 commit says the refresh "never fail[s] the start"; this create branch still does. The folder may hold the Agent's files, so it must not be removed either.

Guard: wrap the create in the same `except FactoryError` and open `worktree-stale:<role>` with the git message and a remedy ("move `<wt>` aside, then start again").

### R2-4 — low — a live Agent's worktree stays behind with no signal

`start_factory_usecase.py:372-376`: a running Role gets a note, used only when `_check_skills` refuses `CF614`. No `logger` line, no health problem. Test `test_should_leave_a_role_worktree_alone_when_its_agent_session_is_live` asserts `health.problems() == []`. Shared Agents are kept alive across starts (`_launch_shared_agents`), so a start after a `main` change while Agents run leaves every Role worktree on the old tree, the Story's original defect, with nothing in `celestia status` or the log. An open stale problem keeps its old blocker text, which can be wrong now (`test_should_keep_an_open_stale_problem_when_the_agent_session_is_live`).

Guard: `logger.info` the skip; or open `worktree-stale:<role>` with blocker "its Agent is running".

### R2-5 — low — residual race after the live check

`_running_roles(pin)` (`:474-482`) takes one snapshot before the loop. The reset of a later Role runs after several git calls, plus the R2-2 scan. A session launched in that window (the sessions module builds `LaunchSessionCommand` in `relaunch.py:38`), or a live `claude` not in `registry.sessions()`, is reset under. No lock is held over check and reset. Much smaller than EC4, still silent.

Guard: re-check `_session_running` for that Role right before `reset_hard`, or hold the session lock across the reset.

## Checked, no finding

| Corner case | Result |
| --- | --- |
| Record log shape | `Record.create(RUNNER, DONE, ..., {"outside_key": ...})` (`execute_request_usecase.py:2330-2342`); `Record.from_dict` puts it in `fields`. Archives are read (`_files`). A bad JSON line is skipped; a non-object line or missing envelope field raises `TypeError`/`KeyError`, caught: no merge counts, worktree stays (safe side). |
| `merge:` key shape | Only merges write it; `count(":") == 2` and `split(":")[2]` match `merge:<pr>:<sha>`. Empty or unknown SHA: `merge_base` returns `None` (`_call` never raises except on timeout, which the outer `except` catches). |
| PR head missing from object store | `merge_base` answers `None`; worktree stays; remedy text covers the manual detach. |
| Decision Record path | Key carries the Agent's `sha`, not the `approved_by:` head; the Agent's commit is local. |
| Named branch | `worktree_detach` before `reset_hard`; branch keeps its commits. Test `test_should_leave_a_named_branch_and_detach_the_worktree_when_the_start_resets_it`. A named branch at exactly `origin/staging` is not detached; next move detaches it. No loss. |
| Detach ok, reset fails | Worktree left detached and clean at the contained `HEAD`; problem opened; next start retries. |
| Lock file unreadable | `_lock_held` raises `SESSION_RUNNING`, now earlier (in `_prepare_work_clone`) than before; same error, same refusal. |
| `_check_skills` per-Role filter | Discovery reads only `factory-*/SKILL.md`; `need.role` is the folder name, so `factory-<role>` matches every `SHARED_ROLES` value. A fresh or reset worktree equals `origin/staging`, which passed the staging check, so the default (no note) message is unreachable for it. |
| `_launch_shared_agents` refactor | `_session_running` keeps the same test (live id or held lock). |

## JSON findings

```json
[{"location":"runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:875-881","trigger_condition":"Merge request for already-merged PR names a SHA that never merged","guard_snippet":"in the merged_at branch key on state.head_sha, not request sha","potential_consequence":"Start trusts the key and resets the Agent's unmerged commit off its worktree"},
{"location":"runtime/celestia/modules/control/usecases/start_factory_usecase.py:439","trigger_condition":"Hundreds of merge records and Roles holding unmerged commits","guard_snippet":"one call: git rev-list --ignore-missing -n1 HEAD --not <shas>; read log once","potential_consequence":"Start takes 22 s at 300 merges; CLI 30 s answer timeout lost"},
{"location":"runtime/celestia/modules/control/usecases/start_factory_usecase.py:368-371","trigger_condition":"Role folder exists with files but no .git file","guard_snippet":"try: worktree_add_detached(...) except FactoryError as error: return self._stale_worktree(...)","potential_consequence":"Whole start refuses ErrorCode.UNKNOWN before any Agent launches"},
{"location":"runtime/celestia/modules/control/usecases/start_factory_usecase.py:372-376","trigger_condition":"Start runs while a shared Role Agent is live","guard_snippet":"logger.info(skip) or health.add(problem, 'its Agent is running', now)","potential_consequence":"Worktree silently stays on old staging; open problem keeps outdated blocker"},
{"location":"runtime/celestia/modules/control/usecases/start_factory_usecase.py:474-482","trigger_condition":"Role session launched after the one live snapshot, before its reset","guard_snippet":"re-check self._session_running(session, live) right before reset_hard","potential_consequence":"Reset under a live Agent drops its edit with no record"},
{"location":"runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:881","trigger_condition":"Round 2 plan: '<sha> is the head the Agent asked to merge, merged with --match-head-commit <sha>'","guard_snippet":"already-merged branch writes merge:<pr>:<request sha> with no merge and no head check","potential_consequence":"A commit origin/staging lacks counts as held and is reset away","kind":"claim","confidence":"medium"}]
```
