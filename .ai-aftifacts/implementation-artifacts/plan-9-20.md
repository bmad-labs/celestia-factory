# Plan — Story 9.20: Every obligation has an owner and a deadline

Plan phase only. The builder writes the Story record, the code, the tests and the UAT run.

**Approved: Option A of `sprint-change-proposal-2026-12-06-building-row-trigger.md`.** The User approved
the technical-design contract (a new record kind, `branch.pushed`). Clauses A1–A13 are the design and
render work; A14–A17 are the code. All of them land inside this Story, in the order below.

Spec: `spec-9-20-every-obligation-has-an-owner-and-a-deadline.md`. ACs: `epics.md:2676-2702`.
Requirements: FR-17, FR-27; spine AD-26 (`ARCHITECTURE-SPINE.md:610-621`); CAP-20
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:230-239`). Design:
`designs/09-story-pipeline/obligations.md` (table `:17-25`, outcomes `:30-40`, sweep `:58-72`, settings
`:74-79`). Decisions RD-10 (replaced), RD-14, RD-15 are settled; this plan does not reopen them.

## Goal and definition of done

**Goal.** Each runner loop projects the open obligations from the records. An overdue row is rung again
up to `rering_cap`, then raises one `obligation-overdue` health problem, then opens one Escalation
`escalate_after_min` after its deadline. Every action writes `obligation.overdue`. A late settling record
ends the row. `turn.ended` `next: unsettled` makes every row the session owns overdue at once (AD-26).

**Done.** Every AC has a test that fails before the change; the design contract renders and its checks
pass; the four repository gates pass; the R10 replay fixture rings the Delivery Manager with no operator
step; `branch.pushed` exists in the canon, the catalog, the shipped schemas and the code; the UAT case
runs on `factory-lab`.

## Order of record and current design

- `ARCHITECTURE-SPINE.md:618`: "The ledger is a projection of the records, rebuilt on every runner loop,
  never a store of its own." A push must therefore leave a record.
- `agent.push` leaves no record today (`modules.md:337`; `obligations.md:33-34`;
  `push_own_branch_usecase.py:33-43`), so the approved proposal adds `branch.pushed` (A1–A17).
- `obligations.md:19-25` fixes the seven rows; A6 rewrites the building row to open on the newest
  `branch.pushed` of a Story whose `sha` has no `run.build-result`.
- `obligation.overdue.md:26-32` and `P_OBLIGATION_OVERDUE.schema.json` already fix that record;
  `attempt` is required and `minimum: 1`.
- `P_HEALTH.schema.json:35` already lists `obligation-overdue`.
- `turn.ended.md:28-31` fixes `next: none|unsettled`.
- `modules.md:128` already names `SweepObligationsUseCase`, timer `loop`.
- Patterns to reuse: Escalation `execute_request_usecase.py:602-624`; ring
  `apply_escalation_deadlines_usecase.py:58-76`; doorbell `rewake_inboxes_usecase.py:38-50`.

## Gaps and their disposition

**G1 — the building row had no opening record. RESOLVED by the approved Option A.** `branch.pushed`
becomes the trigger (A1–A3, A6, A9–A10, A12–A17); the ledger stays a projection of the records.

**G2 — a refused dispatch is not observable in the sweep. SETTLED by the leader.** The spec's memory
counter is the rule: one `DispatchRefusals` object in the composition root, incremented and cleared by
`DispatchStoryHandler`, read by `SweepObligationsUseCase`; a restart resets it, which only delays a ring.

**G3 — the health-item key repeated across digests. SETTLED.** The digest writes the item, key
`runner:obligation:<key>:health-item:<digest id>`, `ref` = the digest id. This avoids `CF104`.

**G4 — one named test was in the wrong file. SETTLED.** It stays in `test_run_health_digest_usecase.py`
with its exact name.

## Files and tasks

### Stage 1 — the approved design contract (A1–A13) and its renders

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T1 | `designs/02-factory-records/_catalog.json:1358` | **A1.** Insert the `branch.pushed` entry before the `holdout.result` entry: path `pushes.jsonl`, class `log`, schema `P_BRANCH_PUSHED`, module `github_writes`, the example and the three error rows exactly as the proposal gives them. | AD-8, AD-14, AD-26; proposal A1 |
| T2 | `designs/02-factory-records/P_BRANCH_PUSHED.schema.json` *(new)* | **A2.** The payload schema: required `branch`, `sha`; optional `story_id` (absent for a shared Agent). Copy the proposal's file verbatim. | proposal A2 |
| T3 | `designs/README.md:109` | **A3.** Add the canon row `branch.pushed \| pushes.jsonl \| log \| runner, for the caller's celestia push \| ... (AD-8, AD-26)` after `run.build-result`. | proposal A3 |
| T4 | `designs/01-project-structure/modules.md:337`, `:341` | **A4, A5.** The `github_writes` writes row now says "one `branch.pushed` for each successful `agent.push` (`pushes.jsonl`)". The `PushOwnBranchUseCase` row adds "appends one `branch.pushed` keyed by the call's `request_id`". | proposal A4-A5 |
| T5 | `designs/09-story-pipeline/obligations.md:21`, `:32-34` | **A6, A7.** The building row opens on "the newest `branch.pushed` of a Story with no `run.build-result` at its `sha`" and settles on that result "or a newer `branch.pushed` of the same Story". The outcome list drops `push` from the writes that leave no record. | AD-26; proposal A6-A7 |
| T6 | `.ai-aftifacts/specs/spec-factory-reliability/reliability-decisions.md:102-105` | **A8.** RD-14: `push` now writes `branch.pushed`; only `pr open`, `comment`, `issue open` leave no record. | proposal A8 |
| T7 | `.ai-aftifacts/implementation-artifacts/spec-9-20-every-obligation-has-an-owner-and-a-deadline.md:102-103`, `:114-116` | **A9, A10.** The run rows read `pushes.jsonl` too; the building-row note names `branch.pushed`, its `sha`, the supersession and `push time + build_result_wait_min`. | proposal A9-A10 |
| T8 | `designs/03-ingress-api/_api.json:3628` | **A11.** `agent.push` description gains ", and write one branch.pushed record." Input and output schemas do not change. | proposal A11 |
| T9 | `tools/render_record_catalog.py:59-60` | **A12.** Add `"pushes": ("branch.pushed",)` to the read-name join. The rendered entry must be `{"name": "pushes", "kinds": ("branch.pushed",), "root": "factory", "path": "pushes.jsonl"}`. | proposal A12 |
| T10 | `runtime/celestia/shared/files/repositories/test_schemas.py:58-60` | **A13.** `test_should_know_the_43_catalog_kinds...` becomes `..._44_...`, `expected_count = 44`. | proposal A13 |
| T11 | rendered output | **§6.1-6.3.** Run from the design folder: `python3 tools/render_records.py`, then from the repository root `uv run --no-project tools/render_record_catalog.py`, then from the design folder `python3 tools/render_api.py`. Never hand-edit a rendered file. The catalog render must pass before any code starts. | proposal §6; `tools/README.md:9-11` |
| T12 | design checks | **§6.5.** Run from the design folder: `uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 python "$PROJECT_ROOT/.claude/skills/architecture-design/scripts/validate_json.py" 02-factory-records .` and `uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 python tools/check_records_negative.py`. | proposal §6.5; `tools/README.md:19` |
| T13 | `runtime/celestia/shared/files/repositories/schemas/02-factory-records/` | **§6.4.** Copy the two design schemas byte for byte: `branch.pushed.schema.json` and `P_BRANCH_PUSHED.schema.json`. `test_schemas.py:31-40` fails when a design schema has no copy; `:47-55` compares each copy. | proposal §6.4 |

### Stage 2 — the push record's code (A14–A17)

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T14 | `runtime/celestia/modules/github_writes/models/requests/push_branch_request.py:13-20` | **A14.** Add `request_id: str` and fill it in `from_params` from `params["request_id"]`. The dataclass is frozen and `from_params` is the only construction site. | proposal A14; `_api.json:3629-3646` |
| T15 | `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:21-43` | **A15.** Constructor gains `records: RecordRepository` (before `snapshots`) and `now`. After the successful push and the `sha` read, `_write_push` appends one `branch.pushed` on `record_source("pushes")` with `branch`, `sha`, `story_id` only when `story_id_of(worktree)` answers, the caller's `agent_id` and the call's `request_id`. Module constants `PUSHES` and `BRANCH_PUSHED`. | AD-8, AD-26; proposal A15 |
| T16 | `runtime/celestia/apps/runner_app.py:718` | **A16.** `PushOwnBranchUseCase(outside.git, app_token, home.work, records, snapshots)`. | proposal A16 |
| T17 | `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py` | **A17.** `test_should_write_a_branch_pushed_record_when_a_push_succeeds`, `test_should_write_no_second_record_when_the_same_request_id_is_pushed_again`, `test_should_omit_story_id_when_a_shared_agent_pushes_its_own_branch`. The existing tests already pass `request_id` in their params and need no change. | proposal A17 |

### Stage 3 — Story 9.20

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T18 | `runtime/celestia/shared/domain/entities/config.py:32-38` | Add the nine `TimeoutSettings` fields with the defaults below; replace the docstring "RD-1's three waits" with "the waits the runner reports". `load_config.py:241` already passes the table through. | FR-27; AD-26; `configuration.md:100-108`; `obligations.md:74-79` |
| T18 | `runtime/celestia/shared/domain/entities/test_config.py` | `test_should_load_the_obligation_waits_when_timeouts_omits_them`: `TimeoutSettings()` answers all nine defaults. | AC 2 |
| T19 | `runtime/celestia/shared/domain/entities/obligation.py` *(new)* | `Obligation(key, owner, opened_by, opened_at, deadline: datetime \| None, story_id=None, refusals=0, settled_by=())` — `deadline` is None only for a `claimed` row, whose clock is `refusals`. `Action(key, kind: rering\|health\|escalation, attempt, deadline)`. Standard library and domain types only (D18). | FR-17, FR-27; AD-26; `obligations.md:12-25` |
| T20 | `runtime/celestia/shared/domain/rules/obligations.py` *(new)* | `open_obligations(records_by_log, sessions, settings, now, refused_dispatches=None)`; `overdue_actions(obligations, done_actions, settings, clock)`; `obligation_problems(health_problems, obligation_records)`; `addressed_to_operations(obligation_records)`. Pure; imports `Problem`, `OBLIGATION_OVERDUE`, `OBLIGATION_KEY` from `health_digest.py` (no cycle: `health_digest` must not import `obligations`). | AC 1-4; FR-17, FR-27; AD-26; `obligations.md:17-72` |
| T20 | `runtime/celestia/shared/domain/rules/test_obligations.py` *(new)* | The fourteen AC 1-4 tests in the spec's names, plus the supporting tests listed below. | AC 1-4 |
| T21 | `runtime/celestia/shared/domain/rules/health_digest.py` | Add `OBLIGATION_OVERDUE = "obligation-overdue"` and `OBLIGATION_KEY = "runner:obligation:"` beside `HEALTH_PROBLEM` (`:39-40`). `recorded_problems` (`:305-314`) skips `OBLIGATION_KEY` like it skips `DEPENDENCY_KEY`. Add `digest_items(problems, digest, now, to_operations)`: one DM item as today via `digest_item`, plus one item per OD-owned key keyed `runner:obligation:<key>:health-item:<digest id>`, `ref` = the digest id. | AC 2; FR-27; AD-26; `obligations.md:64-66`; `P_HEALTH.schema.json:35` |
| T21 | `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py` | Add `_obligation_rows()` (health problems with the prefix, mapped through `obligation_problems`) to `_agent_rows` (`:233-248`), so the row answers every loop, due or early. In `_write` (`:140-159`) read `obligations.jsonl` once, take `addressed_to_operations`, call `digest_items`, write each item and wake each recipient. | AC 2; FR-27; AD-26; `run_health_digest_usecase.py:72-82` |
| T21 | `runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py` | `test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem`. Extend `WindowRecords` only if `obligations.jsonl` must be seeded. | AC 2 |
| T22 | `runtime/celestia/shared/common/utils/dispatch_refusals.py` *(new)* | Mutable by design, so it stays out of `shared/domain/` (D18). `class DispatchRefusals`: `refused(story_id)` adds 1, `dispatched(story_id)` deletes the key, `count(story_id)` answers 0 when absent. A plain `dict[str, int]`; one worker thread serializes every call (`runner_app.py:429-431`), so no lock. | AC 2; FR-27; the spec's claimed-row note |
| T22 | `runtime/celestia/shared/common/utils/test_dispatch_refusals.py` *(new)* | `test_should_count_a_refused_dispatch_for_its_story`, `test_should_clear_the_refusal_count_when_a_dispatch_is_not_refused`, `test_should_answer_zero_for_a_story_the_new_counter_never_saw`. | AC 2 |
| T22 | `runtime/celestia/modules/delivery/commands/handlers/dispatch_story_handler.py:23-37` | Constructor takes `refusals: DispatchRefusals` as its second argument. The `except (FactoryError, OSError)` branch calls `refused(command.story_id)`; the success path calls `dispatched(command.story_id)`. | AC 2 |
| T22 | `runtime/celestia/modules/delivery/commands/handlers/test_dispatch_story_handler.py` | Pass a `DispatchRefusals()` to each construction; add `test_should_count_the_refusal_when_a_dispatch_is_refused` and `test_should_clear_the_count_when_the_next_dispatch_succeeds`. | AC 2 |
| T23 | `runtime/celestia/modules/clocks/models/requests/sweep_obligations_request.py` *(new)* | Frozen dataclass, no field, like `advance_help_clocks_request.py:1-6`. | AC 2; `modules.md:128` |
| T23 | `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py` *(new)* | `SweepObligationsUseCase(records, registry, health, config, bus, clock, refusals)`. Reads the logs (including `pushes.jsonl`) and the refusal counts, calls `open_obligations(..., refused_dispatches={story: refusals.count(story)})`, then `overdue_actions`; writes `obligation.overdue` and each effect. Maintains the health problems: `add` for an open row with a health record, `remove` for a prefix key with no open row. Returns `ClockResponse`. | AC 2, 3, 5; FR-17, FR-27; AD-26; `obligations.md:58-72` |
| T23 | `runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py` *(new)* | The five AC 2-5 tests, plus `test_should_not_ring_a_claimed_row_when_a_restart_cleared_its_refusal_count`. | AC 2, 3, 5 |
| T24 | `runtime/celestia/modules/clocks/clocks_module.py:25-43` | Add the `sweep_obligations` parameter and `"clocks.sweep-obligations"` in `loop`, after `clocks.apply-escalation-deadlines` and before `clocks.health-digest`. | AC 2; `modules.md:128` |
| T24 | `runtime/celestia/modules/clocks/test_clocks_module.py` | Add the named test; rename `test_should_hold_one_tick_entry_and_four_loop_entries...` (`:35`) to `..._five_loop_entries...`. | AC 2 |
| T25 | `runtime/celestia/apps/runner_app.py` | Create **one** `DispatchRefusals()` in `build_runner`, next to `bus` (`:501`). Pass it into `_command_handlers(...)` so `DispatchStoryHandler` gets it (`:943-955`), and into `SweepObligationsUseCase` (`:648-670`); pass the sweep to `clocks_module.timer_entries`. | AC 2; composition root |
| T25 | `runtime/celestia/apps/test_runner_app.py:434-457`, `:550-573` | Insert `clocks.sweep-obligations` in both expected loop lists, in the same position. | AC 2 |
| T26 | `tests/uat/testcases/TC-9.20-01-...md` and `tests/uat/run/` | Run the four scenarios on `factory-lab`; record PASS/FAIL/BLOCKED per scenario in the spec's `## Verification`. | AGENTS.md §15 |

## Settings

Defaults, as `configuration.md:100-108` and `obligations.md:74-79`:

| Key | Default | Read by |
| --- | --- | --- |
| `item_outcome_wait_min` | 10 | `item:` deadline |
| `review_wait_min` | 10 | `validating` DM deadline (R10) |
| `build_result_wait_min` | 10 | `building` deadline, from the push |
| `dispatch_refusal_loops` | 3 | `claimed` row's refusal cap |
| `review_verdict_wait_min` | 30 | `reviewing` deadline |
| `grade_wait_min` | 10 | `grading` deadline |
| `parked_wait_min` | 30 | `parked` deadline |
| `rering_cap` | 2 | rings before the health problem |
| `escalate_after_min` | 30 | Escalation after the deadline |

All are integers, `minimum: 1`.

**The two schema copies.** Both already hold all nine keys with these defaults, so no schema edit is
needed: `designs/06-data-modeling/factory-config.schema.json:131-175` and
`runtime/celestia/shared/config/schemas/factory-config.schema.json:131-175` are line-for-line equal there.
`runtime/config/factory.toml` holds no `[timeouts]` table, so every install takes these defaults (the
accepted deferred item at `deferred-work.md:531`). The only stale text is the `TimeoutSettings` docstring.

## First failing test

`runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py`:
`test_should_write_a_branch_pushed_record_when_a_push_succeeds` (T17). Arrange: a `FakeRecords`, a git
fake whose `ref_sha` answers a head, a worktree under `work/lab-1/story-1-2/` so `story_id_of` answers
`1-2`. Act: `target.execute(PushBranchRequest.from_params({"request_id": "lab-1-dev:push:1-2:abc",
"branch": "story/1-2-x"}, caller))`. Assert: one `branch.pushed` on `pushes.jsonl`, with `branch`, `sha`,
`story_id == "1-2"`, `agent == "lab-1-dev"`, `request_id` from the call. It fails because the use case
writes nothing (`push_own_branch_usecase.py:33-43`).

Then, in T20, the first rule test:
`test_should_open_an_item_obligation_for_the_recipient_when_an_inbox_item_is_written`. Arrange: one
`inbox.item` `to: lab-1-dev` at `NOW`, no ack, `TimeoutSettings()`, and `target = open_obligations`. Act:
`rows = target({"agents/lab-1-dev/inbox.jsonl": [item]}, (), settings, NOW)`. Assert: one row,
`key == f"item:{item.id}"`, `owner == "lab-1-dev"`, `deadline == NOW + 10 min`.

## Order of tasks

T1–T13 (the approved design contract, its renders and checks) come first; T11's catalog render must pass
before any code. T14–T17 add the push record's code. T18–T25 are Story 9.20: settings, value objects,
the rule and its tests, digest routing, the refusal counter, the sweep, its timer, and the composition
root. Then the four repository gates, then T26 (the UAT).

The R10 replay test is written inside T23, before the other AC 2 use-case tests.

## AC → test map

Every name is exactly the spec's.

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_obligations.py`: `test_should_open_an_item_obligation_for_the_recipient_when_an_inbox_item_is_written`, `test_should_settle_the_item_obligation_when_the_owner_acks_and_records_an_outcome`, `test_should_keep_the_item_obligation_open_when_the_owner_acks_and_records_nothing`, `test_should_settle_a_notice_item_on_its_ack_alone`, `test_should_give_the_validating_row_to_the_dm_when_every_result_is_in`, `test_should_open_a_building_row_when_a_pushed_head_has_no_result`, `test_should_skip_a_parked_row_when_an_escalation_names_the_story`, `test_should_derive_the_same_keys_and_deadlines_from_the_same_records` |
| 2 | `shared/domain/rules/test_obligations.py`: `test_should_ring_again_when_a_row_is_overdue_and_below_the_cap`, `test_should_raise_health_once_when_the_rings_reach_the_cap`, `test_should_escalate_once_when_escalate_after_min_passed`, `test_should_not_count_sleep_toward_a_deadline`; `modules/clocks/usecases/test_sweep_obligations_usecase.py`: `test_should_write_an_overdue_record_and_a_ring_item_for_each_rering`, `test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem`, `test_should_open_a_rescue_escalation_as_the_runner`, `test_should_write_nothing_twice_when_the_loop_replays`, `test_should_go_on_with_other_rows_when_one_ring_fails`; `modules/clocks/test_clocks_module.py`: `test_should_register_the_sweep_in_the_loop_timer`; `shared/domain/entities/test_config.py`: `test_should_load_the_obligation_waits_when_timeouts_omits_them` |
| 3 | `shared/domain/rules/test_obligations.py`: `test_should_close_the_row_when_a_settling_record_comes_after_a_ring`; `modules/clocks/usecases/test_sweep_obligations_usecase.py`: `test_should_write_no_ring_after_a_late_outcome` |
| 4 | `shared/domain/rules/test_obligations.py`: `test_should_make_every_owned_row_overdue_when_the_session_turn_ended_unsettled` |
| 5 | `modules/clocks/usecases/test_sweep_obligations_usecase.py`: `test_should_ring_the_dm_when_todo_cli_1_passed_at_d049ace_and_the_dm_recorded_no_outcome` |

`test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem` runs in
`test_run_health_digest_usecase.py` (G4); the name does not change.

**Supporting tests** (not in the spec's map; they prove the leader's OQ2 ruling and the approved A6
trigger):

- `shared/domain/rules/test_obligations.py` — `test_should_mark_the_claimed_row_overdue_when_the_refusals_reach_the_cap`;
  `test_should_supersede_the_building_row_when_a_newer_push_arrives`;
  `test_should_open_no_building_row_when_the_push_has_a_result_at_its_sha`.
- `shared/common/utils/test_dispatch_refusals.py` — `test_should_count_a_refused_dispatch_for_its_story`,
  `test_should_clear_the_refusal_count_when_a_dispatch_is_not_refused`,
  `test_should_answer_zero_for_a_story_the_new_counter_never_saw`.
- `modules/delivery/commands/handlers/test_dispatch_story_handler.py` —
  `test_should_count_the_refusal_when_a_dispatch_is_refused`,
  `test_should_clear_the_count_when_the_next_dispatch_succeeds`.
- `modules/clocks/usecases/test_sweep_obligations_usecase.py` —
  `test_should_not_ring_a_claimed_row_when_a_restart_cleared_its_refusal_count`.

## Behaviour to build

### `open_obligations` (AC 1)

- **Item rows.** Read each Agent's `inbox_log(agent_id)` (`inbox.py:20`). An `inbox.item` opens
  `item:<id>`, owned by its `to`, deadline `item time + item_outcome_wait_min`. `notice` and `health`
  items settle on their ack alone; every other item settles when an `inbox.acked` names it **and** a
  record after the ack has `agent == owner`, or a `channel.message` after the ack has `from == owner`
  (`obligations.md:30-40`). A stopped Agent's unacked item stays `RewakeInboxesUseCase`'s job
  (`rewake_inboxes_usecase.py:38-50`); the row is overdue at its deadline all the same.
- **Run rows.** Read each `runs/*/state.jsonl` (`run_health_digest_usecase.py:67`) and `pushes.jsonl`.
  Only the newest `run.state-changed` opens a state row; a later move opens the next row and the old key
  disappears. Owner and deadline come from `obligations.md:20-25`, **not** from `RUN_STATE_MOVES`
  (`run.py:21-41`). Map Lab member roles through `run.lab_id` to `lab-<n>-dev` / `lab-<n>-validator`.
- **Two-step `validating`.** While the Validator is not `idle`, or no `holdout.result` names the SHA,
  the App Validator owns the row with deadline `validating move + busy_no_progress_min`. When at least
  one result names the SHA and the Validator's session is `idle` (or absent), the Delivery Manager owns
  it with deadline `newest result + review_wait_min`. This is the R10 row.
- **Building (A6).** For each Story, take the **newest** `branch.pushed` whose `story_id` is that Story.
  It opens `run:<story>:building:<push record id>`, owned by the Lab's Dev from that Story's run
  `lab_id`, with deadline `push time + build_result_wait_min`, unless a `run.build-result` in the Story's
  state log names that `sha` in its `head` field. A newer push of the Story supersedes the row: only the
  newest can open. No push, no row. A push with no `story_id` (a shared Agent) opens no row. A Story push
  with no run log opens none and logs a warning, because no Lab names the owner.
- **Claimed.** The Delivery Manager owns it. Its clock is the count of consecutive refused dispatches:
  `refusals = refused_dispatches.get(story_id, 0)`, `deadline = None`. It is overdue when
  `refusals >= dispatch_refusal_loops` (`configuration.md:102`). The first `obligation.overdue` for that
  key writes `deadline = clock.now()`; later actions reuse that record's `deadline`.
- **Reviewing.** The Review Lead owns it unless a `review.verdict` at the SHA exists.
- **Parked.** Skip the row when `escalations_from(...)` (`escalation.py:82`) holds an open Escalation
  whose `story_id` is the Story; the User owns that wait (FR-17).
- **Restart.** Every key, owner and deadline above comes from record times, except the claimed row's
  refusal count. A restart starts that count at 0, so the claimed row arrives up to
  `dispatch_refusal_loops` loops late; its key and owner do not change.
- **Clock.** `overdue_actions` decides "overdue" with `clock.awake_since(row.opened_at) >= deadline -
  opened_at`, the `Escalation.deadline_expired` shape (`escalation.py:83-87`), so a Mac sleep makes no
  row overdue (AD-12). `open_obligations` keeps `now`.

### `overdue_actions` (AC 2)

- The actions already done for a key are its `obligation.overdue` records; `attempt` is the count of
  `rering` records + 1.
- A row is overdue when it has a deadline and `clock.awake_since(opened_at)` reaches it, or when it is
  a claimed row and `refusals >= dispatch_refusal_loops`.
- Below `rering_cap`, and at least one `RUNNER_LOOP_INTERVAL` after the newest `rering` record: `rering`.
- At `rering_cap` with no `health` record: `health`, `attempt = rering_cap`.
- When the row is overdue and `clock.awake_since(deadline) >= escalate_after_min` and no `escalation`
  record: `escalation`, `attempt = rering_cap`. Each `Action` carries the deadline; a claimed row uses
  `clock.now()` the first time and the first record's `deadline` after.
- A settled row never reaches this function, so AC 3 needs no special case.

### The dispatch refusal counter (AC 2)

`DispatchRefusals` (T22) over a plain dict; `DispatchStoryHandler` increments on a refusal and clears on
a success; `runner_app.build_runner` creates the one object and passes it to both the handler and the
sweep. A restart builds a new object, so the count starts at 0.

### The sweep (AC 2, 3, 5)

- Reads once per loop: `agents/*/inbox.jsonl`, `labs/lab-*/agents/*/inbox.jsonl`, `runs/*/state.jsonl`,
  `runs/*/holdouts.jsonl`, `pushes.jsonl`, `escalations.jsonl`, the `turns.jsonl` files, `obligations.jsonl`.
  Outcome logs (`requests.jsonl`, `help/requests.jsonl`, `decisions.jsonl`, the channel logs) are read
  only when an acked, unsettled item row exists.
- **Ring.** Item (`notice(...)`), then `obligation.overdue` `action: rering`, then
  `WakeAgentCommand(owner)`. Summary: "Overdue: <what settles it> for <story>; decide the next step".
- **Health.** `obligation.overdue` `action: health`, then `health.add(f"{OBLIGATION_KEY}{key}", detail,
  now)`. The digest writes and routes the item.
- **Escalation.** `obligation.overdue` `action: escalation`, then `OpenEscalationCommand` with
  `agent_id=RUNNER`, `role=Role.OPERATIONS_DIRECTOR`, `escalation_kind=EscalationKind.RESCUE`,
  `request_id=f"{OBLIGATION_KEY}{key}:escalation"`, `story_id` when the row names one, `deadline_hours=None`,
  and the FR-17 fields the spec lists.
- **Health problem lifecycle.** Every loop, `add` again for an open row that has a health record, and
  `remove` every prefix key whose obligation key has no open row.
- **One row never stops the loop.** Catch per row and log (`rewake_inboxes_usecase.py:46-48`).
- `"clocks.sweep-obligations"` runs before `clocks.health-digest` so the problem reaches the same loop's
  digest.

### Idempotency keys

| Write | Path | Key |
| --- | --- | --- |
| push record | `pushes.jsonl` | the call's `request_id` (A14-A15) |
| ring item | `agents/<owner>/inbox.jsonl` | `runner:obligation:<key>:<attempt>` |
| ring record | `obligations.jsonl` | `runner:obligation:<key>:<attempt>` |
| health record | `obligations.jsonl` | `runner:obligation:<key>:health` |
| OD health item | `agents/operations-director/inbox.jsonl` | `runner:obligation:<key>:health-item:<digest id>` |
| DM digest item | `agents/delivery-manager/inbox.jsonl` | `runner:health-item:<digest id>` (unchanged) |
| escalation | `escalations.jsonl` | `runner:obligation:<key>:escalation` |

Check each key with `find_by_request_id` (`record_repository.py:34`) before the effect. A ring item and
its record share a key in two different files, which is legal: the index is per path
(`jsonl_record_repository.py:107-108`).

**Restart.** The ledger is rebuilt from files: the same keys, owners and deadlines, and `attempt` from
the same `obligation.overdue` records. The health problem is re-`add`ed on the next loop. The ring
spacing reads the newest `rering` record, not memory. Only the dispatch-refusal count resets, which
delays the claimed row's first ring and changes nothing else. A push retried with the same
`request_id` writes one record; a different head with that key is refused `CF104` after the push and
needs a new `request_id` (the existing rule, A14).

## Proof each planned check can fail

Each row names one edit that must turn the test red.

| Test | Mutant |
| --- | --- |
| `...write_a_branch_pushed_record...` | drop `_write_push` — no record |
| `...write_no_second_record...same_request_id...` | append without `Record.create`'s key — two records |
| `...omit_story_id...shared_agent...` | always include `story_id_of(worktree)` — an empty `story_id` |
| `...open_an_item_obligation...` | drop the `inbox.item` scan — no rows |
| `...settle...acks_and_records_an_outcome` | settle on the ack alone for every item |
| `...keep...open...acks_and_records_nothing` | settle on any owner record before the ack |
| `...settle_a_notice_item_on_its_ack_alone` | apply the outcome rule to `notice`/`health` |
| `...validating_row_to_the_dm...` | ignore the Validator's `idle` status — the row stays with the Validator |
| `...open_a_building_row...pushed_head...` | ignore `pushes.jsonl` — no row |
| `...supersede_the_building_row...newer_push...` | take the oldest push instead of the newest — the key names the old push |
| `...open_no_building_row...result_at_its_sha` | match the result's `sha` field instead of its `head` — a row opens |
| `...skip_a_parked_row...` | ignore `escalations.jsonl` — a parked row appears |
| `...same_keys_and_deadlines...` | base one deadline on `now` — the second call at a later `now` differs |
| `...claimed_row_overdue...cap` | ignore `refused_dispatches` — a claimed row never becomes overdue |
| `...count_a_refused_dispatch...` | never call `refused` — the count stays 0 |
| `...clear_the_refusal_count...` | never call `dispatched` — a count survives a good dispatch |
| `...answer_zero_for_a_story_the_new_counter_never_saw` | seed a new counter from the records — the restart test reads the old count |
| `...not_ring_a_claimed_row...restart_cleared...` | build the sweep with the pre-restart counter — it rings |
| `...ring_again...below_the_cap` | return `()` for every row below the cap |
| `...raise_health_once...cap` | ring at the cap instead of health |
| `...escalate_once...` | return `escalation` on the first overdue loop |
| `...no_sleep...` | use `(clock.now() - opened_at)` instead of `awake_since` — a wall-only sleep becomes overdue |
| `...overdue_record_and_a_ring_item...` | write the item but not the record |
| `...health_item_to_the_operations_director...` | address every digest item to the DM — the OD inbox is empty |
| `...rescue_escalation_as_the_runner` | send `Role.DELIVERY_MANAGER` or drop `EscalationKind.RESCUE` |
| `...write_nothing_twice...replays` | skip `find_by_request_id` — two records |
| `...go_on_with_other_rows...one_ring_fails` | let the exception escape — the second row is never rung |
| `...register_the_sweep...` | omit the entry from `timer_entries` |
| `...load_the_obligation_waits...` | omit the fields — `AttributeError` |
| `...ring_the_dm_when_todo_cli_1_passed...` | see below |

**AC 5's fixture and its mutants.** `test_should_ring_the_dm_when_todo_cli_1_passed_at_d049ace...`
seeds, as literals with the source path in a comment:
`tests/uat/run/2026-12-06-03/evidence/final/runs/todo-cli.1.state.jsonl` lines 1-4 (claim
`02:31:01.593`, building `02:35:37.745`, `run.build-result` `in-review` at `d049ace9091d`
`02:40:10.196`, `validating` at `d049ace9091d` `02:40:23.658`, record id
`01a24939-546a-76a7-8299-9057865b81a1`), one `holdout.result` for every check at `d049ace` at
`02:40:45` (no holdout log is in the evidence folder; the pass time is `findings.md`'s `02:40:45`), the
Validator session `idle`, and the DM's `message` item. `review_wait_min=10`, clock `02:51:00`. Assert one
`rering` attempt 1 for `run:todo-cli.1:validating:01a24939-546a-76a7-8299-9057865b81a1`, owner
`delivery-manager`, `deadline == 2026-12-06T02:50:45Z`, and one item in
`agents/delivery-manager/inbox.jsonl`. Mutants: (a) take the owner from `RUN_STATE_MOVES` (`run.py:28`
puts the Review Lead on `validating → reviewing`) — the item lands in the Review Lead's inbox; (b) base
the deadline on the `validating` move (`02:50:23`) instead of the last result — the `deadline` assertion
fails; (c) skip the sweep entry — no ring at all.

## Contract check

- **Design edits are the approved proposal.** `sprint-change-proposal-2026-12-06-building-row-trigger.md`
  Option A, A1–A17, approved by the User on 2026-12-06. It is the only design change; every clause runs
  inside T1–T17.
- **One new record kind, approved.** `branch.pushed` on `pushes.jsonl` (`A1`), payload `P_BRANCH_PUSHED`
  (`A2`), canon row (`A3`), catalog render (`A12`). `obligation.overdue` and `turn.ended` already exist.
- **No new inbox item value.** `notice` (`inbox.py:9`) and `health` (`health_digest.py:40`) exist.
- **No new health check value.** `obligation-overdue` is in `P_HEALTH.schema.json:35`.
- **Out of scope.** Do not add Story 9.15's three digest checks. Keep `stuck_labs`, `stale_claims`,
  `hung_sessions` (`health_digest.py:68`, `:185`, `:248`) and `busy_no_progress_min`.
- **D18.** `shared/domain/` imports the standard library and domain types only. The refusal counter is
  mutable, so it lives in `shared/common/utils/`. No new dependency.
- **No UAT rewrite.** `TC-9.20-01` exists and matches this behaviour; run it.

## Risks

- **The design edits land inside 9.20 under the User's approval.** The two generated-file guards are
  `runtime/celestia/shared/files/repositories/test_schemas.py:58-60` (kind count 43 → 44) and
  `runtime/celestia/shared/domain/rules/test_record_catalog.py:22` (catalog drift, catches a skipped
  `render_record_catalog.py`). Run the renderers; never hand-edit their output.
- **A push record is written after the push.** A crash between the push and the append leaves a head with
  no record. The next push writes a new one; the row opens then. Accept.
- **A retried push with a new head.** The same `request_id` with a different `sha` is refused `CF104`
  after the push; the Agent needs a new `request_id`. Existing rule, documented in the use case.
- **Digest hot path.** T21 touches the only per-loop health writer. Cover the early (not due) path and
  the held-item path in the same test run.
- **A reset count delays, never loses, a ring.** After a restart the claimed row needs up to
  `dispatch_refusal_loops` new refusals.
- **Read cost.** Up to eleven glob reads per loop; the outcome logs are read lazily.
- **`turn.ended` lands with 9.19.** AC 4 is tested with a seeded record; the UAT seeds one line.
- **Health `since` resets after TTL.** `ArchiveStaleHealthUseCase` can archive a long-open problem; the
  sweep re-adds it next loop. Note it in the use-case docstring.

## Deferred items this Story unlocks

Grepped `deferred-work.md` for `obligation`, `turn.ended`, R10, R21, `9.15`, `9.20`, `review_wait_min`,
`build_result_wait_min`, `dispatch_refusal`: **no entry is closed by this Story.**
`deferred-work.md:184` (a build-result turn-end marker) and `:531` (the `[timeouts]` template gap) stay
open; neither is this Story's blocker.

## Gates and UAT

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

Then `tests/uat/testcases/TC-9.20-01-every-obligation-has-an-owner-and-a-deadline.md` on `factory-lab`:
`tart-box start`, sync the tree (exclude `tests/uat/run/`), run the four scenarios with the lowered
`[timeouts]`, copy the evidence into one `tests/uat/run/<date>-<nn>/` folder, restore `factory.toml`,
`tart-box stop`, and record PASS/FAIL/BLOCKED per scenario in the spec's `## Verification`.
