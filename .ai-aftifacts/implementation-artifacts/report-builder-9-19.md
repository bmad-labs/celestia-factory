# Builder report — Story 9.19: Every turn ends with an outcome

Status: built, code only. The review phase and the UAT run are the leader's.

Plan: `plan-9-19.md` (T1–T39). Spec: `spec-9-19-every-turn-ends-with-an-outcome.md`.

## Commits

- Code commit: `4bc27640701ac085666c7d4038f937c238cd054c` (`feat(9-19): end every turn with an outcome`).
- Docs commit (this report, the spec's Verification, `deferred-work.md`): the branch head after it.

Branch: `feat/epic-9-reliability`. No merge, no push, no `Co-Authored-By`.

## Files

New:

- `runtime/celestia/shared/domain/rules/turn_outcome.py` — `OUTCOME_METHODS`, `outcome_commands`,
  `escalation_opened_since`, `no_outcome_reason`, `question_reason`, `unsettled_reason`, the limits and the two
  headlines.
- `runtime/celestia/shared/domain/rules/test_turn_outcome.py`.
- `runtime/celestia/shared/domain/rules/user_question.py` — `asks_the_user`.
- `runtime/celestia/shared/domain/rules/test_user_question.py`.
- `runtime/celestia/shared/files/repositories/obligation_logs.py` — `read_obligation_logs`, one reader for the
  sweep and the turn check (D-19-1).
- `runtime/celestia/modules/sessions/models/requests/check_turn_outcome_request.py`.
- `runtime/celestia/modules/sessions/models/requests/end_turn_request.py`.
- `runtime/celestia/modules/sessions/models/responses/turn_check_response.py`.
- `runtime/celestia/modules/sessions/models/responses/record_response.py`.
- `runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py`.
- `runtime/celestia/modules/sessions/usecases/end_turn_usecase.py`.
- `runtime/celestia/modules/sessions/usecases/note_turn_outcome_usecase.py`.
- `runtime/celestia/modules/sessions/usecases/test_check_turn_outcome_usecase.py`.
- `runtime/celestia/modules/sessions/usecases/test_end_turn_usecase.py`.
- `runtime/celestia/modules/sessions/usecases/test_note_turn_outcome_usecase.py`.
- `runtime/celestia/shared/domain/types/test_smoke_launch.py`.
- `runtime/celestia/shared/files/repositories/test_turn_end_skill.py`.

Changed:

- `runtime/celestia/shared/domain/entities/session.py` — `last_stop_at`, `last_outcome_at`, `turn_blocks`.
- `runtime/celestia/shared/files/repositories/json_registry_repository.py` — read and write each turn key only
  when set; `_moment_or_none`, `_integer_or_zero`.
- `runtime/celestia/shared/files/repositories/test_json_registry_repository.py`.
- `runtime/celestia/modules/sessions/usecases/register_session_start_usecase.py` — a `/clear` rebind resets
  `turn_blocks`; a `compact` does not.
- `runtime/celestia/modules/sessions/usecases/test_register_session_start_usecase.py`.
- `runtime/celestia/modules/sessions/sessions_controller.py` — `hook_turn_check`, `turn_done`, `note_outcome`;
  three keyword-only use cases.
- `runtime/celestia/modules/sessions/sessions_module.py` — `hook.turn-check` and `agent.turn.done`.
- `runtime/celestia/modules/sessions/test_sessions_module.py`.
- `runtime/celestia/shared/transports/rpc/rpc_server.py` — `on_outcome` callback after a `Status.OK` answer.
- `runtime/celestia/shared/transports/rpc/test_rpc_server.py`.
- `runtime/celestia/apps/runner_app.py` — builds the three use cases, passes `on_outcome`.
- `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py` — uses `read_obligation_logs`; the
  moved path constants and helpers are gone.
- `runtime/celestia/modules/guarding/models/requests/report_stop_request.py` — the three hook fields and
  `turn_check_params`.
- `runtime/celestia/modules/guarding/models/responses/hook_decision_response.py` — `blocked`.
- `runtime/celestia/modules/guarding/usecases/report_stop_usecase.py` — `hook.turn-check` for every Role, then
  the Dev `hook.stop`.
- `runtime/celestia/modules/guarding/usecases/test_report_stop_usecase.py`.
- `runtime/settings/*.json` (7) — `Stop` timeout 5 → 10.
- `runtime/celestia/shared/domain/rules/test_render_settings.py`.
- `runtime/celestia/shared/api/impl/claude_cli_process_api.py` — `--disallowedTools AskUserQuestion`.
- `runtime/celestia/shared/api/impl/test_claude_cli_process_api.py`.
- `runtime/celestia/shared/domain/types/smoke_launch.py` and the new `test_smoke_launch.py`.
- `runtime/celestia/apps/test_hook_app.py` — the stub runner serves a method map; the Dev stop expects the two
  calls.
- `runtime/celestia/apps/test_runner_app.py`,
  `runtime/celestia/modules/sessions/commands/handlers/test_launch_session_handler.py`,
  `runtime/celestia/shared/api/impl/test_claude_smoke_process_api.py` — the exact argv gains the two entries.
- `skills/factory-*/SKILL.md` (7) — `## End every turn with an outcome` before `## Commands`.
- `.ai-aftifacts/implementation-artifacts/deferred-work.md` — the `hooks.md:35` entry is closed.

No design edit. G1 and G2 are still open for the User; the code does not depend on them.

## Per-AC tests

| AC | Tests |
| --- | --- |
| 1 | `test_check_turn_outcome_usecase.py`: `block_the_dm_turn…`, `allow_the_stop_when_an_outcome_is_newer…`, `allow_without_moving_the_last_stop…`, `name_the_open_items_and_turn_done…`, `refuse_cf207…`; `test_report_stop_usecase.py`: `answer_block_with_the_runner_reason…`, `allow_when_the_runner_is_down`, `skip_the_dev_read…`, `read_the_dev_result…`, `read_the_build_result_for_no_other_role…`; `test_rpc_server.py`: `mark_an_outcome…`, `mark_nothing_when_a_read_method_answers`, `mark_nothing_when_the_method_is_refused`; `test_turn_outcome.py`: `hold_every_github_write…`; `test_json_registry_repository.py`: `load_an_old_entry_when_the_turn_fields_are_absent` |
| 2 | `test_user_question.py`: the five named cases plus the nine-phrase table; `test_check_turn_outcome_usecase.py`: `block_a_user_question…`, `allow_a_user_question_when_the_session_opened_an_escalation…` |
| 3 | `test_check_turn_outcome_usecase.py`: `write_turn_ended_unsettled…`, `keep_counting_across_tool_calls…`, `restart_the_count_when_an_outcome_is_marked`, `write_one_unsettled_record_when_the_eighth_check_is_replayed` |
| 4 | `test_end_turn_usecase.py`: `write_turn_ended_none…`, `return_the_first_record…`; `test_check_turn_outcome_usecase.py`: `allow_the_stop_when_turn_done_was_the_outcome`; `test_turn_end_skill.py`: `hold_the_turn_end_paragraph…` (7 Roles); the two drift tests |
| 5 | `test_claude_cli_process_api.py`: `disallow_ask_user_question…`; `test_smoke_launch.py`: the same; `test_check_tool_use_usecase.py` keeps its `CF208` test |

Supporting tests: `test_turn_outcome.py` (role order, five-row cap, 2000 cut, unsettled one line, 600 cut,
escalation window); `test_json_registry_repository.py` (write/read, keys absent);
`test_register_session_start_usecase.py` (`/clear` reset); `test_note_turn_outcome_usecase.py`; the sessions
module methods, the two controller calls and the callback.

## Gates

From the repository root, in order:

1. `ruff format --check` — `1176 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `6906 passed` (baseline 6845, +61).
4. `node --test "installer/**/test_*.mjs"` — tests 37, pass 37, fail 0.

Extra checks:

- `test_agent_command_catalog.py` and `test_record_catalog.py` — `2 passed`.
- `validate_json.py 02-factory-records .` — `BAD 0`.
- `check_records_negative.py` — `negative cases 492, wrongly accepted 0`.
- `check_api.py` — `methods 49, negative cases 291, problems 0`.
- **The real store accepts both records.** `JsonlRecordRepository.append` with the shipped schemas wrote a
  `turn.ended` `next: none` and a `turn.ended` `next: unsettled` (`blocks: 8`, a 600-limit reason) and read
  both back. A fixture-driven test would not have caught a schema refusal; this run did the check the way
  Story 9.20's `obligation-overdue` failure was found.

## Mutants

Run in an exported copy under the system temp folder, then removed. Each mutant killed at least one test.

| Mutant | Killed by |
| --- | --- |
| `has_outcome = entry.last_outcome_at is not None` (drop the `> since` comparison) | 5 failures, including `block_the_dm_turn…` |
| drop `method not in OUTCOME_METHODS` in `_report_outcome` | `mark_nothing_when_a_read_method_answers` |
| never drop fenced blocks in `_last_paragraph` | `find_nothing_when_the_question_mark_is_inside_a_code_fence` |
| `escalation_opened_since` answers `False` | `allow_a_user_question_when_the_session_opened_an_escalation…` |

## Deviations

- **Task checkboxes.** Neither the spec nor the plan carries `[ ]` boxes; the plan is a T1–T39 table. Every
  task is done. The spec's `## Verification` records the build instead.
- **`SessionsController`'s three use cases are keyword-only** (`check_turn=`, `end_turn=`, `note_outcome=`).
  This keeps the nine positional callers valid and still fails loudly when the runner forgets one.
- **`TURN_BLOCK_LIMIT = 8` lives in the use case**, not in `timings.py`; the plan names no constant file and
  only one module reads it.
- **The two headlines are exported constants** (`NO_OUTCOME_HEADLINE`, `QUESTION_HEADLINE`) so the eighth
  block's reason reuses the block's own first sentence instead of a second copy.
- **`stub_runner` in `test_hook_app.py` now answers by method** and serves more than one call; the Stop hook
  makes two.
- **`_background_count` accepts a list or a count** in both request models: Claude Code sends the list, and
  `_api.json` calls the field an integer.

## Open questions for the leader

- **UAT T39 is NOT RUN.** The builder ran no VM case; `TC-9.19-01` and its fixtures are untouched, and the
  run folder is the verifier's.
- **The 02:41:02 DM block at the real socket.** The unit test replays the turn; the five-scenario UAT is
  what proves the read cost fits the 10 s Stop budget on `factory-lab`.
- G1 (registry schema) and G2 (sequence diagram) still await the User; `sessions.json` now writes
  `last_stop_at`, `last_outcome_at` and `turn_blocks`, which the design schema closes.
