# Builder fix report — Story 9.20, round 1

Branch: `feat/epic-9-reliability`. Base: `c92b45d7`. Fix commit:
`1ad96b30fcd38276a1fa47cf60d65ac88c88d082`.

Triage: `triage-9-20-r1.md`, R1-1 to R1-30. Reports read: `review-blind-hunter-r1-s9-20.md`,
`review-edge-cases-r1-s9-20.md`, `review-verification-gap-r1-s9-20.md`, `report-verify-9-20.md`.

UAT is not run. The verifier owns `TC-9.20-01`.

## Per-row state

| Row | State | Test or mutant | Files |
| --- | --- | --- | --- |
| R1-1 | Fixed | `test_obligations.py::test_should_open_no_row_for_a_runner_reminder_item`; `test_sweep_obligations_usecase.py::test_should_ring_an_unacked_item_only_rering_cap_times` | `obligations.py` |
| R1-2 | Fixed | `test_run_health_digest_usecase.py::test_should_keep_the_health_item_request_id_within_128_characters_for_a_long_obligation_key`; mutant red | `health_digest.py`, `sweep_obligations_usecase.py` |
| R1-3 | Fixed | `test_sweep_obligations_usecase.py::test_should_retry_the_escalation_when_the_first_open_fails` | `sweep_obligations_usecase.py` |
| R1-4 | Fixed | `test_obligations.py::test_should_ring_the_cap_then_health_then_escalate_a_stale_row`; mutant red | `obligations.py`, `sweep_obligations_usecase.py` |
| R1-5 | Fixed | `test_push_own_branch_usecase.py::test_should_record_the_pushed_branch_head_when_head_is_another_ref` | `push_own_branch_usecase.py` |
| R1-6 | Fixed | `test_push_own_branch_usecase.py::test_should_report_the_push_as_done_when_the_record_write_fails`; `...test_should_say_the_push_succeeded_when_the_store_refuses_the_record` | `push_own_branch_usecase.py` |
| R1-7 | Fixed | Replay test now removes the marker, advances one loop and asserts one item and one record; mutant removes `find_by_request_id` | `test_sweep_obligations_usecase.py` |
| R1-8 | Fixed | Rule twin asserts the row open before the settle and gone after; sweep test seeds one ring then the `reviewing` move and asserts one record | `test_obligations.py`, `test_sweep_obligations_usecase.py` |
| R1-9 | Fixed | `test_config.py::test_should_load_the_obligation_waits_when_timeouts_omits_them` now loads a real config directory twice | `test_config.py` |
| R1-10 | Fixed | `test_sweep_obligations_usecase.py::test_should_name_the_owner_display_name_in_the_ring_and_the_escalation` | `sweep_obligations_usecase.py` |
| R1-11 | Fixed | `test_obligations.py::test_should_settle_an_item_when_the_turn_record_names_the_owner_in_agent_id` | `obligations.py` |
| R1-12 | Fixed | `test_obligations.py::test_should_open_no_validating_row_when_the_run_names_no_lab` | `obligations.py` |
| R1-13 | Fixed | `test_obligations.py::test_should_carry_the_settling_records_of_each_row_kind` | `obligation.py`, `obligations.py`, `sweep_obligations_usecase.py` |
| R1-14 | Fixed | Covered by the R1-15 missing-state test warning | `obligations.py` |
| R1-15 | Fixed | `test_obligations.py::test_should_open_no_building_row_when_the_story_moved_past_building`; `...test_should_open_a_building_row_owned_by_the_push_agent_when_the_state_log_is_missing` | `obligations.py` |
| R1-16 | Fixed | Catalog source and `render_records.py`; `branch.pushed.md` now names the caller's bound id | `_catalog.json`, `branch.pushed.md`, `README.md` |
| R1-17 | Fixed | `test_run_health_digest_usecase.py::test_should_write_the_dm_item_when_the_operations_director_inbox_is_unreadable` | `run_health_digest_usecase.py` |
| R1-18 | Fixed | `test_obligations.py::test_should_settle_an_item_when_the_ack_and_the_outcome_share_a_time` | `obligations.py` |
| R1-19 | Fixed | `test_sweep_obligations_usecase.py::test_should_sweep_a_good_row_when_another_row_has_a_naive_time` | `obligations.py` |
| R1-20 | Fixed | `test_dispatch_story_handler.py::test_should_count_the_refusal_when_the_dispatch_reports_not_dispatched` | `dispatch_story_handler.py` |
| R1-21 | Fixed | `test_archive_stale_health_usecase.py::test_should_keep_an_obligation_problem_when_it_is_older_than_the_ttl` | `archive_stale_health_usecase.py` |
| R1-22 | Fixed | `test_sweep_obligations_usecase.py::test_should_name_the_item_summary_in_the_ring` | `obligation.py`, `obligations.py`, `sweep_obligations_usecase.py` |
| R1-23 | Fixed | `test_obligations.py::test_should_open_no_building_row_when_a_shared_agent_pushes`; mutant red | `test_obligations.py` |
| R1-24 | Fixed | Existing OD routing test now asserts both inboxes; mutant red | `test_run_health_digest_usecase.py` |
| R1-25 | Fixed | AC 4 test has two owned rows and one foreign row | `test_obligations.py` |
| R1-26 | Fixed | `test_sweep_obligations_usecase.py::test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates` | `test_sweep_obligations_usecase.py` |
| R1-27 | Fixed | Restart test asserts the positive ring first, then the cleared case | `test_sweep_obligations_usecase.py` |
| R1-28 | Fixed | `assert first` before the equality compare | `test_obligations.py` |
| R1-29 | Fixed | `test_run_health_digest_usecase.py::test_should_write_no_second_operations_director_item_when_the_previous_one_is_unacked` | `test_run_health_digest_usecase.py` |
| R1-30 | Fixed | Evidence path and `log.md:28` added to the R10 seed docstring | `test_sweep_obligations_usecase.py` |

The leader note calls R1-17 deferred. The row in the triage table is the Operations Director inbox;
that fix is in the table above. The deferred item the triage's "Not fixed" section names is the health
problem for a lost `branch.pushed` append, which is registered below.

## Mutants

Each mutant ran in an exported copy at
`/private/var/folders/.../cf-mutants-9-20-r1`, then the copy was removed. The working tree keeps no
mutant.

| Row | Mutant | Red test |
| --- | --- | --- |
| R1-2 | `request_key` returns the readable id without the 128 check | `test_should_keep_the_health_item_request_id_within_128_characters_for_a_long_obligation_key` — `assert 158 <= 128` |
| R1-4 | Remove the `len(rings) >= cap and health_done` gate | `test_should_ring_the_cap_then_health_then_escalate_a_stale_row` — first action list gains `('escalation', 0)` |
| R1-23 | Fall back to the run's Story id for a push without `story_id` | `test_should_open_no_building_row_when_a_shared_agent_pushes` — a building row opens |
| R1-24 | `delivered = list(problems)` routes the DM-owned problem to the DM too | `test_should_send_a_health_item_to_the_operations_director_for_an_obligation_problem` — the DM summary contains the obligation key |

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
6823 passed in 397.24s (0:06:37)
```

4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
pass 37
fail 0
```

## Design renders and checks

From `designs/`:

```text
python3 tools/render_records.py
rendered 44

uv run --no-project tools/render_record_catalog.py
rendered 25 record names into runtime/celestia/shared/domain/rules/record_catalog.py

python3 tools/render_api.py
rendered 49 methods (34 agent commands)
```

The `branch.pushed.schema.json` and its shipped copy stayed byte-identical.

`validate_json.py 02-factory-records .`:

```text
ok branch.pushed.examples.json 1
FAIL obligation.overdue.examples.json[0] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL obligation.overdue.examples.json[0] []: Unevaluated properties are not allowed ('action', 'attempt', 'deadline', 'obligation', 'opened_by', 'owner', 'story_id' were unexpected)
FAIL turn.ended.examples.json[0] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL turn.ended.examples.json[0] []: Unevaluated properties are not allowed ('agent_id', 'next', 'reason', 'session_id' were unexpected)
FAIL turn.ended.examples.json[1] []: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)
FAIL turn.ended.examples.json[1] []: Unevaluated properties are not allowed ('agent_id', 'blocks', 'next', 'reason', 'session_id' were unexpected)
BAD 6
```

The six failures are the pre-existing ones; `branch.pushed` passes.

`check_records_negative.py`:

```text
negative cases 492, wrongly accepted 0
```

## Deferred entries

Added to `.ai-aftifacts/implementation-artifacts/deferred-work.md`:

1. A lost `branch.pushed` append after a successful push has no health problem. Blocker: a new
   `push-record-lost` health check is a design contract and needs the User's approval. Unblock: a
   correct-course after Story 9.20.
2. `validate_json.py` reports six failures on `obligation.overdue` and `turn.ended` examples; the same
   six reproduce at base `42232b30`. Blocker: a design decision on payload versus full-record examples.
   Unblock: apply that decision to the tool or the examples.

## Files

Design and generated output: `02-factory-records/_catalog.json`, `branch.pushed.md`,
`02-factory-records/README.md`.

Product: `shared/domain/entities/obligation.py`, `shared/domain/rules/obligations.py`,
`shared/domain/rules/health_digest.py`, `modules/clocks/usecases/sweep_obligations_usecase.py`,
`modules/clocks/usecases/run_health_digest_usecase.py`,
`modules/clocks/usecases/archive_stale_health_usecase.py`,
`modules/github_writes/usecases/push_own_branch_usecase.py`,
`modules/delivery/commands/handlers/dispatch_story_handler.py`.

Tests: `shared/domain/rules/test_obligations.py`, `shared/domain/entities/test_config.py`,
`modules/clocks/usecases/test_sweep_obligations_usecase.py`,
`modules/clocks/usecases/test_run_health_digest_usecase.py`,
`modules/clocks/usecases/test_archive_stale_health_usecase.py`,
`modules/github_writes/usecases/test_push_own_branch_usecase.py`,
`modules/delivery/commands/handlers/test_dispatch_story_handler.py`.

Docs: `deferred-work.md`, `spec-9-20` `## Verification`, this report.

## Hygiene

- `tests/uat/testcases/TC-9.20-01-*.md` was not touched. It shows a worktree change from the verifier's
  parallel patch and is not committed here.
- The pre-existing dirty submodule pointers under `tests/uat/run/2026-11-10-01/` are untouched.
- No merge, push or `Co-Authored-By` trailer.
