# Plan — Story 9.3: The build-result waits for the PR and wakes the App Validator

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** A Story reaches review only after the order `01-claim-and-build.puml:88-112` fixes: push, PR,
build-result naming that head, the Validator woken by the runner, and only then review (CAP-3,
`SPEC.md:53-68`; `epics.md:2266-2296`).

**Done.** Each of the seven criteria has a test that fails before the change; the four gates pass; the only
design edit is a pending doc clause (§Gaps). No new `inbox.item` value (`Q1`, `epic-9-context.md:357`).

## Order of record and current design

- `01-claim-and-build.puml:92-108`: Dev pushes and opens the PR, the `Stop` hook reads the result, the
  runner appends `run.build-result` and rings the DM **and** the Lab's App Validator.
- `modules.md:178` already names both wakes and the item that names the SHA; `designs/README.md:166` gives
  `building → validating` to the App Validator on the `in-review` result.
- `build_result.py:1-5` fixes the rule: files only, never model text.

## Gaps (flag, do not invent)

**G1 — nothing records when the spec reached `in-review` without a PR, so `build_pr_wait_min` has no
start.** Evidence: `read_build_result_usecase.py:137-170` writes only at the verdict; no record, snapshot or
`GitApi` method carries the flip time (`git_api.py:15-145`), and `worktrees.json` has no time field.
Recommendation for the MVP: keep the first sighting in the usecase's own memory
(`dict[story_id, datetime]`), because it needs no contract; caveat: a runner restart (9.13) restarts the
wait. Clean fix, if the User prefers: a `GitApi.commit_time(worktree, ref)` row in `shared-domain.md:133`
and the time of the spec's last commit. Both are testable with an injected `now`.

**G2 — the late ring's scope is unstated.** AC5 says "a head that already has a result". Under the new
rule an `in-review` result cannot exist without its PR, so the case is a PR that was closed and reopened,
or a result written before this Story. Plan rings for a recorded `in-review` result only; a recorded
`blocked` head stays the DM's (its item already names the reason). Confirm with the leader.

**G3 — `modules.md:93` (`ConfirmFinalSaveUseCase` row) does not name the new `story-end` behaviour.**
Tier detail; add it in the same pass as the §9.5 doc-fix clause in `epic-9-context.md`. Until then the code
follows CAP-3 and `AD-1` end reasons, which already list `story-end`.

## Files

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/rules/build_result.py` | `:103-106`: a turn end at `draft`, `ready-for-dev` or `in-progress` returns `None` (AC4). New pure `pr_wait_outcome(outcome, pr_at_head, first_seen_at, now, wait_min)` returning the `in-review`, a `blocked` with `no PR at <head>`, or `None` while the wait runs. |
| `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py` | Inject `GitHubApi`, `GitApi`, `AppTokenApi`, `ConfigService`. After a computed `in-review`: fetch once, compare `ref_sha(worktree, f"origin/{branch}")` with `head`, `find_pr(branch)` then `read_pr(number)` for `head_sha`; no PR → wait or `blocked`. `_ring` (`:257-273`) writes a second item to `f"{lab_id}-validator"` and wakes it. Late ring for a recorded `in-review` head. |
| `runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py` | With no stop in progress and a Dev session, append `session.ended` `story-end` (`final_save: true`) with the tick's own request id, so the later `window-closed` tick keeps the first record (`refresh_session_status_usecase.py:183-200`). |
| `runtime/celestia/shared/domain/rules/session_end.py` | *New.* `session_end_fields(entry, reason, final_save)` and `session_end_request_id(entry)` extracted from `refresh_session_status_usecase._end`, so both writers use one key. |
| `runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py` | Use the helper; no behaviour change. |
| Tests | `test_build_result.py`, `test_read_build_result_usecase.py` (extend `_dev` with `github`, `config`, `git`), `test_confirm_final_save_usecase.py`, `test_set_run_state_usecase.py` (only if AC7 has no case). |

No other file. No new dependency.

## First failing test

`runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py`:

`test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head`

Arrange: `_dev(tmp_path, status="in-review")` with a `FakeStagingGitHub` whose `find_pr` answers `None`; a
config whose `build_pr_wait_min` is 15. Act: `case.target.execute(SESSION)`. Assert: `case.results() == []`,
no `session.ended` record, no inbox item. It fails today at `read_build_result_usecase.py:104-106`, which
ends the session on any outcome.

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 `in-review` + no PR → no result, session keeps running | first test above |
| 2 remote holds `HEAD` + open PR at that head → result, `story-end`, DM and Validator woken (puml `:108`) | `test_should_write_the_result_end_the_session_and_wake_the_dm_and_the_validator_when_the_branch_and_pr_hold_head` |
| 3 wait passes with no PR → `blocked`, reason `no PR at <head>` | `test_should_write_a_blocked_result_naming_the_head_when_build_pr_wait_min_passes_with_no_pr` |
| 4 turn end at `draft`/`ready-for-dev`/`in-progress` writes nothing and stops nothing | `test_should_write_nothing_when_the_turn_ends_with_the_spec_short_of_a_verdict` (parametrized); rewrites existing `:176` `test_should_write_a_blocked_result_when_the_spec_never_flipped` |
| 5 PR appears later for a recorded head → one ring for DM and Validator | `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head`; run the read twice, assert one item each (idempotency below) |
| 6 `final-save` with no stop → `story-end`, record keeps it, reconcile may re-dispatch | `test_should_record_story_end_when_a_dev_session_saves_with_no_stop_in_progress` in `test_confirm_final_save_usecase.py`; second tick answers `window-closed` and the first record stands |
| 7 Validator start moves to `validating`; `reviewing` still refuses `CF304` | existing `test_set_run_state_usecase.py:912-984` covers both; add a `building → validating` case only if absent |

## Behaviour to build

- **Verdict gate.** Compute the outcome as today; then, only for `in-review`, require the remote branch and
  an open Story PR at `head`. Neither present and the wait has not passed → no record, no stop, no ring.
  Wait passed → `blocked`, `no PR at <head[:12]>`.
- **Idempotency key.** `_ring` already keys the item `runner:build-result:<record.id>` and `append` returns
  the first record when id and content match. The late ring calls `_ring` with the recorded result, so a
  second pass writes no second item. Prove it with the twice-run test; do not add a new marker record.
- **Wakes.** DM item unchanged; one more item to `f"{run.lab_id}-validator"` with `item: build-result`,
  `ref: record.id`, and `summary` naming the SHA to validate, then `WakeAgentCommand(validator_id,
  "build-result")`. A failed wake logs and never hides the written result (existing pattern `:270-273`).
- **Turn end.** `build_outcome` returns `None` for the three pre-build statuses even when `head` moved;
  `in-review` and `blocked` still read.
- **Final save.** No stop record, or a stop not `stopping`: append the `story-end` end line. With a stop,
  keep today's behaviour (`confirm_final_save_usecase.py:47-58`).
- **Validator start.** Built: `set_run_state_usecase.py:404` records the SHA on the `validating` move and
  `_review` refuses `CF304` (`:294-310`). Prove, do not change.

## Config key

Read `build_pr_wait_min` through `ConfigService.load().factory` (pattern:
`execute_request_usecase.py:440`), never a constant. The clause that adds the `[timeouts]` table is landing
now (`configuration.md:99`). If `FactorySettings` (`config.py:32-50`) does not expose the field when the
build starts, stop and report; do not hard-code 15.

## Risks

- **Two `gh` reads and one `git fetch` per waiting read.** `find_pr` then `read_pr` (`github_gh_api.py:99-103`,
  `:229-247`) plus a fetch is the honest cost of proving the PR. Do it only for an `in-review` outcome with
  no recorded result, and only once per `loop` pass per Story.
- **A restart restarts the wait** (G1). Accepted for the MVP; a blocked result still lands.
- **Ending a session from `final-save`.** The Agent has already saved; `StopSessionCommand` sends its
  notice and the pane closes. Test the no-stop case and the with-stop case separately, and assert the
  `window-closed` tick keeps the first `end_reason`.
- **Evidence from another `blocked` reason.** The new `no PR at` path must not fire when the branch is
  missing (that is "the worktree has no HEAD") or the spec never flipped; order the checks as today.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: no new user-visible command; the honest case is a live court on `factory-lab` (build → validate
with no manual nudge). The case is written and marked `NOT RUN`, never `BLOCKED`: the harness exists,
and the run is unscheduled because it costs 2+ hours and subscription tokens, needs the 9.3 runtime on
the product's `origin/main`, and a clean journey also needs Stories 9.6, 9.4 and 9.1. Do not pass the
product's own report as the observation.
