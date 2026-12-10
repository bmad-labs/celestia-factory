# Plan 9.16 — A setup Story ends when the User merges it

Story: `spec-9-16-a-setup-story-ends-when-the-user-merges-it.md` (status `ready-for-dev`).
Baseline `8f6a00d2`, branch `feat/epic-9-reliability`. Plan only; no product code written, no commit.
Requirements FR-1, FR-13. Spine AD-7 (`ARCHITECTURE-SPINE.md:244`, sync rule `:260`), AD-11 (`:340`),
AD-23. Decision RD-11. Epics `epics.md:2566-2591`. Evidence `tests/uat/run/2026-12-06-03/findings.md`
R6, R7, R11, R14, R24.

## 1. Contract check

| Check | Answer |
| --- | --- |
| New record kind? | **No.** Every write is `run.state-changed`, already in `P_RUN_STATE.schema.json:1-70` (`story_id`, `from`, `to` required; `lab_id`, `sha`, `pr` optional). |
| Six `→ merged` moves in the design? | **Yes.** `designs/README.md:180` (one row naming `claimed, building, validating, reviewing, grading, parked`) and `designs/06-data-modeling/run-states.puml:29-35` (six edges). AD-7 `ARCHITECTURE-SPINE.md:260` also says the sync writes `merged` and the DM merge request accepts the recorded `setup/` branch. No design edit. |
| Design edit needed? | **No edit made.** Three spec notes ask for design edits; the boundary forbids them. See §7. |
| Parked cap | No code change. `can_claim.py:129-136` counts `RunState.PARKED` only, so a `merged` run leaves the count. Test only. |
| Retro | Untouched. `plan_lookahead.last_story_of_unit` is a different fact (`spec:181-184`). |

## 2. Task order and the first failing test

Order: **T1 AC3** → **T2 AC4** → **T3 AC1** → **T4 AC2** → **T5 AC5** → **T6 gates/UAT**.
T1 first: it is the earliest 2026-12-06 defect and needs no state table.
T3 before T4: `_answer_merged` moves `validating → merging → merged`, which needs T3's six rows.

**First red test (T1):** `test_should_leave_no_branch_and_no_worktree_when_the_launch_is_refused_for_a_live_name`
in `runtime/celestia/modules/delivery/usecases/test_dispatch_story_usecase.py`. Replays 02:40:52 (R11,
`findings.md:11`, `runner-log-tail.txt`). Arrange: dispatch `todo-cli.setup-pr-template`, `FakeBus`
launch raises `ErrorCode.NAME_TAKEN`. Registry is **empty** on purpose: the new pre-dispatch check
(T1b) now refuses the live-Dev replay earlier, so the cleanup path is proved as a launch/registry
race. Today `_worktree` creates the branch, `_launch` raises, `_forget_worktree` drops only the
record, the branch stays; the next dispatch answers CF610 "already exists". Assert: no branch, no
folder, no `worktrees.json` entry.

## 3. Tasks

### T1 — AC 3: refuse before git, and leave nothing behind

**Files**
- `runtime/celestia/shared/domain/rules/live_session.py` (+ `test_live_session.py`)
- `runtime/celestia/shared/domain/apis/git_api.py`
- `runtime/celestia/shared/api/impl/git_cli_api.py`
- `runtime/celestia/modules/publishing/usecases/fakes.py` (`FakeGit`)
- `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py` (+ `test_dispatch_story_usecase.py`)
- `skills/factory-delivery-manager/SKILL.md:111`

**Change**
1. `live_session.py`, beside `live_dev_session` (`:26-49`): one story-free rule
   `live_lab_dev(sessions, agent_id, locks, process) -> Session | None` — any live session with
   `agent_id`, whatever `story_id`.
2. `dispatch_story_usecase._refuse_while_live` (`:147-166`): after the existing same-Story check,
   call `live_lab_dev(sessions, f"{command.lab_id}-{DEV_AGENT}", ...)`. If found, raise
   `ErrorCode.SESSION_RUNNING` and name the Story it holds:
   `f"Lab {lab} holds a live Dev Agent session {id} on Story {held}; wait for it to end before dispatching {story}"`.
   Runs at `:101`, before any git step.
3. Cleanup in `execute` (`:133-143`): before `_worktree`, compute
   `candidate = intended if setup else story_branch(command.story_id, slug)` and
   `new_branch = not reuse and self._branch_missing(candidate)` (`:307-308`). Keep the returned
   branch in a `created` local. On `FactoryError`/`OSError`: when `created is not None and new_branch`,
   `self._git.worktree_remove(worktree)` then `self._git.branch_delete(self._home.work, created)`,
   each in its own guarded call (log, never mask the original error), then the existing
   `_forget_worktree`. A branch that existed before keeps its work.
4. `GitApi` (`:62` beside `branch_create`): `branch_delete(path, branch)` — `git branch -D`.
   `GitCliApi`: `self._local(path, ["branch", "-D", branch])`. `FakeGit`: `worktree_add` with a
   `start` records `refs[f"refs/heads/{branch}"] = start`, and `branch_delete` pops it, so a leftover
   branch is visible in the fake.
5. `git_cli_api.worktree_remove:105-107` emits `git worktree remove <path>` while `git_api.py:54-56`
   documents `git worktree remove --force`. Add `--force`: the setup launch already wrote the Story
   spec untracked (`dispatch_story_usecase.py:330-347`), and a failed launch must remove that
   worktree. The existing merge caller guards with `status`/`worktree_ignored` first
   (`execute_request_usecase.py:1561-1565`), so force is safe there.
6. `skills/factory-delivery-manager/SKILL.md:110-111`: after "Claim the next ready Story." add: claim
   into a Lab only when its Dev session is idle (no live Dev worktree, or the last Story's
   `build-result` is in). R6.

**Tests (first red, then green)**
- `test_should_leave_no_branch_and_no_worktree_when_the_launch_is_refused_for_a_live_name`
- `test_should_refuse_before_any_git_step_when_the_lab_dev_holds_another_story`
- `test_should_dispatch_the_setup_story_when_the_lab_dev_has_ended`
- `test_should_keep_a_branch_that_existed_before_when_the_launch_fails`
- `shared/domain/rules/test_live_session.py::test_should_find_the_lab_dev_when_it_holds_another_story`
- Extra proof, real git: `test_should_remove_the_setup_worktree_when_the_launch_fails_after_the_spec_copy`
  (untracked spec present; non-force removal refuses).

**Proof each check can fail**
- Drop the `live_lab_dev` call → the "before any git step" test sees `git.calls` non-empty.
- Drop `branch_delete` → the first test finds the setup branch still in `FakeGit.refs`.
- Drop `worktree_remove` → the folder stays.
- Remove `--force` → the real-git test fails: git refuses a worktree with an untracked file.
- Delete a `new_branch` guard → the "keep a branch that existed" test loses that branch.

### T2 — AC 4: the unit `SPEC.md` in a setup worktree

**Files:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:330-347` (+ test).

**Change:** `_copy_setup_spec(worktree, story)` → `_copy_setup_spec(worktree, unit, story)`. Keep the
Story-spec copy, then copy `unit.path` the same way: read
`self._git.file_at(self._home.work, REMOTE_STAGING_BRANCH, unit.path)`, skip when the target exists,
`mkdir(parents=True)` then write. A project-flow unit path (its Epic file) is copied the same way. The
file stays untracked; the Dev never commits it (AD-23, `ARCHITECTURE-SPINE.md:571` setup row). Read
only, so the Protected Files hook is untouched.

**Tests**
- `test_should_copy_the_unit_spec_untracked_when_a_setup_story_dispatches` (quick unit; `SPEC.md` on
  `staging` only; `ls-files --others` lists it, `ls-tree HEAD` does not).
- `test_should_keep_an_existing_unit_spec_when_the_dispatch_reruns` (pre-written file keeps its text).

**Proof:** delete the `unit.path` copy → the first test finds no file. Remove the `exists()` guard →
the second test overwrites the Dev's edit.

### T3 — AC 1: the sync writes `merged`

**Files**
- `runtime/celestia/shared/domain/entities/run.py:21-41` (+ `test_run.py:33-52,66-105`)
- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:201-225,258-340`
  (+ `test_sync_staging_handler.py`)
- `runtime/celestia/shared/domain/rules/test_can_claim.py`

**Change**
1. Add the six keys to `RUN_STATE_MOVES`:
   `(CLAIMED|BUILDING|VALIDATING|REVIEWING|GRADING|PARKED, MERGED): RUNNER`.
   Add the same six rows to the hand-copied `CANON_MOVES` in `test_run.py:33-52`, or the equality test
   at `:55-63` fails.
2. `_write_setup_done` (`:258-288`) returns `tuple[tuple[str, int | None], ...]`: `(story_id, pr)` for
   every merged setup Story, whether or not `_done_on` wrote (R14's spec was already `done`).
   `_merged_pr` (`:319-340`) becomes `int | None` (PR number or None); truthiness still works.
   Early returns answer `()`.
3. `_merge_and_push` (`:201-225`): keep `merged = self._write_setup_done(...)`, push, then
   `self._write_merged_states(merged, self._git.ref_sha(merge, HEAD) or head)` **after** the push.
4. `_write_merged_states`: for each `(story_id, pr)`, read
   `Run.from_records(self._records.records(record_source(RUN_STATE, story_id=story_id)))`; skip when
   `state is None` or already `MERGED`; `moved = run.move(RunState.MERGED, RUNNER)` (log and skip a
   refused move); append `Record.create(RUNNER, STATE_CHANGED,
   f"runner:setup-merged:{story_id}:{sha[:12]}", fields, self._now())` where fields are
   `story_id`, `from`, `to`, `lab_loop`, `review_cycle`, `sha`, optional `lab_id`, optional `pr`.
   Follow `execute_request_usecase.py:1263-1287` `_merged`.

**Tests**
- `test_should_write_the_merged_run_state_when_the_sync_writes_a_setup_done`
- `test_should_write_no_second_merged_record_when_the_same_sync_runs_again`
- `test_should_write_no_merged_record_when_the_push_fails`
- `test_should_move_a_parked_setup_story_to_merged_when_its_pr_merged_to_main`
- `entities/test_run.py::test_should_allow_the_runner_to_move_a_validating_run_to_merged`
- `entities/test_run.py::test_should_refuse_a_dev_move_to_merged`
- `rules/test_can_claim.py::test_should_not_count_a_merged_setup_story_toward_the_parked_cap`
  (one parked + one `RunState.MERGED` in the Lab; claim allowed).

**Proof:** delete one six-row key → the canon equality and the parametrized move test fail. Move the
`_write_merged_states` call before the push → the push-failure test finds a `merged` record. Remove
the "already merged" guard → the second test sees two records. Count `MERGED` in `can_claim` → the cap
test refuses.

### T4 — AC 2: a merged Setup PR passes the branch check

**Files:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1103,1197-1208`
(+ `test_execute_request_usecase.py`).

**Change:** `_story_branch` reads `setup_branches(load_worktrees(self._snapshots))` and accepts
`state.head_branch == recorded` only when `state.merged_at is not None`. Every other case keeps
`CF101` — an open `setup/` PR must not merge (the runner never merges to `main`, AD-24). `_merge_story`
already calls `_story_branch` before the merged short-circuit (`:1103-1107`), so the order is right.
`_answer_merged` (`:1140-1170`) then writes `merging` and `merged` from any state, using T3's rows.

**Tests**
- `test_should_answer_done_when_a_merged_setup_pr_comes_from_the_recorded_setup_branch` (run at
  `validating`, `worktrees.json` records `setup/stack`, merged PR; assert `done` and the two moves).
- `test_should_refuse_cf101_when_an_open_setup_pr_is_asked_to_merge` (`merged_at=None`).
- `test_should_refuse_cf101_when_a_setup_branch_is_not_the_story_s_recorded_branch` (merged PR from
  another `setup/` branch).

**Proof:** revert the accept clause → the first test answers `CF101` (R14's exact refusal). Accept
without the `merged_at` check → the open-PR test merges. Match any `setup/` prefix → the third test
passes wrongly.

### T5 — AC 5: the Release waits for feature and fix Stories only

**Files**
- `runtime/celestia/shared/domain/rules/release_report.py:14-34` (+ `test_release_report.py`)
- `runtime/celestia/modules/delivery/usecases/announce_release_usecase.py:70-90`
  (+ `test_announce_release_usecase.py`)
- `skills/factory-delivery-manager/SKILL.md:403-404,425-429`

**Change**
1. `release_report.py`: `ready_units` returns `list[ReadyUnit]`, a frozen dataclass in this rule:
   `unit: WorkUnit`, `open_setup: tuple[Story, ...]`. A unit is ready when it has at least one
   non-`setup` Story and **every non-`setup` Story** is `done`. `open_setup` is every `kind == setup`
   Story whose status is not `done`, in plan order. Docstring: setup Stories never hold the report;
   the retro's `last_story_of_unit` is a different fact (RD-11).
2. `announce_release_usecase`: loop `for ready in ready_units(...)`, pass `ready.unit` and
   `ready.open_setup` and `counts[unit.id]`. Keep request id `runner:release:{unit.id}:{story_count}`
   so a later setup merge writes no second notice.
3. Notice text. No open setup: today's sentence, with "feature and fix":
   `Every feature and fix Story of {unit.id} is done on staging at {sha}; read {unit.path} and open the Release report.`
   With open setup, put the guaranteed fact before the path (the inbox summary is cut at 200 chars,
   `inbox.py:15-17`): append ` Still open: setup Story `<id>` (PR #<n>).` after the first clause, then
   `read {unit.path} and open the Release report.`. PR from the Story's newest run record
   (`Run.from_records`, `record_source(RUN_STATE, story_id=...)`), else omit `(PR #<n>)`.
4. DM skill `:403`: "every feature and fix Story of a work unit". Under `## What to check`
   (`:425-429`) add: list each open setup Story and its PR as "not yet on `main`".

**Tests**
- `test_should_mark_a_unit_ready_when_every_feature_story_is_done_and_a_setup_story_is_open`
- `test_should_not_mark_a_unit_ready_when_it_holds_only_setup_stories` (all done setup → not ready)
- `test_should_name_the_open_setup_story_when_the_unit_is_ready`
- `test_should_name_the_open_setup_story_and_its_pr_in_the_notice`
- `test_should_write_no_second_notice_when_the_setup_story_merges_later`
- Update the six existing `ready_units` assertions to `[item.unit for item in ready]`.

**Proof:** count every Story again → the setup-open test fails. Treat a setup-only unit as ready →
the second test fails. Leave `open_setup` empty → the third and fourth fail. Add the setup Story to
the request id → the fifth writes twice.

### T6 — Close: design-gap record, gates, UAT

- Record the design gaps in §7 in `spec-9-16` `## Verification` (no design edit). Propose
  `bmad-correct-course` for the User; do not edit the package.
- Four gates, in order:
  1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
  2. `uv run --no-project --with ruff==0.17.3 ruff check`
  3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
  4. `node --test "installer/**/test_*.mjs"`
- UAT `TC-9.16-01` on `factory-lab` (`tests/uat/testcases/TC-9.16-01-…md` already written; test-plan
  row exists at `test-plan.md:644`). Start the VM, run the four scenarios, copy `$RUN_DIR` out, stop
  the VM, then write PASS/FAIL/BLOCKED and the run folder into the spec `## Verification`.

## 4. AC → test map (spec names, verbatim)

| AC | File | Test |
| --- | --- | --- |
| 1 | `delivery/commands/handlers/test_sync_staging_handler.py` | `test_should_write_the_merged_run_state_when_the_sync_writes_a_setup_done`; `test_should_write_no_second_merged_record_when_the_same_sync_runs_again`; `test_should_write_no_merged_record_when_the_push_fails`; `test_should_move_a_parked_setup_story_to_merged_when_its_pr_merged_to_main` |
| 1 | `shared/domain/entities/test_run.py` | `test_should_allow_the_runner_to_move_a_validating_run_to_merged`; `test_should_refuse_a_dev_move_to_merged` |
| 1 | `shared/domain/rules/test_can_claim.py` | `test_should_not_count_a_merged_setup_story_toward_the_parked_cap` |
| 2 | `delivery/usecases/test_execute_request_usecase.py` | `test_should_answer_done_when_a_merged_setup_pr_comes_from_the_recorded_setup_branch`; `test_should_refuse_cf101_when_an_open_setup_pr_is_asked_to_merge`; `test_should_refuse_cf101_when_a_setup_branch_is_not_the_story_s_recorded_branch` |
| 3 | `delivery/usecases/test_dispatch_story_usecase.py` | `test_should_leave_no_branch_and_no_worktree_when_the_launch_is_refused_for_a_live_name`; `test_should_refuse_before_any_git_step_when_the_lab_dev_holds_another_story`; `test_should_dispatch_the_setup_story_when_the_lab_dev_has_ended`; `test_should_keep_a_branch_that_existed_before_when_the_launch_fails` |
| 3 | `shared/domain/rules/test_live_session.py` | `test_should_find_the_lab_dev_when_it_holds_another_story` |
| 4 | `delivery/usecases/test_dispatch_story_usecase.py` | `test_should_copy_the_unit_spec_untracked_when_a_setup_story_dispatches`; `test_should_keep_an_existing_unit_spec_when_the_dispatch_reruns` |
| 5 | `shared/domain/rules/test_release_report.py` | `test_should_mark_a_unit_ready_when_every_feature_story_is_done_and_a_setup_story_is_open`; `test_should_not_mark_a_unit_ready_when_it_holds_only_setup_stories`; `test_should_name_the_open_setup_story_when_the_unit_is_ready` |
| 5 | `delivery/usecases/test_announce_release_usecase.py` | `test_should_name_the_open_setup_story_and_its_pr_in_the_notice`; `test_should_write_no_second_notice_when_the_setup_story_merges_later` |

Every body uses `# Arrange`, `# Act`, `# Assert`, `target`, `mock_<name>`, and a fake of each
`shared/domain/apis/` interface.

## 5. What is deliberately not changed

- `_check_setup_branch` (`:186-195`) stays. T1's cleanup means this dispatch never leaves the branch
  it later refuses.
- The setup worktree is not removed on a successful merge (`spec:97-98`); `lab-destroy` or the next
  dispatch's trash (`:208-219`) owns it.
- `plan_lookahead.last_story_of_unit` and the retro notice are untouched.
- No new record kind, no new schema field, no migration.

## 6. Deferred work

- `deferred-work.md:79-81` — "the sync does not write a setup Story's `done`". **Stale**: Story 5.x
  built `_write_setup_done`; not closed by 9.16. Recommend a retro closes it.
- `deferred-work.md:261-262` — `worktree_remove` merge caller. Already closed by 5.7.
- No entry names R11, R14, R24, the Release report, or the setup-worktree spec. 9.16 closes those
  behaviors with no deferred entry to remove.

## 7. Risks and open questions

1. **Design gap, AC 5 (contract mismatch).** The spec tells the build to name the new condition in
   `designs/09-story-pipeline/README.md` (spec:188-189) and in `01-project-structure/modules.md`
   "release announce row". Neither exists: `modules.md:171-186` has no `AnnounceReleaseUseCase` row
   at all, and `09-story-pipeline/README.md:1-12` never mentions the release. The boundary forbids
   design edits. **Recommendation:** ship the code and the DM skill text; record this as a design
   gap; raise `bmad-correct-course`. Option B: User approves a design edit now.
2. **Design gap, AC 1 diagram.** Spec:99-100 asks to add the sync's `merged` write to
   `designs/07-sequences/03-grade-and-merge.puml` and re-render. That sequence (`:72` onward) is the
   runner merge path, not the sync; the state table and `run-states.puml` already carry the move. No
   edit under the boundary. Same correct-course item.
3. **The 200-char inbox summary.** `summary()` cuts at 200. The text must name the open setup Story;
   §T5 puts it before the unit path. A long unit path could still cut the trailing "read …" clause,
   which is acceptable; the setup fact is safe.
4. **`worktree_remove` mismatch.** `git_api.py:54-56` says `--force`; `git_cli_api.py:105-107` does
   not pass it. T1 fixes the implementation, not the doc. Required: the setup launch already wrote an
   untracked Story spec before the failing launch.
5. **Cleanup is best effort.** If `worktree_remove` fails, `branch_delete` also fails (branch still
   checked out). Both calls are logged; the original launch error is re-raised so the loop retries.
6. **`ready_units` signature change** touches six existing assertions. Chosen over a second function
   because the spec says "return the open setup Stories … beside it". Alternative: keep
   `list[WorkUnit]` and add `open_setup_stories(unit, stories)`; lower churn, same AC.
7. **`_merged_pr` returns `int | None`.** Rename to `_merged_pr_number` in T3 for clarity; no other
   caller.
8. **Setup Story at `merging`.** Not reachable by design (the runner never merges a `setup/` PR), and
   `merging → merged` already exists.

## 8. Verification

- Four gates pass (§T6).
- UAT `TC-9.16-01` completes on `factory-lab`; PASS/FAIL/BLOCKED and the run folder go into the
  spec `## Verification`.
- No design, intent, PRD or spine file changed.
