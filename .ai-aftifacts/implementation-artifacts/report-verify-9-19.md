# Verifier report — Story 9.19: Every turn ends with an outcome

Branch `feat/epic-9-reliability`. Base `216de3ea`; code `4bc27640`; docs head `ee46e3b5`. Gates run at
`ee46e3b5`. Verdict: **PASS**.

No product code, design file or test case was edited. One exported copy was made for the mutants and removed.

## Gates (repo root, in order)

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1176 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6906 passed in 398.78s` (baseline 6845, +61) |
| 4 | `node --test "installer/**/test_*.mjs"` | tests 37, pass 37, fail 0, cancelled 0 |

Focused re-run of the 11 AC-carrying test files: `219 passed`. Story 9.20's clocks tests (the sweep that
now shares `read_obligation_logs`): `119 passed`, `test_sweep_obligations_usecase.py` unchanged in both
commits.

## AC test map — 31 named tests, all present and passing

The leader's pack said 23; the spec's and plan's AC map names **31** distinct test functions. Every name was
matched against the tree: none missing, no duplicates inside one file.

| AC | File | Named tests |
| --- | --- | --- |
| 1 | `modules/sessions/usecases/test_check_turn_outcome_usecase.py` | `block_the_dm_turn…`, `allow_the_stop_when_an_outcome_is_newer…`, `allow_without_moving_the_last_stop…`, `name_the_open_items_and_turn_done…`, `refuse_cf207…` |
| 1 | `modules/guarding/usecases/test_report_stop_usecase.py` | `answer_block_with_the_runner_reason…`, `allow_when_the_runner_is_down`, `skip_the_dev_read…`, `read_the_dev_result…` |
| 1 | `shared/transports/rpc/test_rpc_server.py` | `mark_an_outcome…`, `mark_nothing_when_a_read_method_answers`, `mark_nothing_when_the_method_is_refused` |
| 1 | `shared/domain/rules/test_turn_outcome.py` | `hold_every_github_write…` |
| 1 | `shared/files/repositories/test_json_registry_repository.py` | `load_an_old_entry_when_the_turn_fields_are_absent` |
| 2 | `shared/domain/rules/test_user_question.py` | the five named cases |
| 2 | `modules/sessions/usecases/test_check_turn_outcome_usecase.py` | `block_a_user_question…`, `allow_a_user_question…` |
| 3 | `modules/sessions/usecases/test_check_turn_outcome_usecase.py` | `write_turn_ended_unsettled…`, `keep_counting_across_tool_calls…`, `restart_the_count…`, `write_one_unsettled_record…` |
| 4 | `modules/sessions/usecases/test_end_turn_usecase.py` | `write_turn_ended_none_with_the_reason…`, `return_the_first_record…` |
| 4 | `modules/sessions/usecases/test_check_turn_outcome_usecase.py` | `allow_the_stop_when_turn_done_was_the_outcome` |
| 4 | `shared/files/repositories/test_turn_end_skill.py` | `hold_the_turn_end_paragraph…` (7 Roles) |
| 5 | `shared/api/impl/test_claude_cli_process_api.py` | `disallow_ask_user_question…` |
| 5 | `shared/domain/types/test_smoke_launch.py` | `disallow_ask_user_question…` |
| 5 | `modules/guarding/usecases/test_check_tool_use_usecase.py` | `deny_cf208…` (kept) |

Each test asserts the behaviour, not a proxy: the DM test asserts the block decision, the item id in the
reason, `celestia turn done`, `--reason`, a Role command, no Review Lead name, `len(reason) <= 2000`, and
`turn_blocks == 1` with `last_stop_at` unchanged.

## Spot checks

- **The 02:41:02 DM block.** `test_check_turn_outcome_usecase.py:23-31,90-113` uses `NOW = 2026-12-06
  02:41:02Z`, the exact `"I'm waiting on the Review Lead's \`verdict\`…"` text, an unacked `inbox.item` from
  `lab-1-validator` at 02:40:45, `last_outcome_at` 02:34 older than `last_stop_at` 02:39. The block reads
  `This turn recorded no outcome.` and names `item:<id>`.
- **The 8-block unsettled write.** `check_turn_outcome_usecase.py:86-92,121-144`: at `turn_blocks + 1 == 8`
  the stop is allowed, `last_stop_at = now`, `turn_blocks = 0`, and one `turn.ended` is appended to
  `agents/<agent>/turns.jsonl` with `agent: runner`, `next: unsettled`, `blocks: 8`, a 600-cut reason and
  `runner:turn:unsettled:<agent>:<session>:<n>`. Replay test asserts exactly one record.
- **The question block.** `user_question.py:24-50` drops fenced blocks and `>` lines, reads the last
  paragraph, matches nine casefolded phrases, then a trailing `?`. The reason is the spec's verbatim text.
- **`celestia turn done`.** `end_turn_usecase.py` appends `turn.ended` `next: none`, `agent_id`,
  `session_id`, the Agent's `request_id` and `reason`; test asserts the exact field dict. `agent.turn.done`
  is in `OUTCOME_METHODS`, so the transport marks the outcome (`rpc_server.py:183-194`) and the next check
  allows.
- **The launch flag.** `claude_cli_process_api.py:93-95` and `smoke_launch.py:37-39` hold
  `--strict-mcp-config`, `--disallowedTools`, `AskUserQuestion` in that order; both tests assert the pair.
  `CF208` intact at `check_tool_use_usecase.py:25,56-58`; its test kept.
- **Stop timeout and call order.** All 7 `runtime/settings/*.json` have `"timeout": 10` on
  `celestia-hook stop`; `test_render_settings.py:300` expects 10. `report_stop_usecase.py:26-47` calls
  `hook.turn-check` first for every Role, returns the block without the Dev read, then calls `hook.stop`
  only for a Dev; `test_should_read_the_dev_result_when_the_turn_is_allowed` asserts the two calls in order.
- **Registry.** `json_registry_repository.py` reads `_moment_or_none`/`_integer_or_zero` and writes each key
  only when set; old entries load (`test_should_load_an_old_entry…`).
- **Role skills.** All 7 hold `## End every turn with an outcome` exactly once before `## Commands`;
  `tools/render_agent_commands.py --check` exits 0 with no drift, so the renderer keeps the paragraph.
- **The real store.** A throwaway `JsonlRecordRepository` with the shipped `02-factory-records` schemas
  appended and read back both shapes: `turn.ended next:none` and `turn.ended next:unsettled blocks:8`
  (reason 47 chars). No schema refusal.
- **Shared reader.** `obligation_logs.py:24-46` loads `inbox`/`turns`/`run-state`/`holdouts`/`pushes`/
  `escalations`/`obligations`, and the four outcome logs only when an acked item may still need one. The
  sweep's 9.20 tests pass untouched.

## Mutants (exported copy, then removed)

| Mutant | Named test | Result |
| --- | --- | --- |
| drop `and entry.last_outcome_at > since` | `test_should_block_the_dm_turn…` | RED (1 failed) |
| drop `or method not in OUTCOME_METHODS` in `_report_outcome` | `test_should_mark_nothing_when_a_read_method_answers` | RED (1 failed) |
| keep fenced lines in `_last_paragraph` | `test_should_find_nothing_when_the_question_mark_is_inside_a_code_fence` | RED (1 failed) |

## Design drift (known, recorded, not edited)

`git diff 216de3ea ee46e3b5 -- designs .ai-aftifacts/planning-artifacts/architecture` is empty; the working
tree is also clean there. At `ee46e3b5`:

- **G1 not applied.** `registry-sessions.schema.json` still ends the entry with `"additionalProperties":
  false` and lists no `last_stop_at`, `last_outcome_at`, `turn_blocks`; `registry-sessions.jsonc:18` still
  stops at `holdout_read`. This is the recorded drift, not an accidental edit: it is written in
  `sprint-change-proposal-2026-12-07-9-19-registry-turn-fields.md` (status "Proposed — not applied") and in
  `report-builder-9-19.md:145-146` (G1/G2 await the User).
- **G2 not applied.** `01-claim-and-build.puml:96` still reads `Stop hook → hook.stop` and `:100` still says
  the "2 s budget".
- **No other design diff.** No record schema, API file, or settings template in `designs/` changed.

## UAT readiness

Case: `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md`; plan row `tests/uat/test-plan.md:647`
(NOT RUN). Not run here; the leader dispatches a fresh UAT Runner.

- **Court and fixture needed:** `factory-lab` up (`tart-box start`), the court started from the GUI session
  (App key and keychain), Factory source at `$PROJECT_ROOT`, scratch product at `$PRODUCT_ROOT`, Factory home
  at `$FACTORY_HOME`, a run folder with `evidence/`, and a runtime that holds 9.19 (the case's precondition
  greps `hook.turn-check`). Five scenarios: DM block, RL plain-text question, OD eight blocks, Architect
  `turn done`, and every launch argv.
- **Implicit seeding:** scenario 1's Given (one unacked `SendMessage` from the App Validator to the DM saying a
  Story passed) is not created by the case. A real validation pass, or a session that writes that message,
  must come first. Scenario 3 needs the model to obey "never call a tool" for the turn; the case allows one
  retry.
- **Harness gate:** YES. Pass conditions read the Agent transcript (`FACTORY_HOME/claude/projects/...`), the
  registry, `turns.jsonl`, `escalations.jsonl` and process argv; pane captures are evidence only. No block
  rests on the product's own report.
- **Ready:** the case file, the test-plan row, `wait_until.sh` and the variables are in place. The only
  readiness gap is the scenario-1 inbox seed, which the Runner must establish from a real turn.

## Unverified by this pass

- The live-court behaviour: the 10 s Stop budget under a real 11-log read, the DM block at the socket, and
  Claude Code's 8-continuation cap on the pinned 2.1.308. These are `TC-9.19-01`'s to prove.
- `tart-box`/VM was not started.
