# Builder report — Story 9.20

Branch: `feat/epic-9-reliability`. Head before the build: `42232b30`. Commit: `a1ab09b9b7cb1aa57c83a3d31cd3d4f659ecf41d`.

Status: implementation complete. Review and UAT are not part of this report.

## Commits

| Commit | Purpose |
| --- | --- |
| `a1ab09b9b7cb1aa57c83a3d31cd3d4f659ecf41d` | Design contract A1–A17, the obligation ledger, the sweep, tests and the composition root |

This report is committed after the code commit, so it names the code commit only.

## Files changed or added

Design sources and generated output:

- `designs/02-factory-records/_catalog.json` — `branch.pushed` entry before `holdout.result`.
- `designs/02-factory-records/P_BRANCH_PUSHED.schema.json` — new payload schema.
- `designs/02-factory-records/branch.pushed.schema.json`, `branch.pushed.examples.json`, `branch.pushed.md` — rendered.
- `designs/02-factory-records/README.md` — rendered index row.
- `designs/README.md` — canon `branch.pushed` row.
- `designs/01-project-structure/modules.md` — `github_writes` writes row and `PushOwnBranchUseCase` row.
- `designs/09-story-pipeline/obligations.md` — building row and outcome list.
- `designs/03-ingress-api/_api.json`, `rpc/agent.push.md`, `rpc/openrpc.json` — `agent.push` description and its render.
- `.ai-aftifacts/specs/spec-factory-reliability/reliability-decisions.md` — RD-14 wording.
- `.ai-aftifacts/implementation-artifacts/spec-9-20-every-obligation-has-an-owner-and-a-deadline.md` — notes A9, A10, status.
- `.ai-aftifacts/implementation-artifacts/sprint-status.yaml` — `in-progress`.

Generated runtime and tools:

- `tools/render_record_catalog.py` — `"pushes": ("branch.pushed",)`.
- `runtime/celestia/shared/domain/rules/record_catalog.py` — 25 names, includes `pushes`.
- `runtime/celestia/shared/domain/rules/agent_command_catalog.py` — rendered after the `agent.push` description change.
- `runtime/celestia/shared/files/repositories/schemas/02-factory-records/branch.pushed.schema.json` — copy.
- `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_BRANCH_PUSHED.schema.json` — copy.
- `runtime/celestia/shared/files/repositories/test_schemas.py` — kind count 43 → 44.

Code and tests:

- `runtime/celestia/modules/github_writes/models/requests/push_branch_request.py`
- `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py`
- `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py`
- `runtime/celestia/modules/github_writes/test_github_writes_controller.py`
- `runtime/celestia/modules/github_writes/test_github_writes_module.py`
- `runtime/celestia/shared/domain/entities/config.py`
- `runtime/celestia/shared/domain/entities/test_config.py`
- `runtime/celestia/shared/domain/entities/obligation.py` — new.
- `runtime/celestia/shared/domain/rules/obligations.py` — new.
- `runtime/celestia/shared/domain/rules/test_obligations.py` — new.
- `runtime/celestia/shared/domain/rules/health_digest.py`
- `runtime/celestia/modules/clocks/models/requests/sweep_obligations_request.py` — new.
- `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py` — new.
- `runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py` — new.
- `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py`
- `runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py`
- `runtime/celestia/modules/clocks/clocks_module.py`
- `runtime/celestia/modules/clocks/test_clocks_module.py`
- `runtime/celestia/modules/delivery/commands/handlers/dispatch_story_handler.py`
- `runtime/celestia/modules/delivery/commands/handlers/test_dispatch_story_handler.py`
- `runtime/celestia/modules/publishing/commands/handlers/test_publish_wiki_handler.py`
- `runtime/celestia/shared/common/utils/dispatch_refusals.py` — new.
- `runtime/celestia/shared/common/utils/test_dispatch_refusals.py` — new.
- `runtime/celestia/apps/runner_app.py`
- `runtime/celestia/apps/test_runner_app.py`

## Tasks T1–T25

| Task | State | Note |
| --- | --- | --- |
| T1 | Done | Catalog entry inserted before `holdout.result`. |
| T2 | Done | `P_BRANCH_PUSHED.schema.json` verbatim. |
| T3 | Done | Canon row after `run.build-result`. |
| T4, T5 | Done | `modules.md` rows updated. |
| T6, T7 | Done | RD-14 and spec notes A9, A10. |
| T8 | Done | `agent.push` description. |
| T9 | Done | Read-name join in the renderer. |
| T10 | Done | 44 kinds. |
| T11 | Done | Renders: 44 records, 25 names, 49 API methods. |
| T12 | Done | `check_records_negative.py` passes. `validate_json.py` has 6 pre-existing failures; see below. |
| T13 | Done | Two schema copies byte for byte. |
| T14 | Done | `request_id` on `PushBranchRequest`. |
| T15 | Done | `_write_push` appends one record after the push. |
| T16 | Done | `runner_app` passes `records`. |
| T17 | Done | Three push tests. |
| T18 | Done | Nine `TimeoutSettings` fields and the docstring. |
| T19 | Done | `Obligation` and `Action`. |
| T20 | Done | `open_obligations`, `overdue_actions`, `obligation_problems`, `addressed_to_operations`, and their tests. |
| T21 | Done | Constants, `recorded_problems` skip, `digest_items`, digest routing, and the OD item test. |
| T22 | Done | `DispatchRefusals`, handler counting, and tests. |
| T23 | Done | Sweep request, sweep use case, and tests including the R10 replay. |
| T24 | Done | `clocks.sweep-obligations` before `clocks.health-digest`. |
| T25 | Done | One `DispatchRefusals` in `build_runner`, passed to the handler and the sweep. |
| T26 | Not run | The verifier owns the UAT. |

## Deviations

1. `tools/render_agent_commands.py` was run. The `agent.push` description in `_api.json` feeds
   `agent_command_catalog.py` and the Role command lists, and `test_agent_command_catalog.py` failed
   until the renderer ran. This is generated output, not a design change.
2. Existing tests that construct `PushOwnBranchUseCase` and `DispatchStoryHandler` needed the new
   constructor arguments. The plan's "need no change" note was about the request params, which did not
   change.
3. `test_runner_app.py` missing-config test expected timer counts `[7, 16, 0]`; the new loop entry makes
   it `[7, 17, 0]`.
4. `RunHealthDigestUseCase` reads `registry/health.json` once per pass and passes the result to both the
   obligation rows and the recorded rows. The reason: the obligation rows now run every loop, and a
   second read changed the existing `fail_after` test behavior. The single read keeps the old contract.
5. `_held` also reads the Operations Director's inbox. Without it, an unacked OD item would let the same
   problem look new on each early pass and write a duplicate item. This supports the plan's idempotency
   goal.
6. `_building_rows` reads `runs/<story>/state.jsonl` only, not any `runs/<story>/*` log. The holdout log
   shares the Story folder; without this filter it could replace the state log in the mapping and hide
   the Lab id.

## AC → test map

### AC 1

- `shared/domain/rules/test_obligations.py::test_should_open_an_item_obligation_for_the_recipient_when_an_inbox_item_is_written`
- `shared/domain/rules/test_obligations.py::test_should_settle_the_item_obligation_when_the_owner_acks_and_records_an_outcome`
- `shared/domain/rules/test_obligations.py::test_should_keep_the_item_obligation_open_when_the_owner_acks_and_records_nothing`
- `shared/domain/rules/test_obligations.py::test_should_settle_a_notice_item_on_its_ack_alone`
- `shared/domain/rules/test_obligations.py::test_should_give_the_validating_row_to_the_dm_when_every_result_is_in`
- `shared/domain/rules/test_obligations.py::test_should_open_a_building_row_when_a_pushed_head_has_no_result`
- `shared/domain/rules/test_obligations.py::test_should_skip_a_parked_row_when_an_escalation_names_the_story`
- `shared/domain/rules/test_obligations.py::test_should_derive_the_same_keys_and_deadlines_from_the_same_records`

### AC 2

- `shared/domain/rules/test_obligations.py::test_should_ring_again_when_a_row_is_overdue_and_below_the_cap`
- `shared/domain/rules/test_obligations.py::test_should_raise_health_once_when_the_rings_reach_the_cap`
- `shared/domain/rules/test_obligations.py::test_should_escalate_once_when_escalate_after_min_passed`
- `shared/domain/rules/test_obligations.py::test_should_not_count_sleep_toward_a_deadline`
- `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_write_an_overdue_record_and_a_ring_item_for_each_rering`
- `modules/clocks/usecases/test_run_health_digest_usecase.py::test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem`
- `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_open_a_rescue_escalation_as_the_runner`
- `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_write_nothing_twice_when_the_loop_replays`
- `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_go_on_with_other_rows_when_one_ring_fails`
- `modules/clocks/test_clocks_module.py::test_should_register_the_sweep_in_the_loop_timer`
- `shared/domain/entities/test_config.py::test_should_load_the_obligation_waits_when_timeouts_omits_them`

### AC 3

- `shared/domain/rules/test_obligations.py::test_should_close_the_row_when_a_settling_record_comes_after_a_ring`
- `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_write_no_ring_after_a_late_outcome`

### AC 4

- `shared/domain/rules/test_obligations.py::test_should_make_every_owned_row_overdue_when_the_session_turn_ended_unsettled`

### AC 5

- `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_ring_the_dm_when_todo_cli_1_passed_at_d049ace_and_the_dm_recorded_no_outcome`

### Supporting tests

- `shared/domain/rules/test_obligations.py::test_should_mark_the_claimed_row_overdue_when_the_refusals_reach_the_cap`
- `shared/domain/rules/test_obligations.py::test_should_supersede_the_building_row_when_a_newer_push_arrives`
- `shared/domain/rules/test_obligations.py::test_should_open_no_building_row_when_the_push_has_a_result_at_its_sha`
- `shared/common/utils/test_dispatch_refusals.py::test_should_count_a_refused_dispatch_for_its_story`
- `shared/common/utils/test_dispatch_refusals.py::test_should_clear_the_refusal_count_when_a_dispatch_is_not_refused`
- `shared/common/utils/test_dispatch_refusals.py::test_should_answer_zero_for_a_story_the_new_counter_never_saw`
- `modules/delivery/commands/handlers/test_dispatch_story_handler.py::test_should_count_the_refusal_when_a_dispatch_is_refused`
- `modules/delivery/commands/handlers/test_dispatch_story_handler.py::test_should_clear_the_count_when_the_next_dispatch_succeeds`
- `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_not_ring_a_claimed_row_when_a_restart_cleared_its_refusal_count`

## Gates

Run from the repository root.

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`

```text
1159 files already formatted
```

2. `uv run --no-project --with ruff==0.17.3 ruff check`

```text
All checks passed!
```

3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`

```text
6800 passed in 396.83s (0:06:36)
```

4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
pass 37
fail 0
```

## Design renders and checks

Renders:

```text
$ cd designs && python3 tools/render_records.py
rendered 44

$ uv run --no-project tools/render_record_catalog.py
rendered 25 record names into runtime/celestia/shared/domain/rules/record_catalog.py

$ cd designs && python3 tools/render_api.py
rendered 49 methods (34 agent commands)
```

The `agent.push` description also feeds the Agent command catalog:

```text
$ uv run --no-project tools/render_agent_commands.py
rendered 8 file(s) from .../designs/03-ingress-api/_api.json
```

`validate_json.py` on `02-factory-records`:

```text
ok branch.pushed.examples.json 1
...
BAD 6
```

The six failures are pre-existing and outside this Story's approved design change:

```text
FAIL obligation.overdue.examples.json[0] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL obligation.overdue.examples.json[0] []: Unevaluated properties are not allowed ('action', 'attempt', 'deadline', 'obligation', 'opened_by', 'owner', 'story_id' were unexpected)
FAIL turn.ended.examples.json[0] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL turn.ended.examples.json[0] []: Unevaluated properties are not allowed ('agent_id', 'next', 'reason', 'session_id' were unexpected)
FAIL turn.ended.examples.json[1] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL turn.ended.examples.json[1] []: Unevaluated properties are not allowed ('agent_id', 'blocks', 'next', 'reason', 'session_id' were unexpected)
```

I confirmed the same six failures on a clean `HEAD` worktree before this build. The new
`branch.pushed` schema and examples pass.

`check_records_negative.py`:

```text
negative cases 492, wrongly accepted 0
```

## Mutants

Each mutant ran in a separate exported copy of the tree. The copy is removed. No mutant is in the
working tree.

| Mutant | Edit | Red test |
| --- | --- | --- |
| Push record | Removed `self._write_push(request, worktree, sha)` | `modules/github_writes/usecases/test_push_own_branch_usecase.py::test_should_write_a_branch_pushed_record_when_a_push_succeeds` — `ValueError: not enough values to unpack (expected 1, got 0)` |
| Building supersession | `newest_by_story.setdefault(story, record)` so the oldest push wins | `shared/domain/rules/test_obligations.py::test_should_supersede_the_building_row_when_a_newer_push_arrives` — key ends in the older push id |
| R10 ring | `if results and False:` in `_validating_owner` so the Validator stays owner | `modules/clocks/usecases/test_sweep_obligations_usecase.py::test_should_ring_the_dm_when_todo_cli_1_passed_at_d049ace_and_the_dm_recorded_no_outcome` — owner `lab-1-validator`, not `delivery-manager` |
| Sleep deadline | `clock.now() - row.opened_at` instead of `awake_since` in `_overdue` | `shared/domain/rules/test_obligations.py::test_should_not_count_sleep_toward_a_deadline` — one `rering` action instead of `()` |

## Open questions

None.

## Deferred items

None closed. The two nearby entries in `deferred-work.md` (the build-result turn-end marker and the
`[timeouts]` template gap) stay open.

## Hygiene

- The two pre-existing dirty submodule pointers under `tests/uat/run/2026-11-10-01/` are untouched.
- No `__pycache__` or `.pyc` file is committed.
- No merge, no push, no `Co-Authored-By` trailer.
