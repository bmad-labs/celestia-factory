# Builder fix report — Story 9.20, round 2

Branch: `feat/epic-9-reliability`. Base: `fa2b561f` (docs head `e1ea50a4`). Fix commit:
`7eba93697ce603c9d370b952f19111e65b0e4d28`.

Triage: `triage-9-20-r2.md`, R2-1 to R2-18. Reports read: `review-blind-hunter-r2-s9-20.md`,
`review-edge-cases-r2-s9-20.md`, `review-verification-gap-r2-s9-20.md`.

UAT is not run. The verifier owns `TC-9.20-01`.

## Per-row state

| Row | State | Test or evidence | Files |
| --- | --- | --- | --- |
| R2-1 | Fixed | `test_push_own_branch_usecase.py::test_should_record_the_head_commit_when_head_differs_from_the_branch_ref`; mutant red | `push_own_branch_usecase.py` |
| R2-2 | Fixed | `test_obligations.py::test_should_open_a_row_for_a_runner_help_escalation_notice`; mutant red | `obligations.py` |
| R2-3 | Fixed | `test_sweep_obligations_usecase.py::test_should_ask_the_escalation_question_in_plain_english_for_a_building_row`; `..._for_an_item_row` | `sweep_obligations_usecase.py` |
| R2-4 | Fixed | `test_obligations.py::test_should_open_no_building_row_when_the_state_log_is_missing`; `..._holds_a_result_but_no_move`; mutant red | `obligations.py` |
| R2-5 | Fixed | `StrictClock` makes the naive test fail without the coercion; the `_moment` why comment is added | `obligations.py`, `test_sweep_obligations_usecase.py` |
| R2-6 | Fixed | `test_health_digest.py::test_should_keep_the_request_key_within_128_characters_for_a_long_suffix` | `health_digest.py`, `test_health_digest.py` |
| R2-7 | Fixed | `test_run_health_digest_usecase.py::test_should_skip_the_operations_director_item_on_a_read_fault_and_resume_it` | `run_health_digest_usecase.py` |
| R2-8 | Fixed | `test_sweep_obligations_usecase.py::test_should_keep_the_owner_and_the_action_in_a_ring_with_a_long_summary` | `sweep_obligations_usecase.py` |
| R2-9 | Fixed | `Obligation.ref` and its assignment removed; the ring uses `summary` | `obligation.py`, `obligations.py` |
| R2-10 | Fixed | `test_sweep_obligations_usecase.py::test_should_read_the_registry_once_when_actions_use_display_names` | `sweep_obligations_usecase.py` |
| R2-11 | Fixed | `test_sweep_obligations_usecase.py::test_should_write_nothing_twice_when_the_loop_replays`; mutant red | `test_sweep_obligations_usecase.py` |
| R2-12 | Fixed | `test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates` asserts `deadline == "2026-12-06T02:51:00Z"` | `test_sweep_obligations_usecase.py` |
| R2-13 | Fixed | The retry test asserts `commands[0].request_id == commands[1].request_id` | `test_sweep_obligations_usecase.py` |
| R2-14 | Fixed | Folded into R2-5: the `_moment` comment explains the UTC coercion | `obligations.py` |
| R2-15 | No change | The shared-agent building test stays; it proves the `story_id` filter | `test_obligations.py` (unchanged) |
| R2-16 | Deferred | Added to `deferred-work.md`; see below | `deferred-work.md` |
| R2-17 | Accepted | A `done` spec on a `claimed` run is a stale run only the DM can reconcile; the third refusal rings the DM, which is the signal | — |
| R2-18 | Accepted | Same-millisecond ack and outcome means the owner acted in the same instant; settling is the safe reading | — |

## Accepted reasons

- **R2-17.** A `done` spec answers `dispatched=False`, and the handler counts it as a refusal. The Story is
  `claimed` but its spec is already `done`, so no dispatch can clear it. The DM is the only Agent that can
  reconcile it, and the third refusal rings the DM. That signal is the correct outcome; treating it as a
  success would hide the stale run.
- **R2-18.** An ack and its outcome in the same millisecond mean the owner acted in the same instant. The
  `>=` comparison settles the row; comparing log position would add an ordering rule for no user-visible
  gain and risks leaving a settled item open.

## Mutants

Each mutant ran in an exported copy at
`/private/var/folders/.../cf-mutants-9-20-r2`, then the copy was removed.

| Row | Mutant | Red test |
| --- | --- | --- |
| R2-1 | Read `refs/heads/<branch>` again | `test_should_record_the_head_commit_when_head_differs_from_the_branch_ref` — got `c9`, expected `other` |
| R2-2 | Restore the broad runner `notice`/`health` skip | `test_should_open_a_row_for_a_runner_help_escalation_notice` — zero rows |
| R2-4 | Open a fallback row when the state log holds no move | `test_should_open_no_building_row_when_the_state_log_holds_a_result_but_no_move` — a building row opened |
| R2-11 | Remove the `find_by_request_id` guard before the item append | `test_should_write_nothing_twice_when_the_loop_replays` — no ring record; the duplicate append is refused `CF104` |

## Gates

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
6831 passed in 395.54s (0:06:35)
```

4. `node --test "installer/**/test_*.mjs"`

```text
tests 37
pass 37
fail 0
```

## Design renders and checks

```text
python3 tools/render_records.py
rendered 44

uv run --no-project tools/render_record_catalog.py
rendered 25 record names into runtime/celestia/shared/domain/rules/record_catalog.py

python3 tools/render_api.py
rendered 49 methods (34 agent commands)
```

`validate_json.py 02-factory-records .` keeps the same six pre-existing failures; `branch.pushed` passes.
`check_records_negative.py` reports `negative cases 492, wrongly accepted 0`.

## Deferred entry

Added to `.ai-aftifacts/implementation-artifacts/deferred-work.md`:

- The health TTL skips every `runner:obligation:` problem, so an obligation problem whose sweep stops
  running neither archives nor routes; `recorded_problems` excludes the key and the digest never names it.
  Blocker: the lifetime of an obligation problem needs a design decision (keep forever, a longer TTL, or a
  sweep-liveness log). Unblock: a correct-course that states the lifetime and the liveness rule.

## Files

Product: `shared/domain/entities/obligation.py`, `shared/domain/rules/obligations.py`,
`shared/domain/rules/health_digest.py`, `modules/clocks/usecases/sweep_obligations_usecase.py`,
`modules/clocks/usecases/run_health_digest_usecase.py`,
`modules/github_writes/usecases/push_own_branch_usecase.py`.

Tests: `shared/domain/rules/test_obligations.py`, `shared/domain/rules/test_health_digest.py`,
`modules/clocks/usecases/test_sweep_obligations_usecase.py`,
`modules/clocks/usecases/test_run_health_digest_usecase.py`,
`modules/github_writes/usecases/test_push_own_branch_usecase.py`.

Docs: `deferred-work.md`, `spec-9-20` `## Verification`, this report.

## Hygiene

- `tests/uat/testcases/TC-9.20-01-*.md` was not touched; it shows the verifier's parallel patch and is
  not committed here.
- `report-verify-9-20.md` shows the verifier's parallel update and is not committed here.
- The pre-existing dirty submodule pointers under `tests/uat/run/2026-11-10-01/` are untouched.
- No merge, push or `Co-Authored-By` trailer.
