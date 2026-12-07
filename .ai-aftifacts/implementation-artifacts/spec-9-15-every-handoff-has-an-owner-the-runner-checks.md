---
id: '9.15'
title: 'Every handoff has an owner the runner checks'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: '8f6a00d2'
deferred: []
---

# 9.15 Every handoff has an owner the runner checks

Source: `epics.md:2549-2564`. Requirements: FR-8, FR-12, FR-27. Capability: CAP-15
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:183-190`). Findings R21, R8
(`tests/uat/run/2026-12-06-03/findings.md`). Spine: AD-6 run result (`ARCHITECTURE-SPINE.md:236`), AD-23
Setup row (`ARCHITECTURE-SPINE.md:571`), AD-26 (Agents choose the next step). R10 and R12 belong to Story
9.20 now: RD-10 was replaced (`reliability-decisions.md:92-98`), so the Delivery Manager decides after a
pass and 9.20's obligation ledger makes sure it does.

As the User,
I want the runner to record a fix-loop head and to tell me when a Setup PR is ready,
So that no Story waits on a fact nobody recorded (FR-8, FR-12, FR-27). Who acts next stays the Agents' choice
(AD-26); Story 9.20 makes sure someone does.

## Story

The 2026-12-06 journey re-run stalled on facts that nobody recorded. This Story records two of them. The
third shape, a pass with no next step (R10), and the digest that saw none of it (R12), are kept below as
evidence; Story 9.20 owns them.

- **R10, no review request.** The App Validator passed `todo-cli.1` at `d049ace9` at 02:40:45 and told the
  Delivery Manager. The DM then wrote "I'm waiting on the Review Lead's `verdict` for
  `todo-cli.setup-readme` and `todo-cli.1`" (DM transcript, 02:41:02) and sent the Review Lead nothing. The
  Review Lead skill waits for that message: "The Delivery Manager messages you when a Story PR is ready,
  with its PR number and its SHA" (`skills/factory-review-lead/SKILL.md:91`). The DM skill's
  `## Validate a Story` (`skills/factory-delivery-manager/SKILL.md:120-124`) ends at the Validator message
  and has no step for a pass. Cost: 16 minutes, until the 02:54 health digest woke the DM. **Now Story
  9.20's:** the DM decides the next step, and its `validating` obligation is rung again when it does not.
- **R21, a fix-loop head never read.** After the review send-back the DM re-dispatched `todo-cli.1`
  (`run.state-changed` `reviewing → claimed`, 03:26:28). The Dev fixed the six findings by hand, pushed
  `2fde47a` at 03:27:41, and never ran the `building` move. The run stayed `claimed`
  (`evidence/final/runs/todo-cli.1.state.jsonl`). The reader skips it:
  `read_build_result_usecase.py:195` `if run.state is not RunState.BUILDING:` and `:217`
  `if run.state is not RunState.BUILDING or run.lab_id is None:`. No result, no ring. Cost: 24 minutes and
  one operator nudge (`log.md` 03:51:19).
- **R8, a Setup PR nobody announces.** Setup PR #80 passed validation at `42452415` at 02:35:08. It had no
  assignee and no comment (`evidence/2.4-setup-pr-80.json`: `"assignees": []`). Only the User merges a
  Setup PR (AD-23 Setup row), so the User had to watch GitHub to learn it was ready.
- **R12, the digest saw none of it.** The digests at 02:54, 03:10, 03:26 and 03:42 name only
  `staging-failing` and `board:sync` (`evidence/final/health.jsonl`). `stuck_labs`
  (`shared/domain/rules/health_digest.py:68-95`) reads only `building` runs, and a refused dispatch exists
  only as a log line (`dispatch_story_handler.py:31-35`). **Now Story 9.20's:** stalls are obligation rows.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a re-dispatched Story in `claimed` whose Dev session pushed a new head and opened no `building` move | the runner writes the `building` move, the build-result reader reads that head, writes the result, and rings the Delivery Manager | `epics.md:2558-2560` |
| 2 | a setup Story passes validation | the runner assigns its Setup PR to the User and posts one comment that the PR is validated at its SHA and ready for the User to merge | `epics.md:2562-2564` |

## Implementation Notes

### Trigger for AC 2: "validation ended and passed"

Nothing records that a validation ended. The App Validator writes one `holdout.result` per Scenario or
criterion (`record_holdout_result_usecase.py:47-61`), so "all results at the head pass" is true after the
first pass and may turn false with the next one. Use this test, all from records and the registry:

1. The run holds `Run.validated_sha`, which only a `validating` move records (`shared/domain/entities/run.py:67`);
   a later move that names no SHA keeps it. The run's current state does not matter: the Delivery Manager
   may have parked or sent the Story on before the next tick, and the announce must still fire (R1-15-1).
2. `runs/<story>/holdouts.jsonl` holds at least one `holdout.result` at `validated_sha`, and none of them
   has `result` other than `pass`. Reuse the keyed reader the review gate uses
   (`shared/domain/rules/review_packet.py`, `HoldoutOutcome`, from Story 9.12), so a Scenario and a
   criterion that share an id stay apart.
3. The Lab's App Validator registry entry (`<lab>-validator`) has `status` `idle`
   (`shared/domain/enums/session_status.py`, `SessionStatus.IDLE`): its turn ended, so it wrote its last
   result.

Put this test in one pure rule, `shared/domain/rules/validation_passed.py`
(`def validation_passed(run: Run, holdouts: Sequence[Record], validator: Session | None) -> bool`). It
imports the standard library and domain types only (D18).

### AC 1 — a `claimed` run with a live Dev is read

- `read_build_result_usecase.py:195` `_pass`: read the run when its state is `BUILDING`, or `CLAIMED` and
  `live` is True (`live` is computed at `:191`). Keep `self._forget_story(run.story_id)` for every other
  state.
- `read_build_result_usecase.py:217` `_read`: same widening. A `claimed` run with no live Dev returns None,
  because `ReconcileRunsUseCase` re-dispatches it.
- The runner's own writes are keyed by the head and the claim record's id, so a re-dispatch at the same
  head writes its own move and result, while a replay of one attempt answers the first records: the store
  returns the first record of a repeated id whose content matches, and `has_result` resets at every claim.
- `baseline_revision(records)` must name the re-dispatch's claim SHA, not the first claim. Check it in
  `shared/domain/rules/build_result.py` with a test; change it only if it reads the first claim.
- The runner writes the `building` move itself for such a run, before the result: the canon row is now
  `| claimed | building | The new Dev Agent session boots on the Story; or the runner, when a live Dev
  session pushed a new head without the move (R21) | Dev Agent, runner |` (`designs/README.md:166`), and
  AD-11 reads `Dev Agent; the runner for a fix-loop head pushed without the move (R21)`. In code, allow the
  runner as a writer of `(RunState.CLAIMED, RunState.BUILDING)` in `RUN_STATE_MOVES`
  (`shared/domain/entities/run.py:22-36`); the writer column there may need a set of writers. Key the move
  `runner:building:<story_id>:<head>:<claim id>`, so a re-claim at an unchanged head is its own attempt.
  The Validator's `building → validating` move then stays legal.
- The Stop-hook path `execute` (`:140-163`) calls `_read` with `prove=False`; it gains the same widening
  through `_read`, and the session lookup at `:157` already scopes it to the Dev's own Story.

### AC 2 — tell the User a Setup PR is ready

- New use case `modules/delivery/usecases/announce_setup_ready_usecase.py`, class
  `AnnounceSetupReadyUseCase`, method `execute_loop()`. Register it as a `loop` timer entry in
  `modules/delivery/delivery_module.py:23-30`, after `"delivery.build-result"`, through a new
  `DeliveryController.setup_ready()` (`delivery_controller.py`, beside `build_result` at `:53`).
- For each run log (`self._records.log_paths(RUN_STATES)`, as `read_build_result_usecase.py:177` does)
  whose run passes `validation_passed` and whose Story is `kind: setup` (read the kind from the plan as
  `dispatch_story_usecase.py:100` does, `self._plan.story(...)`). AD-23 makes the User the merger of a Setup
  PR, and its CI cannot be green on `main` with no toolchain (Escalation #83 of the run). This tells the User
  a fact; it routes no Agent (AD-26).
- The use case's row is in `designs/01-project-structure/modules.md` (delivery table, added in the correct-course): entry
  timer `loop`; reads runs, holdouts, registry, the plan; writes the PR assignee and one PR comment.
- Find the PR from the Story's newest `branch.pushed` record whose `sha` is the run's `validated_sha`:
  `find_pr(branch)` (`github_api.py:36`), then `read_pr(number)` must answer `OPEN` at that head. Assign it
  to `user_github_login`
  (`shared/domain/entities/config.py:56`) with a new `GitHubApi.assign(number: int, login: str) -> None`
  (`shared/domain/apis/github_api.py`) and its `gh` implementation in
  `shared/api/impl/github_gh_api.py` (`gh pr edit <n> --add-assignee <login>`, a write through the same
  `_call(..., write=True)` the file uses at `comment`).
- Post one comment through `GitHubApi.comment(number, body)` (`github_api.py:46`). Make it idempotent with
  `find_comment(number, key, review_thread=False)` (`github_api.py:42`) and the marker from
  `shared/domain/rules/github_writes.py:62` (`<!-- factory-agent=runner; key=... -->`). Key:
  `setup-ready:<story_id>:<sha>`. Body: `Validated at <sha12> by the App Validator. Ready for you to merge
  into main.` plus the marker.
- Both calls run in the loop only (they are network calls). A failure is logged and retried next loop; the
  comment's key keeps it single.

### Layers and keys

- The rule `validation_passed` lives in `shared/domain/rules/` and imports the standard library and domain
  types only (D18). Records, the registry, `git` and `gh` are read in the use cases.
- Every write is keyed so a replayed loop writes nothing twice: the `building` move
  `runner:building:<story_id>:<head>:<claim id>`, the `run.build-result`
  `runner:build:<story_id>:<head12>:<claim id>`, the PR comment marker `setup-ready:<story_id>:<sha>`.

### Design decisions settled before the build

1. Fix-loop head: the runner writes `claimed → building` for a live Dev's pushed head (canon row and AD-11
   amended in the correct-course). No `claimed → validating` move is added. This records a fact; it is not
   routing (AD-26).
2. No review request: RD-10 was replaced. The runner never asks the Review Lead; the Delivery Manager
   decides after a pass, and Story 9.20's `validating` obligation rings it again when it does not.
3. The three waits (`review_wait_min`, `build_result_wait_min`, `dispatch_refusal_loops`) stay in
   `configuration.md`, the design config schema and RD-1, but they now belong to Story 9.20's obligation rows
   (`designs/09-story-pipeline/obligations.md`), not to this Story. This Story adds no health check.
4. A validation has ended when every result at the head passes and the App Validator's registry `status`
   is `idle`: no record marks the end of a validation, and the Validator writes one `holdout.result` per
   check (`record_holdout_result_usecase.py:47-61`).

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/delivery/usecases/test_read_build_result_usecase.py` — **first, from the run:** `test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a`, then `test_should_ring_the_dm_when_a_claimed_runs_head_is_read`, `test_should_write_nothing_when_a_claimed_run_has_no_live_dev`, `test_should_write_nothing_when_the_claimed_head_already_has_a_result`, `test_should_read_the_baseline_of_the_newest_claim_when_the_story_was_redispatched` |
| 2 | `shared/domain/rules/test_validation_passed.py` — `test_should_pass_when_every_result_at_the_validated_sha_passes_and_the_validator_is_idle`, `test_should_not_pass_when_one_result_at_the_sha_fails`, `test_should_not_pass_when_the_validator_is_busy`, `test_should_not_pass_when_no_result_names_the_validated_sha`; `modules/delivery/usecases/test_announce_setup_ready_usecase.py` — **first, from the run:** `test_should_assign_the_user_and_comment_once_when_setup_readme_passed_at_42452415`, then `test_should_do_nothing_when_the_story_is_not_setup`, `test_should_post_no_second_comment_when_the_marker_is_on_the_pr`; `shared/api/impl/test_github_gh_api.py` — `test_should_call_gh_pr_edit_add_assignee_when_assign_is_called` |

## UAT

`tests/uat/testcases/TC-9.15-01-every-handoff-has-an-owner.md`. NOT RUN until the build.

## Verification

Built on `feat/epic-9-reliability`. Gates, in order:

- `ruff format --check`: `1181 files already formatted`.
- `ruff check`: `All checks passed!`.
- `pytest`: `7131 passed` (`rc=0`).
- `node --test "installer/**/test_*.mjs"`: `37` pass.

Design checks from `designs/`: `check_gh.py` reports `commands 34, subcommands 18, problems 0`;
`check_states.py` reports the same edge counts (`25`/`4`/`5`). The seven approved detail corrections landed
in `04-egress-api/github.md`, `01-project-structure/shared-domain.md`, `01-project-structure/modules.md`,
and this spec.

Round 1 fixes (`triage-9-15-r1.md`): the announce fires on `validated_sha` whatever the run state is now;
the building-move and result keys carry the claim record id; the claimed head must be the Story's own
branch push; only the Story's own Dev counts as live; an open, non-draft PR into `main` is required and a
merged/closed one is settled; the Stop hook reads the push log only for a `claimed` run; the runner's
move takes a `cost.reading`. Mutants for R1-15-1..4 (and the push-read scope) each turned a named test
red; details in `report-builder-9-15-fix1.md`.

Round 2 fixes (`triage-9-15-r2.md`): the claimed head takes the branch `worktrees.json` recorded, not the
live checkout; the move and result keys carry the claim record id, so `parked → claimed` and
`merging → claimed` re-claims write their own result; the announce settles on the PR's comment marker and
a PR seen open and gone; a push of another branch and a no-Story Dev entry each log one line. Recorded
limits: a closed PR with no `pr` field and no open sighting is polled once per tick; a no-Story Dev entry
holds its claimed run until the session ends; a partial validation reads as passed. Mutants for
R2-15-1, R2-15-2 and R2-15-6 each turned a named test red; details in `report-builder-9-15-fix2.md`.

Round 3 fixes (r3 reports): the claimed read's PR proof uses the same recorded branch as its head, so a
worktree on a side branch still finds the Story PR, and `_setup_worktree` reads the recorded kind. A
missing `worktrees.json` entry warns once and falls back to the live checkout instead of stalling. The
R2-15-3 test now runs a third tick, the `_settled_pr` marker clause has its own test, and
`recorded_worktree_branch` has rule tests. The skipped-push line no longer claims no result was read, and
`validation_passed`'s docstring states the partial-validation limit. Mutants for items 1 and 3 each turned
a named test red; details in `report-builder-9-15-fix3.md`. The `modules.md:182` announce row stays
stale until the correct-course edit lands.

Mutants in an exported copy (claimed read, building-move key, announce once) each turned a named test red;
the copy was removed. Details in `report-builder-9-15.md`.

Verifier: **PASS** at `40e7e65a` on a pristine archive. Four gates pass (ruff format 1181; ruff check;
pytest `7131 passed`; node `37 pass`); the recorded-branch PR proof and the `_seen_open` settle mutants
are red. Design is G1–G4 only; `check_gh.py` 34/18/0; `check_states.py` 25/4/5.

UAT `TC-9.15-01`: **PASS via the final journey** (`2026-12-08-01`). The three setup PRs (#140, #143,
#144) were assigned and commented once, then merged by the User; the fix-loop path held (the review
send-back, the second build, the merge). The journey's J1/J2 findings are separate follow-ups. `modules.md:182` remains a recorded
correct-course detail.

