---
title: 'Story 4.3: Dispatch a fresh Dev Agent per Story'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'dispatch'
review_loop_iteration: 3
baseline_commit: '0c4edc1806ad7388beefecf233edff2f6c3679d2'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
  - '.ai-aftifacts/planning-artifacts/epics.md'
deferred:
  - summary: >-
      `ReconcileRunsUseCase` re-dispatches a `claimed` Story but does not replay `request.submitted`
      records that have no outcome.
    evidence: >-
      `modules.md:155` gives the replay to the same use case; the lost requests are the merge and Plan
      PR paths (`ExecuteRequestUseCase`), which are Epic 5's `merge` work. Blocker: Epic 5 Story 5.7/5.8,
      which own the merge path's outside-action keys. Severity: low.
  - summary: >-
      A session whose `cwd` is a subdirectory is still refused `CF202` on paths it may write.
    evidence: >-
      `check_tool_use_request.py:45` passes the hook's `cwd` to `may_write`; closing it needs the
      launched worktree in the session's own data (a `cwd` on `registry/sessions.json` or a
      `FACTORY_WORKTREE` env var), because bounding the root at the nearest `.git` would let an Agent
      create a nested `.git` and pick its own branch (`deferred-work.md:104`). Blocker: a design change
      to `06-data-modeling/registry-sessions.schema.json` or `05-claude-code-integration/README.md`.
      Severity: medium.
  - summary: >-
      `worktrees.json` is written when a Story worktree is created; its `head`, `dirty`, park and
      remove updates are not.
    evidence: >-
      AD-8 asks the runner to update it on every create, park, remove and loop (`ARCHITECTURE-SPINE.md:284`).
      Park is Story 4.9 and the reader that needs `dirty` is `agent.worktree.list` for shared Agents
      (Story 4.10). Blocker: Story 4.9 and Story 4.10. Severity: low.
  - summary: >-
      A Story worktree is never removed: `lab-<n>/story-<id>/` stays after the Story merges.
    evidence: >-
      Removal belongs to the merge and park paths (`worktree_remove` has no caller yet,
      `shared-domain.md:118`). Blocker: Epic 5's merge path and Story 4.9's park. Severity: low.
  - summary: >-
      A dispatch that keeps failing leaves a `claimed` Story with no Dev Agent session and no health
      problem: the refusal is only a runner-log line.
    evidence: >-
      The claim record stands and `ReconcileRunsUseCase` retries every loop, but nothing counts the
      retries, so a `settings/dev.json` or work-clone fault stays invisible. Blocker: Story 4.11, whose
      `health.digest` owns the stuck-Lab and stale-claim signals (`epics.md:1454`). Severity: medium.
  - summary: >-
      A Story claimed under two Labs whose `story/<id>-<slug>` branch the first Lab's worktree holds
      makes every dispatch for the second Lab fail `CF999` on `worktree add`.
    evidence: >-
      `git worktree add` refuses a branch already checked out in another worktree, and the reconcile
      retries the same refused dispatch every loop. A fix needs a rule for which Lab owns a Story branch,
      which is a design decision: `designs/04-egress-api/git.md:43` names the trash move but no branch
      ownership. Blocker: a design change to `04-egress-api/git.md` and AD-8. Severity: medium.
  - summary: >-
      A spec file that holds two frontmatter blocks and puts `status: done` in the second one is
      dispatched again.
    evidence: >-
      `shared/files/repositories/story_spec_files.py` reads the first block, as `shared-domain.md` defines
      one. A second block is a dialect the design package does not name, so the fix is a design decision,
      not this code. Blocker: a design change to `shared-domain.md`'s spec frontmatter rule. Severity: low.
  - summary: >-
      `runtime/settings/dev.json` has no `Stop` hook, so `designs/tools/check_settings.py` reports
      `dev.json: hook Stop missing`.
    evidence: >-
      The Story boundary is explicit: "do not add the Dev Agent's `Stop` hook to `dev.json` — Story 4.5
      owns it, and neither Story may claim it." Blocker: Story 4.5, the Dev Agent's `Stop` hook.
      Severity: low.
  - summary: >-
      The trash move keeps a leftover's commits on a local `trash/<time>-story-<id>` branch, but AD-7's
      branch list does not name `trash/*`.
    evidence: >-
      `epics.md:1276` says "a leftover worktree from a crash with another branch moves to
      `work/.trash/<time>/`, never deleted", and `04-egress-api/git.md:43` repeats it; AD-7
      (`ARCHITECTURE-SPINE.md:252`) names every branch: "Branches: `main`, `staging`, `factory/state`,
      `story/<id>-<slug>`, `setup/<slug>`, `plan/<slug>`, `retro/<slug>`, `blueprint/<slug>`,
      `proposal/<slug>`, `wiki/<date>`." A `trash/*` branch is not in that list. It stays local and is
      never pushed, so no ruleset sees it. Blocker: a design change to AD-7's branch list and
      `04-egress-api/git.md:43`. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A `claimed` Story starts nothing. `SetRunStateUseCase` writes the one `run.state-changed` and
sends no command, so no Story worktree, no `story/<id>-<slug>` branch and no `lab-<n>-dev` session ever
exists; `settings/dev.json` is missing, and the tick silently skips every Lab Role session, so a claimed
Story can stay claimed until a human notices.

**Approach:** Add `DispatchStoryUseCase` behind `DispatchStoryCommand`, sent after a `claimed` move: create
or reuse `work/<lab>/story-<id>/` from the claim's `sha`, touch the committed epic context files, and launch
`lab-<n>-dev` there with a two-line first prompt. Add `ReconcileRunsUseCase` on the loop to dispatch a
`claimed` Story that has no live Dev Agent session.

## Boundaries & Constraints

**Always:** the claim's recorded `sha` is the start commit (`run.state-changed.md:31`, Gap G22); a leftover
worktree on another branch moves to `work/.trash/<time>/` and is never deleted (`epics.md:1276`,
`04-egress-api/git.md:43`); a `done` spec is never dispatched (`ARCHITECTURE-SPINE.md:238`); one session per
Story through `LaunchSessionCommand`, never a direct `claude` call; `shared/domain/` imports the standard
library only.

**Always (approved 2026-11-03):** the branch slug comes from the Story title on a fresh worktree and from
`spec-<id>-<slug>.md` when one exists, and reuse is matched by the `story/<id>-*` prefix only, never by the
slug; a refused dispatch is logged and never raised, so the claim record stands and the loop retries;
`runtime/settings/dev.json` carries the pins every template carries, the hooks and the permission mode the
Dev Agent needs, and nothing from the Validator's holdout rules.

**Never:** do not touch the User's checkout or the gate clone's `staging/` tree; do not delete a worktree,
a branch or a commit; do not let a Lab Agent write `factory-plan.yaml`; do not dispatch from `done`; do not
add a new error code; do not hand-edit `_bmad/` or `.claude/skills/bmad-*`; do not add the Dev Agent's
`Stop` hook to `dev.json` — Story 4.5 owns it, and neither Story may claim it.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| CLAIM | a `claimed` move for `4-3` in `lab-1`, claim `sha` recorded | one `run.state-changed`, then `work/lab-1/story-4-3/` on `story/4-3-<slug>` at that `sha`, `epic-*-context.md` touched, `worktrees.json` entry, `lab-1-dev` launched there | N/A |
| REUSE | that folder exists on a `story/4-3-*` branch | the same folder, no second `worktree add`, a session launched on it | N/A |
| LEFTOVER | the folder exists on another branch | the folder moves to `work/.trash/<time>/story-4-3/`, prune, then a fresh worktree | N/A |
| TRASH REFUSED | the move fails | nothing added, nothing launched | `CF999` naming the folder; the claim record stays |
| FIRST RUN, project | no `spec-4-3-*` in the worktree | prompt line 1 `Load the factory-dev skill and follow its boot read order.`; line 2 names `bmad-build-auto`, Story id `4-3` and its `### Story 4.3` section in `epics.md` | N/A |
| FIRST RUN, quick | no spec in the worktree, quick flow | line 2 names `bmad-build-auto`, the work unit's folder and `<spec-slug>.<id>` | N/A |
| LATER RUN | `spec-4-3-*.md` in the worktree | line 2 names that spec path | N/A |
| DONE | the worktree spec or the plan spec says `status: 'done'` | no worktree, no session; the presenter says `dispatched: false` | N/A |
| NOT IN PLAN | the plan has no such Story | nothing | `CF411` from the plan read |
| SETTINGS MISSING | `runtime/settings/dev.json` is absent | the claim record stays, the refusal is logged, the next loop retries | `CF608`, logged not raised |
| RECONCILE | a `claimed` run with no live `lab-<n>-dev` | `DispatchStoryCommand` for that Story and Lab | N/A |
| RECONCILE LIVE | a `claimed` run with a live `lab-<n>-dev` | nothing | N/A |

</frozen-after-approval>

## Code Map

- `modules/story/usecases/set_run_state_usecase.py:79-89` -- the one append; the dispatch send goes after it, and `self._bus` is new.
- `shared/domain/entities/run.py:38-60,88-100` -- `Run.from_records`; add `sha` from the last `run.state-changed.sha` (Gap G22 needs it here and in Story 4.5).
- `shared/files/repositories/yaml_plan_repository.py:100-120` -- `story()`, `work_units()`, `Story.spec_file`/`status`; the plan reads `gate/merge`, so a Story's own spec written by a Lab run is **not** there.
- `modules/delivery/usecases/execute_request_usecase.py:132-160,296-361,561-579` -- the constructor, `_create_lab`, and `_validator_worktree`: the fetch, prune and `worktree_add_detached` pattern to copy, plus `shutil.rmtree` as the folder-op precedent.
- `shared/domain/apis/git_api.py:70-72` -- `worktree_add(path, worktree, branch, start)` already takes the start commit; `worktree_remove` has no caller. `current_branch`, `branch_create` and `worktree_detach` are the trash rule's reads.
- `modules/sessions/commands/handlers/launch_session_handler.py:93-151,183-207` -- the one launch path; it refuses `CF602` on a live session id and `CF603` on a taken display name, and it needs `settings/<role>.json`.
- `shared/domain/rules/first_prompt.py:4-6` -- `first_prompt(role)` is prompt line 1; line 2 is this Story's.
- `modules/sessions/usecases/refresh_session_status_usecase.py:116-119,184-193` -- `if entry.role not in SHARED_ROLES: self._skip_lab(entry)`: the skip this Story removes.
- `modules/sessions/usecases/relaunch.py:18` -- `cwd = home.work / role`: the line that has no answer for a Lab worktree.
- `modules/delivery/usecases/fakes.py:37-62` -- `FakeRecords`; `modules/publishing/usecases/fakes.py:28-80` `FakeGit` gains `current_branch`; `modules/sessions/usecases/fakes.py:9-95` `FakeRegistry`/`FakeProcess`.
- `modules/delivery/delivery_controller.py`, `delivery_module.py:9-12` -- the controller and `rpc_methods`; `modules/publishing/publishing_module.py:6-8` and `publishing_controller.py:22-27` -- the `timer_entries` and `loop` pattern to copy.
- `apps/runner_app.py:390-431,494-518,544-575` -- `bus`, the timer registrations, and the `SetRunStateUseCase`/`DeliveryController` construction.
- `shared/files/repositories/test_file_settings_repository.py:53-64` -- the one test that reads the real `runtime/settings/`; its param list gains `Role.DEV`.
- `shared/domain/rules/github_writes.py:109-120` -- `own_branch` already fixes a Dev branch as `story/<id>-<slug>`; keep that prefix.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/entities/run.py` -- add `sha` (last `run.state-changed.sha`, `None` before a claim) -- the claim's start commit is the worktree's start -- `test_run.py`.
- [x] `shared/domain/rules/story_worktree.py` -- `story_worktree(work, lab_id, story_id)`, `story_branch(story_id, slug)`, `branch_is_ours(story_id, branch)`, `slug_of(title)` -- AD-8's folder, AD-7's branch, one reuse rule -- `test_story_worktree.py`, table fixtures.
- [x] `shared/domain/rules/dispatch_prompt.py` -- the two-line prompt from flow, Story id, spec path in the worktree, and the work unit's path -- AD-6's two dispatch rows answer here -- `test_dispatch_prompt.py`, one row per flow and run.
- [x] `shared/domain/rules/session_worktree.py` -- `session_worktree(work, agent_id, role)`: `work/<role>` for a shared Role, `work/<lab>/validator` for a validator, `None` for a Dev Agent -- one answer for the tick's relaunch -- `test_session_worktree.py`.
- [x] `shared/domain/apis/git_api.py` + `shared/api/impl/git_cli_api.py` -- `current_branch(worktree) -> str | None` (`rev-parse --abbrev-ref HEAD`; `None` for a detached HEAD or a folder git does not hold) -- the reuse rule's one input -- `test_git_cli_api.py`.
- [x] `shared/domain/rules/live_session.py` -- `is_live(session, locks, process)` from `factory-exec` lock and `--session-id` in the pid's command; `ExecuteRequestUseCase._validator_runs` and the reconcile call it -- one liveness rule for both callers -- `test_live_session.py` and the `execute_request` tests.
- [x] `modules/sessions/usecases/relaunch.py` + `refresh_session_status_usecase.py` -- relaunch takes its `cwd` from `session_worktree`; the `SHARED_ROLES` skip and `_skip_lab` go, a dead Lab **validator** is resumed on its own worktree and a dead Dev Agent is ended and left to the reconcile -- the deferred register item `deferred-work.md:14-15` closes -- updated `test_refresh_session_status_usecase.py`, `test_relaunch.py`.
- [x] `modules/delivery/commands/dispatch_story_command.py`, `commands/handlers/dispatch_story_handler.py`, `commands/__init__.py`, `models/presenters/dispatch_presenter.py`, `usecases/dispatch_story_usecase.py` -- `{story_id, lab_id}`; read the plan entry, the claim `sha` and `labs.jsonl`'s `dev_name`; reuse, trash or create the worktree; touch the epic context; write the `worktrees.json` entry; send `LaunchSessionCommand` for `lab-<n>-dev` -- `test_dispatch_story_usecase.py`, `test_dispatch_story_handler.py`.
- [x] `modules/delivery/usecases/reconcile_runs_usecase.py` + `models/responses/reconcile_response.py` + `delivery_controller.py:loop` + `delivery_module.py:timer_entries` -- every `claimed` or `building` run with no live `lab-<n>-dev` for that Story is dispatched again; entry name `delivery.reconcile` on `loop` -- `test_reconcile_runs_usecase.py`, `test_delivery_controller.py`, `test_delivery_module.py`.
- [x] `modules/story/usecases/set_run_state_usecase.py` -- take the `CommandBus`; after the append, send `DispatchStoryCommand` with the Story and Lab; a dispatch refusal is logged and left to the loop -- `test_set_run_state_usecase.py`.
- [x] `runtime/settings/dev.json` -- the Dev Agent's template: the pins, hooks and permission mode a Dev Agent needs, and no Validator holdout rule, so `validator.json`'s shape today; Story 4.5 adds the `Stop` hook and this Story does not -- the launch path needs a file per Role -- the `Role.DEV` row of `test_file_settings_repository.py`.
- [x] `skills/factory-dev/SKILL.md` -- Boot step 1 ends by moving the run to `building` with `celestia run set` -- the boot move `epics.md:1283` asks for -- `shared/files/repositories/test_dev_skill_boot.py`, beside the existing skill-text tests (`test_skill_blueprint_changes.py`).
- [x] `apps/runner_app.py` -- build `DispatchStoryUseCase` and `ReconcileRunsUseCase`, pass `bus` to `SetRunStateUseCase`, register `delivery.reconcile` -- `test_runner_app.py` (the two pinned timer counts and the entry-name list move).
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` + `spec-4-2-...md` frontmatter -- remove the claim-with-no-dispatch entry and the Lab-session-skip entry; add this spec's `deferred:` items -- the register rule -- the diff itself.
- [x] `tests/uat/testcases/TC-4.3-*.md` + `tests/uat/test-plan.md` -- one case per UAT line below -- `manual-testing` convention.

**Acceptance Criteria:**
- Given a Story moved to `claimed`, when the runner runs `DispatchStoryUseCase`, then `work/lab-<n>/story-<id>/` exists on `story/<id>-<slug>` from the claim's `sha`, every committed `epic-*-context.md` is touched, and `lab-<n>-dev` runs with that folder as its working directory (`epics.md:1273-1275`).
- Given a leftover worktree on another branch, then it moves to `work/.trash/<time>/` and no work is deleted; a worktree already on the Story's branch is reused (`epics.md:1276`).
- Given a first run, then the dispatch prompt names `bmad-build-auto` with the quick folder and id, or the Story id and its `### Story <N>.<M>` section; given any later run, then it names the existing story spec path (`epics.md:1278-1280`).
- Given the Dev Agent session boots, then it reads the Story's last Handover Note first and moves the run to `building` (`epics.md:1282-1283`).
- Given a `claimed` Story with no live Dev Agent session, when the loop runs, then `ReconcileRunsUseCase` dispatches it again (`epics.md:1285-1286`).
- Given a Story spec that is `done`, then it is never dispatched again (`epics.md:1288-1289`).

## Implementation Notes

## Spec Change Log

## Review Triage Log

### 2026-11-03 — review round 3

- verdicts: 5 findings — blocker 1, major 4, plus one stray scratch test file
- findings:
  - `[blocker]` `[patch]` `runner_app._command_handlers` could leave a module handler off the bus and the
    suite stayed green, while `CommandBus.execute` raised `LookupError` at run time. One wiring test now
    asserts the bus registers exactly the types in every module's `COMMAND_HANDLERS`, and names
    `DispatchStoryCommand`; dropping `DispatchStoryHandler` from `delivery/commands/__init__.py` fails it.
  - `[major]` `[patch]` A live Dev registry entry with no `story_id` matched no Story, so its worktree was
    trashed under it and a second `claude` launched. `live_dev_session` now counts an unknown `story_id` as
    live for every dispatch of its Lab; the dispatch refusal and the reconcile skip each have a test, and
    reverting the rule to `==` fails all three.
  - `[major]` `[patch]` Only `_launch` was guarded, so a `fetch`, `worktree add` or touch failure after the
    trash left a `worktrees.json` entry pointing into `work/.trash/`. The whole dispatch after the trash now
    forgets this Story's entry; a failing `worktree_add` test fails without the guard.
  - `[major]` `[patch]` The `done` and two-spec reads ran on a leftover that was about to be trashed, so a
    leftover on another branch answered `dispatched: false` or `CF610` forever. They now run only on a
    worktree this Story's branch holds; the leftover moves to the trash first. One test per case.
  - `[major]` `[patch]` `_same_story` had no test: a Story could keep two entries at different Lab paths.
    Two tests seed `4-3` at `work/lab-2/story-4-3` and dispatch under `lab-1`; removing `_same_story` from
    `_record_worktree`/`_forget_worktree` fails both.
  - `[chore]` `[patch]` The stray `test_zz_edge_scratch.py` a reviewer left is gone, with its stale
    `__pycache__` entries; `git status` holds no scratch file.

## Design Notes

**Approved decisions (Leader, 2026-11-03).**

- **D1 — branch slug and reuse.** A fresh worktree takes the Story title's slug; a worktree that already
  holds `spec-<id>-<slug>.md` takes that spec's slug. Reuse is matched by the `story/<id>-*` prefix only:
  a later run cannot trash a worktree whose slug the first run chose. `github_writes.own_branch` already
  trusts that same prefix.
- **D2 — a refused dispatch does not raise.** The `run.state-changed` record is written first, so the claim
  is a fact the DM can see; the refusal is logged and `ReconcileRunsUseCase` retries on the next loop.
  Raising would answer an error for a move that happened. `ExecuteRequestUseCase` closes a Lab on a failed
  launch because a Lab has no retry path of its own; a Story does. A dispatch that keeps failing is silent
  until Story 4.11's health digest (see `deferred:`).
- **D3 — trash name and trash branch.** `work/.trash/<YYYYMMDDTHHMMSSZ>/story-<id>/`: one UTC second per
  move, and the Story's own folder name inside it, so two Stories trashed in one second keep both trees. A
  second move of the same Story in that second takes `story-<id>-2`, `-3`, …, never nested inside the
  first. Before the move the leftover's HEAD goes to `trash/<timestamp>-<folder>`; after it the trash is
  detached, its `.git` link removed, then `worktree_prune` runs. That frees the Story's branch for the
  fresh `worktree add`, leaves no admin entry pointing at the trash, and keeps every commit reachable
  through the trash branch. The copy fallback follows the same order, so its dropped `.git` loses nothing.
- **D4 — `dev.json` boundary.** It carries the pins every template carries (`disableAllHooks`,
  `crossSessionInbound`, `cleanupPeriodDays`, the status line, the marker and identity environment), the
  hooks and the permission mode the Dev Agent needs, and nothing from the Validator's holdout rules. That
  makes it `validator.json`'s shape today. **Story 4.5 adds the `Stop` hook**; this Story does not, so
  neither Story can claim it.
- **D5 — Lab session recovery.** The tick cannot resume a Dev Agent: the registry holds no `cwd` and the
  Launch rule is one session per Story, so a dead Dev Agent is ended and re-dispatched (a new session,
  AD-1). A dead App Validator has one worktree per Lab, so `session_worktree` names it and the existing
  resume path runs.
- **D6 — one liveness rule.** `live_session.is_live` (the `factory-exec` lock and `--session-id` in the
  pid's command line) serves the claim path's validator check and the reconcile, instead of a second copy.
  `live_session.live_dev_session` adds the Story and Dev Agent id filter, so the reconcile leaves a Story
  alone only for its own Lab's Dev Agent, and the dispatch refuses `CF602` on the same answer.
- **D7 — fetch before add.** The claim's `sha` came from the gate clone, so the work clone may not hold it:
  `fetch`, then `worktree_prune`, then `worktree_add` with that `sha` as the start. Same order as
  `_validator_worktree`.

**Branch slug before the fact.** BMAD picks the slug and a first run has no spec yet, so D1's title form is
the only answer a fresh dispatch has; the spec path in the prompt is found by the `spec-<id>-` prefix after
that, never by the branch.


## UAT cases

The verifier writes one case file per line.

- A DM claim of a ready Story creates `work/lab-<n>/story-<id>/` on `story/<id>-<slug>`, and a `lab-<n>-dev` tmux window starts in that folder.
- The Dev Agent's first message names the Story's `### Story <N>.<M>` section; after a re-dispatch it names the spec path.
- The Dev Agent reads the Story's last Handover Note and the run reads `building`.
- A killed Dev Agent session is dispatched again within one loop, with a new session id.
- A worktree left on another branch with uncommitted work is found under `work/.trash/<time>/` and the lane starts clean.
- A Story whose spec is `done` is not dispatched, and no window opens.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- 877 files already formatted
- `uv run --no-project --with ruff==0.17.3 ruff check` -- all checks pass
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- 3326 passed, 0 failed (baseline 3186)
- `node --test "installer/**/test_*.mjs"` -- 36 pass, 0 fail

**Falsification:** each round-3 guard was removed and its test failed: dropping `DispatchStoryHandler` from
the module list, restoring `story_id ==` in `live_dev_session`, dropping the post-trash `_forget_worktree`,
reading the leftover's spec before the trash, and dropping `_same_story` from both worktree writers. A later
round restored the quick-flow line to `{unit_path}` and both quick tests failed, the new one on
`specs/2026-11-02-quick/SPEC.md/`.

### UAT

Run `tests/uat/run/2026-11-03-12/` on the VM `factory-lab`: 5 cases PASS, 0 FAIL, 1 BLOCKED; 48 checks
ran and 48 passed.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.3-01 | PASS | `tests/uat/run/2026-11-03-12/` | The claim answered `ok` with `to: claimed`; `work/lab-1/story-4-2` sat on `story/4-2-claim-the-next-ready-story` at the claim's `sha` `8ee2647`; tmux listed the Dev window at the physical folder path, the registry held one `lab-1-dev` session, and `worktrees.json` held its entry (8/8) |
| TC-4.3-02 | PASS | `tests/uat/run/2026-11-03-12/` | The first prompt named `### Story 4.2`; after a seeded `building` the second prompt named the spec path and no section, and the context mtime moved off 0; the third claim kept `ok claimed`, logged `CF610` with both files, and opened no window (13/13) |
| TC-4.3-03 | BLOCKED | none | Needs one real Claude Code 2.1.308 turn to read the Handover Note and move the run to `building`; the skill order is unit-proved by `test_dev_skill_boot.py::test_should_move_the_run_after_the_handover_note_when_the_dev_boots` |
| TC-4.3-04 | PASS | `tests/uat/run/2026-11-03-12/` | A healthy tick kept session `f16b262c-3942-4ec5-94a4-7e4eca8f438a` with no end; after the kill the loop registered `c01d7ffb-81ad-4e3c-ad52-27d0ac27217d`, one window ran again, the log held one end and two starts, and the run stayed `building` (10/10) |
| TC-4.3-05 | PASS | `tests/uat/run/2026-11-03-12/` | The leftover moved to `work/.trash/20261103T134323Z/story-4-2` as a plain folder, kept `half-done.txt`, held its history on `trash/20261103T134323Z-story-4-2`, and the fresh lane came up clean (10/10) |
| TC-4.3-06 | PASS | `tests/uat/run/2026-11-03-12/` | The `done` spec claim answered `ok claimed`; no worktree (`worktree-exit=1`), no window, no `lab-1-dev` session, and `story-entries 0` (7/7) |

Run `tests/uat/run/2026-11-03-11/` found 13 case-material failures and no product defect — tmux's
physical `/private/tmp` paths compared against logical `/tmp`, a stand-in that hid its argv with `exec
sleep`, and spaced-JSON greps against compact records — and all material was corrected before the run above.

To close TC-4.3-03, the User runs that case on the VM with the pinned Claude Code and the guest LiteLLM
key, spending one session; its Boot order stays unit-proved until then.
