---
id: '9.16'
title: 'A setup Story ends when the User merges it'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: '8f6a00d2'
deferred: []
---

# 9.16 A setup Story ends when the User merges it

Source: `epics.md:2571-2596`. Requirements: FR-1, FR-13. Capability: CAP-16
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:194-203`). Findings R14, R11, R24, R6, R7
(`tests/uat/run/2026-12-06-03/findings.md`). Decision RD-11 (`reliability-decisions.md:95`). Spine AD-7
(`ARCHITECTURE-SPINE.md:244`, the sync rule at `:260`), AD-11 (`:340`), AD-23.

As the User,
I want a setup Story I merged to be finished in every record,
So that it never holds a Lab, a parked slot or a Release (FR-1, FR-13, AD-7, AD-23, RD-11).

## Story

In the 2026-12-06 journey (`tests/uat/run/2026-12-06-03/`) three setup Stories ran. Two reached `main` and
one never started. Their records never agreed with GitHub, and that deadlocked Lab 1 and held back the
Release report.

- **R14: a merged setup Story stays open.** The User squash-merged PR #80 at 02:39:58 and PR #82 at
  02:49:34. Each `main` → `staging` sync wrote the spec `done` (`86034cbd todo-cli.setup-readme: done`,
  `8a9a6121 todo-cli.setup-gitignore: done`). The run records did not move: `runs/todo-cli.setup-readme/
  state.jsonl` stays at `validating` (02:34:39) until the DM parks it at 02:59:24. The DM then asked the
  runner to merge it and got `CF101` (`evidence/final/requests.jsonl`, 03:04:24):
  `PR 80 comes from setup/add-readme-md-with-what-the-todo-cli-does-and-how-to-run-it, not from
  story/todo-cli.setup-readme-…`. With a third parked setup Story (R11), every claim in Lab 1 answered
  `CF413` `Lab lab-1 holds 3 parked Stories, the cap of 2`, even the rebase of `todo-cli.1` (Escalation
  #86). A Plan PR that dropped the two Stories was the only way out.
- **R11: a refused dispatch leaves a branch that blocks the Story for good.** `evidence/final/
  runner-log-tail.txt`:

  ```text
  02:40:52 WARNING ... todo-cli.setup-pr-template: the dispatch was refused and the next loop retries it: Another live session is named Xiangling
  02:41:18 WARNING ... todo-cli.setup-pr-template: the dispatch was refused and the next loop retries it: the setup branch `setup/add-github-pull-request-template-md` already exists and no record gives it to Story todo-cli.setup-pr-template; change the title or delete the stale branch, then dispatch again
  ```

  It happened twice (02:40:52 and 03:21:55). The first time the User ran the cleanup from Escalation #85.
  The second time the DM parked the Story for good.
- **R6: the DM claims into a busy Lab.** The DM claimed `todo-cli.1` (02:31:01) and the two last setup
  Stories (02:40:48) while the Lab's one Dev session was live. That claim is what opens R11.
- **R7: the setup worktree has no unit spec.** PR #80's body: "`SPEC.md` is missing from the worktree, so
  I took the command behaviour from `prd.md`".
- **R24: no Release report.** `todo-cli.3` merged at 04:24:29 and the retro notice fired ("The last Story
  of spec-todo-cli is merged"). The release notice never fired, because `todo-cli.setup-pr-template` was
  still `draft` on `staging`.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | the `main` → `staging` sync after the User merged a Setup PR | it writes the Story's status-only `done` and its run state `merged`, and the Story no longer counts toward the Lab's parked cap | `epics.md:2579-2581` |
| 2 | a Delivery Manager merge request for a merged Setup PR | the runner accepts the Story's recorded `setup/` branch instead of refusing `CF101` | `epics.md:2583-2584` |
| 3 | a dispatch while the Lab's Dev session is live | it creates no branch and no worktree; a launch that fails after creating them removes both, and the next dispatch of that setup Story starts | `epics.md:2586-2588` |
| 4 | a setup worktree | it holds the unit's `SPEC.md` untracked, beside the Story spec | `epics.md:2590-2591` |
| 5 | every feature and fix Story of a work unit is merged while a setup Story is still open | the Release report fires, since a setup Story never holds it, and lists the open setup Story and its PR | `epics.md:2593-2595` |

## Implementation Notes

Layers (D18): pure decisions go to `shared/domain/rules/` and `shared/domain/entities/`; the handler and
use cases call them. No new third-party import. Every new record carries a deterministic `request_id`, so a
replayed sync or loop writes nothing twice.

### AC 1: the sync writes `merged`

- **Design (done in the correct-course).** The canon now has the move: `designs/README.md:180`
  `| claimed, building, validating, reviewing, grading, parked | merged | A kind: setup Story only: the User
  merged its Setup PR to main, and the main → staging sync wrote its status-only done (AD-7, R14) | runner |`,
  and `designs/06-data-modeling/run-states.puml` draws the six edges (`tools/check_states.py`: 25 edges in
  table and diagram). The code still mirrors only the old move:
  `runtime/celestia/shared/domain/entities/run.py:39` `(RunState.MERGING, RunState.MERGED): RUNNER,`. Add the
  six `(state, RunState.MERGED): RUNNER` keys to `RUN_STATE_MOVES` (`:21-41`). The `setup only` limit is a
  check in the handler, not in the table.
- **Where.** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:287-288`:

  ```python
  if merged:
      self._done_on(merge, story.id)
  ```

  Collect the merged setup Story ids there. After the push in `_merge_and_push` (`:222-224`) succeeds, append
  one `run.state-changed` record per Story to `runs/<story-id>/state.jsonl`, writer `runner`, `to: merged`.
  Write it after the push, so the log never claims a merge that `staging` does not hold. Follow the pattern of
  `execute_request_usecase.py:1263-1287` (`_merged`): `Run.from_records(...)`, `run.move(RunState.MERGED,
  RUNNER)`, `Record.create(RUNNER, STATE_CHANGED, <request_id>, _state_fields(...), now)`. Key:
  `runner:setup-merged:{story_id}:{staging head sha[:12]}`. Skip a run that is already `merged` and a Story with
  no run. Read the PR number from `_merged_pr` when it found one (`:319-340`), else write no `pr` field.
- **Parked cap.** No change: `shared/domain/rules/can_claim.py:129-136` counts only `RunState.PARKED`, so a
  `merged` run leaves the count by itself. Test it.
- **Worktree.** Out of scope: the setup worktree stays until `lab-destroy` or the next dispatch moves it to
  the trash (`dispatch_story_usecase.py:208-219`).
- **Diagram.** `designs/07-sequences/03-grade-and-merge.puml` gains the sync's `merged` write after the
  setup `done` push; re-render its `.svg` with the repo's PlantUML step as for the other diagrams.

### AC 2: a merged Setup PR passes the branch check

- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1197-1208`:

  ```python
  if not branch_is_ours(story_id, state.head_branch):
      raise FactoryError(
          ErrorCode.INPUT_INVALID,
          f"PR {state.number} comes from {state.head_branch}, not from `story/{story_id}-…`; a "
  ```

  Accept also the branch that `setup_branches(document)` records for the Story
  (`shared/domain/rules/setup_worktree.py:52-61`), with `document` from `load_worktrees(self._snapshots)`.
  Only a merged PR may take this path: `_merge_story` (`:1103-1107`) returns through `_answer_merged` when
  `state.merged_at is not None`. An open `setup/` PR must still answer `CF101`, because the runner never
  merges to `main` (AD-24). `_answer_merged` (`:1140-1170`) then writes `merging` and `merged` from any
  state, with the AC 1 rows in place.

### AC 3: a dispatch leaves nothing behind

- **Check the Dev first.** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:101`
  calls `self._refuse_while_live(command)`. That check (`:147-166`) asks
  `live_dev_session(sessions, command.story_id, f"{command.lab_id}-{DEV_AGENT}", ...)`, and
  `shared/domain/rules/live_session.py:45` keeps only `session.story_id in (None, story_id)`. So a live Dev on
  *another* Story passes, and the launch then fails in
  `modules/sessions/commands/handlers/launch_session_handler.py:311`
  `raise FactoryError(ErrorCode.NAME_TAKEN, f"Another live session is named {display_name}")`. Add a second
  check before any git step: any live session of `{lab_id}-dev`, whatever its Story, refuses with
  `ErrorCode.SESSION_RUNNING` and a sentence that names the Story it holds. Put the pure part in
  `live_session.py` beside `live_dev_session` (one new function, story-free).
- **Clean up a failed launch.** `execute` (`:134-143`):

  ```python
  try:
      if not reuse:
          branch = self._worktree(command, story, worktree, slug, intended)
      ...
      self._launch(command, story, unit, worktree)
  except FactoryError, OSError:
      # Any entry from an earlier attempt may name a path this dispatch has just trashed.
      self._forget_worktree(command, worktree, _worktree_kind(story.kind), document)
      raise
  ```

  Before `_worktree`, note whether the branch is new (`self._branch_missing(branch)`, `:307-308`). On a
  refusal after `_worktree` created a new branch, remove the worktree with
  `GitApi.worktree_remove(path)` (`shared/domain/apis/git_api.py:54`, `git worktree remove --force`) and
  delete that branch; a branch that existed before this attempt keeps its work. `GitApi` has
  `branch_create` (`:62`) but no branch delete: add one method (`git branch -D`) to the interface, to
  `shared/api/impl/`, and to its fake (AD-18).
- **Why the refusal recurs.** `_check_setup_branch` (`:186-195`) refuses a `setup/` branch that
  `worktrees.json` does not give to the Story. Leave that guard as it is; the cleanup above means this
  dispatch's own leftover never reaches it.
- **DM skill (R6).** `skills/factory-delivery-manager/SKILL.md:110-111` ends "Claim the next ready Story."
  Add: claim into a Lab only when its Dev session is idle (`celestia worktree list` shows no live Dev
  worktree, or the last Story's `build-result` is in). The runner check above is the guard; the skill line
  removes the noise.

### AC 4: the unit spec in a setup worktree

- `dispatch_story_usecase.py:330-347` `_copy_setup_spec(worktree, story)` copies only the Story spec from
  `REMOTE_STAGING_BRANCH`. Pass `unit` too and copy `unit.path` (for a quick unit, `.../SPEC.md`) the same
  way: read with `self._git.file_at(self._home.work, REMOTE_STAGING_BRANCH, unit.path)`, write it untracked,
  skip a file that exists. A project-flow unit's `path` names its Epic file; copy it the same way.
- The Protected Files hook must not refuse the Dev a read of that file; it is a read only, and the Dev
  never commits it (`AD-23`, the setup row of `ARCHITECTURE-SPINE.md:571`).

### AC 5: the Release report waits for features only

- `runtime/celestia/shared/domain/rules/release_report.py:14-34` `ready_units` reads
  `if all(member.status == DONE for member in by_unit[unit.id]):`. Count only Stories whose `kind` is not
  `setup` (RD-11). A unit with only setup Stories is not ready. Return the open setup Stories of each ready
  unit beside it, so the use case can name them.
- `runtime/celestia/modules/delivery/usecases/announce_release_usecase.py:74-90`: the notice text
  `f"Every Story of {unit.id} is done on staging at {short_sha}; read {unit.path} and open the Release report."`
  becomes "Every feature and fix Story of {unit} is done on staging at {sha}; ... Still open: setup Story
  `<id>` (PR #<n>)." when one is open. Read the PR number from the Story's newest run record, else omit it.
  Keep the request id `runner:release:{unit.id}:{story_count}`, so a later setup merge writes no second
  notice.
- **Not the retro's check.** The retro rings on `last_story_of_unit` (`shared/domain/rules/
  plan_lookahead.py:19-25`), the last Story in plan order. That is a different fact. Do not change the
  retro; RD-11 (as reworded) asks only that the release no longer waits on a setup Story. State this in the
  rule's docstring.
- `skills/factory-delivery-manager/SKILL.md:403-404` says the item "says every Story of a work unit is
  done". Change it to "every feature and fix Story", and add: list each open setup Story and its PR under
  `## What to check` as "not yet on `main`".
- `designs/09-story-pipeline/README.md` and `01-project-structure/modules.md` (delivery module, the release
  announce row) name the new condition.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/delivery/commands/handlers/test_sync_staging_handler.py` — `test_should_write_the_merged_run_state_when_the_sync_writes_a_setup_done`, `test_should_write_no_second_merged_record_when_the_same_sync_runs_again`, `test_should_write_no_merged_record_when_the_push_fails`, `test_should_move_a_parked_setup_story_to_merged_when_its_pr_merged_to_main`; `shared/domain/entities/test_run.py` — `test_should_allow_the_runner_to_move_a_validating_run_to_merged`, `test_should_refuse_a_dev_move_to_merged`; `shared/domain/rules/test_can_claim.py` — `test_should_not_count_a_merged_setup_story_toward_the_parked_cap` |
| 2 | `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_answer_done_when_a_merged_setup_pr_comes_from_the_recorded_setup_branch`, `test_should_refuse_cf101_when_an_open_setup_pr_is_asked_to_merge`, `test_should_refuse_cf101_when_a_setup_branch_is_not_the_story_s_recorded_branch` |
| 3 | `modules/delivery/usecases/test_dispatch_story_usecase.py` — first, red before the fix: `test_should_leave_no_branch_and_no_worktree_when_the_launch_is_refused_for_a_live_name` (replays 02:40:52: a live `lab-1-dev` on `todo-cli.1`, a dispatch of `todo-cli.setup-pr-template`, the fake launch raises `NAME_TAKEN`; today the branch `setup/add-github-pull-request-template-md` is left behind). Then `test_should_refuse_before_any_git_step_when_the_lab_dev_holds_another_story`, `test_should_dispatch_the_setup_story_when_the_lab_dev_has_ended`, `test_should_keep_a_branch_that_existed_before_when_the_launch_fails`; `shared/domain/rules/test_live_session.py` — `test_should_find_the_lab_dev_when_it_holds_another_story` |
| 4 | `modules/delivery/usecases/test_dispatch_story_usecase.py` — `test_should_copy_the_unit_spec_untracked_when_a_setup_story_dispatches`, `test_should_keep_an_existing_unit_spec_when_the_dispatch_reruns` |
| 5 | `shared/domain/rules/test_release_report.py` — `test_should_mark_a_unit_ready_when_every_feature_story_is_done_and_a_setup_story_is_open`, `test_should_not_mark_a_unit_ready_when_it_holds_only_setup_stories`, `test_should_name_the_open_setup_story_when_the_unit_is_ready`; `modules/delivery/usecases/test_announce_release_usecase.py` — `test_should_name_the_open_setup_story_and_its_pr_in_the_notice`, `test_should_write_no_second_notice_when_the_setup_story_merges_later` |

Every name follows `test_should_<outcome>_when_<condition>` with `# Arrange`, `# Act`, `# Assert`; every
outside call goes through a fake of its `shared/domain/apis/` interface.

## UAT

`tests/uat/testcases/TC-9.16-01-a-setup-story-ends-when-the-user-merges-it.md`, on `factory-lab`.

## Verification

Built on `feat/epic-9-reliability`. Gates, in order:

- `ruff format --check`: `1176 files already formatted`.
- `ruff check`: `All checks passed!`.
- `pytest`: `6989 passed`.
- `node --test "installer/**/test_*.mjs"`: `37` pass.

Round 2 fixes (`triage-9-16-r2.md`, `report-builder-9-16-fix2.md`): the cleanup deletes a branch whose
worktree it removed unless another Story records it, with the real refresh between dispatches; the
notice keeps `N setup Stories (and N more)` before long ids; a lost `merged` append is retried on a
later sync from the status-only `done`; a failed worktree removal keeps the record; the partial
`worktree_add`, slug, docstring and closed-PR message lows are fixed; the untouched-branch test proves
the moved `main` landed.

Round 1 fixes (`triage-9-16-r1.md`, `report-builder-9-16-fix1.md`): an untouched setup branch is no
longer a merge; a failed launch removes its worktree and keeps only an owned branch and record; R14's
`spec done` + run `validating` pair is tested; the notice names two open setup Stories and `and N more`;
the unit spec copies even when the Story spec is missing; a post-push append fault keeps the sync; the
cheap lows are fixed. R1-16-7's cost/board/retro difference is recorded in the fix report as accepted.

Mutants in an exported copy, each red, then the copy removed:

- Drop `branch_delete` in the refused dispatch → the leftover-branch test finds
  `refs/heads/setup/…` still in the fake.
- Move `_write_merged_states` before the push → the push-failure test finds the run `merged`.
- Count every Story in `ready_units` → the setup-open test answers `[]`.

Design: the approved detail corrections C1–C4
(`sprint-change-proposal-2026-12-07-9-16-release-docs.md`) are applied;
`03-grade-and-merge.svg` is re-rendered (17 activate / 17 deactivate), and `check_states.py` reports
25 / 4 / 5 edges. No design gap remains.

AC 2 deviation: a merged PR from the Story's recorded `setup/` branch writes the single `merged` move.
The canon has the six `… → merged` rows and no setup `… → merging` row, so no `merging` record is
invented.

Verifier: **PASS** at `44ed3f86` on a pristine archive. Four gates pass (ruff format 1176; ruff check;
pytest `6989 passed`; node `37 pass`); the keep-branch, notice-count and lost-`merged` mutants are red.
Design is C1–C4 only; `check_states.py` 25/25, 4/4, 5/5.

UAT `TC-9.16-01`: **PASS via the final journey** (`2026-12-08-01`). Three setup PRs merged to `main`
(#140, #143, #144); each `main → staging` sync moved the run to `merged` and wrote the status-only
`done`; Lab 1 was not deadlocked by a parked Story; the Release issue #153 fired. The unit `SPEC.md`
copy is unit-proven; the journey's J4 `CF402` after each setup merge is a separate follow-up.
AC 4's unit-spec copy is proven by the unit test; AC 2's single-`merged` deviation is above.
