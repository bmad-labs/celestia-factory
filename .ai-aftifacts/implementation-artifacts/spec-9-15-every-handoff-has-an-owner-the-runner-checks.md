---
id: '9.15'
title: 'Every handoff has an owner the runner checks'
status: 'ready-for-dev'
epic: '9'
review_loop_iteration: 0
baseline_commit: '8f6a00d2'
deferred: []
---

# 9.15 Every handoff has an owner the runner checks

Source: `epics.md:2547-2569`. Requirements: FR-8, FR-12, FR-27. Capability: CAP-15
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:183-192`). Findings R10, R21, R8, R12
(`tests/uat/run/2026-12-06-03/findings.md`). Decision: RD-10 (`reliability-decisions.md:89-93`). Spine:
AD-6 run result (`ARCHITECTURE-SPINE.md:236`), AD-23 Setup row (`ARCHITECTURE-SPINE.md:571`).

As the User,
I want each next step after a validation or a fix to be started by the runner, not remembered by a model,
So that no Story waits on a step nobody takes (FR-8, FR-12, FR-27, RD-10).

## Story

The 2026-12-06 journey re-run stalled three times on a handoff that only a model held.

- **R10, no review request.** The App Validator passed `todo-cli.1` at `d049ace9` at 02:40:45 and told the
  Delivery Manager. The DM then wrote "I'm waiting on the Review Lead's `verdict` for
  `todo-cli.setup-readme` and `todo-cli.1`" (DM transcript, 02:41:02) and sent the Review Lead nothing. The
  Review Lead skill waits for that message: "The Delivery Manager messages you when a Story PR is ready,
  with its PR number and its SHA" (`skills/factory-review-lead/SKILL.md:91`). The DM skill's
  `## Validate a Story` (`skills/factory-delivery-manager/SKILL.md:120-124`) ends at the Validator message
  and has no step for a pass. Cost: 16 minutes, until the 02:54 health digest woke the DM.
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
  only as a log line (`dispatch_story_handler.py:31-35`).

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | every Holdout Scenario or criterion result at a Story PR's head passes | the runner sends the Review Lead one `review-request` inbox item that names the PR and the SHA, once per head, and the Delivery Manager skill names the same step | `epics.md:2555-2557` |
| 2 | a re-dispatched Story in `claimed` whose Dev session pushed a new head and opened no `building` move | the build-result reader reads that head as for `building`, writes the result, and rings the Delivery Manager | `epics.md:2559-2561` |
| 3 | a setup Story passes validation | the runner assigns its Setup PR to the User and posts one comment that the PR is validated at its SHA and ready for the User to merge | `epics.md:2563-2565` |
| 4 | a Story validated with no review for 10 minutes, a dispatch refused 3 loops running, or a pushed head with no build result for 10 minutes | the health digest names each as one problem with the Story id | `epics.md:2567-2569` |

## Implementation Notes

### Shared trigger for AC 1 and AC 3: "validation ended and passed"

Nothing records that a validation ended. The App Validator writes one `holdout.result` per Scenario or
criterion (`record_holdout_result_usecase.py:47-61`), so "all results at the head pass" is true after the
first pass and may turn false with the next one. Use this test, all from records and the registry:

1. The run is in `validating` and `Run.validated_sha` is set (`shared/domain/entities/run.py:67`).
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

### AC 1 — the runner asks the Review Lead

- New use case `modules/delivery/usecases/request_review_usecase.py`, class `RequestReviewUseCase`, method
  `execute_loop()`. Register it as a `loop` timer entry in `modules/delivery/delivery_module.py:23-30`,
  after `"delivery.build-result"` and before `"delivery.reconcile"`, through a new
  `DeliveryController.review_request()` (`delivery_controller.py`, beside `build_result` at `:53`).
- For each run log (`self._records.log_paths(RUN_STATES)`, as `read_build_result_usecase.py:177` does)
  whose run passes `validation_passed` and whose Story is not `kind: setup`:
  - Find the PR with `GitHubApi.pull_for_commit(sha)` (`shared/domain/apis/github_api.py:107`). None:
    skip, the next loop tries again.
  - Write one `inbox.item` to `review-lead` with `item` `review-request` (already in
    `designs/02-factory-records/P_INBOX_ITEM.schema.json`), `ref` the newest passing `holdout.result`
    record id, and `summary` `Story <id> passed validation at <sha12>; review PR #<n> at <sha>`. Key it
    `runner:review-request:<story_id>:<sha>`; read `inbox_log("review-lead")` first with
    `find_by_request_id` and write nothing when the key is there. One item per Story head.
  - Wake the Review Lead with `WakeAgentCommand("review-lead", "review-request")`, the same way
    `read_build_result_usecase.py:566-570` `_wake` does; a failed wake is logged, the item stays.
- Skill text, same Story:
  - `skills/factory-review-lead/SKILL.md:91`: "The Delivery Manager messages you when a Story PR is
    ready" becomes "A `review-request` inbox item names a Story PR ready for review, with its PR number and
    its SHA." Keep the rest of the paragraph.
  - `skills/factory-delivery-manager/SKILL.md` `## Validate a Story` (`:120-145`): add one paragraph. When
    the App Validator reports a pass, the runner sends the Review Lead its `review-request`; send nothing
    unless 10 minutes pass with no `reviewing` move, then ask the Review Lead once with `SendMessage`
    naming the PR and the SHA.
- Design, same Story (the spec's Constraints say a change of who calls whom updates its diagram):
  - `designs/07-sequences/02-validate-and-review.puml:59` `DM -> RL : SendMessage "PR 42 ready at 3f9a1c2"`
    becomes the runner writing the `review-request` item and ringing the Review Lead; re-render the `.svg`.
  - `designs/01-project-structure/modules.md`, delivery table (`:172-179`): add the
    `RequestReviewUseCase` row (entry: timer `loop`; reads runs, holdouts, registry; writes one
    `inbox.item`; `WakeAgentCommand`; if lost: the next loop).

### AC 2 — a `claimed` run with a live Dev is read

- `read_build_result_usecase.py:195` `_pass`: read the run when its state is `BUILDING`, or `CLAIMED` and
  `live` is True (`live` is computed at `:191`). Keep `self._forget_story(run.story_id)` for every other
  state.
- `read_build_result_usecase.py:217` `_read`: same widening. A `claimed` run with no live Dev returns None,
  because `ReconcileRunsUseCase` re-dispatches it.
- The guard that stops a double read already holds: `has_result(records, head)` (`:226`) returns early when
  the head already has a result, so the re-dispatch's starting head (which carries the earlier
  `in-review` result) writes nothing until the Dev commits.
- `baseline_revision(records)` must name the re-dispatch's claim SHA, not the first claim. Check it in
  `shared/domain/rules/build_result.py` with a test; change it only if it reads the first claim.
- The runner writes the `building` move itself for such a run, before the result: the canon row is now
  `| claimed | building | The new Dev Agent session boots on the Story; or the runner, when a live Dev
  session pushed a new head without the move (R21) | Dev Agent, runner |` (`designs/README.md:166`), and
  AD-11 reads `Dev Agent; the runner for a fix-loop head pushed without the move (R21)`. In code, allow the
  runner as a writer of `(RunState.CLAIMED, RunState.BUILDING)` in `RUN_STATE_MOVES`
  (`shared/domain/entities/run.py:22-36`); the writer column there may need a set of writers. Key the move
  `runner:building:<story_id>:<head>`. The Validator's `building → validating` move then stays legal.
- The Stop-hook path `execute` (`:140-163`) calls `_read` with `prove=False`; it gains the same widening
  through `_read`, and the session lookup at `:157` already scopes it to the Dev's own Story.

### AC 3 — tell the User a Setup PR is ready

- In `RequestReviewUseCase`, a run that passes `validation_passed` and whose Story is `kind: setup` (read
  the kind from the plan as `dispatch_story_usecase.py:100` does, `self._plan.story(...)`) takes this path
  instead of AC 1. AD-23 makes the User the merger of a Setup PR, and its CI cannot be green on `main` with
  no toolchain (Escalation #83 of the run), so the Review Lead is not asked.
- Find the PR with `pull_for_commit(sha)`. Assign it to `user_github_login`
  (`shared/domain/entities/config.py:47`) with a new `GitHubApi.assign(number: int, login: str) -> None`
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

### AC 4 — the digest names a stalled Story

Add three checks in `shared/domain/rules/health_digest.py`, each returning `Problem(check, story_id,
detail)` like `stuck_labs` (`:68-95`), and call them from `RunHealthDigestUseCase._runs`
(`modules/clocks/usecases/run_health_digest_usecase.py:183-193`):

- `REVIEW_WAITING = "review-waiting"`: a run in `validating` that passes `validation_passed`, not
  `kind: setup`, whose newest `holdout.result` at `validated_sha` is older than `review_wait_min`, and with
  no later `reviewing` move. Detail: `validated at <sha12> with no review for <n> minutes`.
- `RESULT_WAITING = "result-waiting"`: a run in `claimed` or `building` with a live Dev, whose worktree
  `HEAD` differs from the last `run.build-result` `head` (or from the claim SHA when there is none), and
  whose newest run record is older than `build_result_wait_min`. Detail: `head <sha12> has no build
  result for <n> minutes`. The digest reads `HEAD` through `GitApi.ref_sha` in the use case and passes it
  in; the rule stays pure.
- `DISPATCH_REFUSED = "dispatch-refused"`: from `registry/health.json`. In
  `modules/delivery/commands/handlers/dispatch_story_handler.py:28-36`, on each refusal call
  `HealthProblemRepository.add(key, message, now)` (`shared/domain/repositories/health_problem_repository.py:12`)
  with key `dispatch-refused:<story_id>` and a message that holds the refusal text and a count. Keep the
  count in the message as `refused <n> loops running: <reason>`, read the previous count from
  `problems()`, and `remove(key)` on a dispatch that succeeds. The digest reports the key only when the
  count is at least `dispatch_refusal_loops`; below it, `recorded_problems` (`:305-314`) must skip the key.
  The handler gains the repository and a clock through its constructor (wired in `apps/runner_app.py`).

Each new wait is a named setting, never a literal:

| Key | Default | Meaning |
| --- | --- | --- |
| `review_wait_min` | `10` | A Story validated and passed with no `reviewing` move for this long is one `review-waiting` problem. |
| `build_result_wait_min` | `10` | A pushed Story head with no build result for this long is one `result-waiting` problem. |
| `dispatch_refusal_loops` | `3` | A dispatch refused this many loops running is one `dispatch-refused` problem. |

They go in `TimeoutSettings` (`shared/domain/entities/config.py:33-37`, beside `busy_no_progress_min` and
`build_pr_wait_min`), in `shared/config/schemas/factory-config.schema.json` under `timeouts` (`:107-`),
and in RD-1's table (`.ai-aftifacts/specs/spec-factory-reliability/reliability-decisions.md:12-16`).
`configuration.md` (`## Fixed timings and limits`), the design schema `designs/06-data-modeling/
factory-config.schema.json` (`timeouts`) and RD-1 already hold the three rows (correct-course); the code
must match them.

### Layers and keys

- Rules (`validation_passed`, the three checks) live in `shared/domain/rules/` and import the standard
  library and domain types only (D18). Records, the registry, `git` and `gh` are read in the use cases.
- Every write is keyed so a replayed loop writes nothing twice: the inbox item
  `runner:review-request:<story_id>:<sha>`, the PR comment marker `setup-ready:<story_id>:<sha>`, the
  health key `dispatch-refused:<story_id>`.

### Design decisions settled before the build

1. Fix-loop head: the runner writes `claimed → building` for a live Dev's pushed head (canon row and AD-11
   amended in the correct-course). No `claimed → validating` move is added.
2. The three waits are in `configuration.md`, the design config schema and RD-1.
3. A validation has ended when every result at the head passes and the App Validator's registry `status`
   is `idle`: no record marks the end of a validation, and the Validator writes one `holdout.result` per
   check (`record_holdout_result_usecase.py:47-61`). A setup Story takes the AC 3 path, never AC 1.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_validation_passed.py` — `test_should_pass_when_every_result_at_the_validated_sha_passes_and_the_validator_is_idle`, `test_should_not_pass_when_one_result_at_the_sha_fails`, `test_should_not_pass_when_the_validator_is_busy`, `test_should_not_pass_when_no_result_names_the_validated_sha`; `modules/delivery/usecases/test_request_review_usecase.py` — **first, from the run:** `test_should_send_the_review_lead_one_review_request_when_todo_cli_1_passed_at_d049ace`, then `test_should_write_nothing_when_the_same_head_was_requested_before`, `test_should_write_nothing_when_no_pr_has_the_head`, `test_should_keep_the_item_when_the_wake_fails`, `test_should_write_a_second_item_when_the_head_moves` |
| 2 | `modules/delivery/usecases/test_read_build_result_usecase.py` — **first, from the run:** `test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a`, then `test_should_ring_the_dm_when_a_claimed_runs_head_is_read`, `test_should_write_nothing_when_a_claimed_run_has_no_live_dev`, `test_should_write_nothing_when_the_claimed_head_already_has_a_result`, `test_should_read_the_baseline_of_the_newest_claim_when_the_story_was_redispatched` |
| 3 | `modules/delivery/usecases/test_request_review_usecase.py` — `test_should_assign_the_user_and_comment_once_when_a_setup_story_passes`, `test_should_send_no_review_request_when_the_story_is_setup`, `test_should_post_no_second_comment_when_the_marker_is_on_the_pr`; `shared/api/impl/test_github_gh_api.py` — `test_should_call_gh_pr_edit_add_assignee_when_assign_is_called` |
| 4 | `shared/domain/rules/test_health_digest.py` — `test_should_name_review_waiting_when_a_passed_story_has_no_review_for_ten_minutes`, `test_should_name_nothing_when_the_review_started`, `test_should_name_result_waiting_when_a_pushed_head_has_no_result_for_ten_minutes`, `test_should_skip_dispatch_refused_when_the_count_is_below_three`; `modules/delivery/commands/handlers/test_dispatch_story_handler.py` — `test_should_add_a_dispatch_refused_problem_with_a_count_when_the_dispatch_is_refused`, `test_should_remove_the_problem_when_the_dispatch_succeeds`; `modules/clocks/usecases/test_run_health_digest_usecase.py` — `test_should_report_the_three_stall_checks_with_the_story_id` |

## UAT

`tests/uat/testcases/TC-9.15-01-every-handoff-has-an-owner.md`. NOT RUN until the build.

## Verification

Not built.
