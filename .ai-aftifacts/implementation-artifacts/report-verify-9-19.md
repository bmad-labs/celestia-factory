# Verifier report — Story 9.19: Every turn ends with an outcome (fix round 1)

Branch `feat/epic-9-reliability`. Base `216de3ea`; round-0 code `4bc27640`; fix code `74e0235e`; docs head
`0e4234ad`. Gates and checks run at `0e4234ad`. Verdict: **PASS**.

No product code, design file or test case was edited. One exported copy was made for the mutants and removed.

## Gates (repo root, in order)

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1176 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6924 passed in 411.63s` (round-0 6906, +18) |
| 4 | `node --test "installer/**/test_*.mjs"` | tests 37, pass 37, fail 0, cancelled 0 |

Story 9.20's clocks tests, the sweep that shares `read_obligation_logs`: `119 passed`;
`test_sweep_obligations_usecase.py` is unchanged in both rounds.

## Round-1 rows R1-19-1 … R1-19-19

| Row | Fix | Test that asserts it |
| --- | --- | --- |
| 1 | `no_outcome_reason` composes the closing clause first, then budgets the rows; `_rows_block` cuts a summary or drops a row with `and N more`, `MIN_ROW_WIDTH = 24`. | `test_should_stay_within_the_schema_limit…` (5 rows, 300-char summaries) asserts `celestia turn done`, `--reason`, `Decide the next step`, `len <= 2000`; `test_should_keep_every_row_key…` asserts every key stays and the 300-char summary is cut. Replay: `len 1852`, closing present, no summary survives whole. |
| 2 | The 02:41:02 fixture holds the real `run.state-changed` claim at 02:40:48 and a synthetic 02:40:50 stop boundary (commented), `last_outcome_at = claim`; `STATE` names the real run log. | `test_should_block_the_dm_turn…` asserts the block, the item, `celestia turn done` and `turn_blocks == 1` at the boundary. |
| 3 | Both request models keep `message[-MESSAGE_LIMIT:]` (last 20000). | `test_should_block_the_question_at_the_tail…` uses 26000 chars + tail question, asserts `len == 20000` and the question block; the stop model asserts `endswith(question)`. |
| 4 | `question_reason(role)` and `may_escalate(role)`: `escalation open` only for DM, Review Lead, Operations Director; the other four get the SendMessage sentence. The use case passes `entry.role`. | `test_should_name_the_escalation_for_a_role_that_may_open_one`, `test_should_leave_the_escalation_out_for_a_role_that_may_not_open_one`, `test_should_hold_the_escalation_for_the_three_roles…`, and the use-case question test compares to `question_reason(Role.DELIVERY_MANAGER)`. |
| 5 | The allow path returns before any record read; `_escalated` reads only `escalations.jsonl`; `_rows` runs only on a block (and again at the eighth block). | `test_should_read_no_log_when_the_outcome_allows_the_stop` (a `ReadingRecords` spy) asserts `reads == 0`. |
| 6 | The transport marks `agent.turn.done`; the spec-named test now runs `EndTurnUseCase` + `NoteTurnOutcomeUseCase` before the check. | `test_should_allow_the_stop_when_turn_done_was_the_outcome`; socket-level `test_should_allow_the_turn_when_turn_done_was_the_outcome` in `test_runner_app.py`. |
| 7 | `_moment` writes `last_stop_at`/`last_outcome_at` with `timespec="milliseconds"`; `_date` keeps seconds. | Registry test pins `…00.123Z` / `…00.987Z`; `test_should_allow_when_the_outcome_is_later_in_the_same_second` and `test_should_block_a_question_when_the_escalation_opened_before_the_stop` run a real `JsonRegistryRepository`. |
| 8 | `_is_prose` drops thematic breaks, footnote definitions, pipe tables and headings before the last paragraph. | `test_should_find_a_question_when_a_horizontal_rule_follows_it`, `…footnote_definition_follows_it`, `…a_table_follows_it`. |
| 9 | `runner_app.py` still passes `on_outcome`; the socket test pins the wiring. | `test_should_allow_the_turn_when_turn_done_was_the_outcome` asserts `target.server._on_outcome.__func__ is SessionsController.note_outcome` and `check["data"] == {}`. |
| 10 | The set is pinned whole. | `test_should_hold_every_github_write…` asserts `outcomes == EXPECTED_OUTCOMES` (21) and `NOT_OUTCOMES` (14 reads, notes, housekeeping, `final-save`, `worktree.list`) is disjoint. |
| 11 | The nine phrases are a literal test tuple. | `PHRASES` in `test_user_question.py` is literal; `test_should_find_a_question_when_the_paragraph_holds_a_handoff_phrase` is parametrized over all nine. |
| 12 | `blocks: 8` and the one-record replay are asserted; a new test starts with an earlier row. | `test_should_write_turn_ended_unsettled…` asserts `blocks == 8`; `test_should_write_one_unsettled_record…`; `test_should_count_the_next_unsettled_number…` asserts `:2`. |
| 13 | A foreign owned row must not reach the reason. | `test_should_name_the_open_items_and_turn_done…` adds a PO-owned inbox row and asserts its `item:<id>` is absent. |
| 14 | `startup` and `resume` reset `turn_blocks`, `last_stop_at`, `last_outcome_at`; `/clear` rebind does the same; `compact` keeps them. | `test_should_clear_the_turn_blocks…` (`clear`), `test_should_reset_the_turn_state_when_a_resumed_session…` (`resume`; `startup` shares `RESET_SOURCES`), `test_should_keep_the_turn_state_when_a_compaction…`. |
| 15 | The skill paragraph lists every outcome class. | `test_should_hold_the_turn_end_paragraph…` asserts all 13 classes, the `turn done` clause and the two warnings, in all 7 Roles. |
| 16 | One registry snapshot: `sessions = tuple(self._registry.sessions())` feeds `_entry` and `_rows`. | Code inspection; the row asked for the fix, not a test. No second `sessions()` call remains. |
| 17 | The hook app sends a shared-Role Stop to `hook.turn-check` with the four fields. | `test_should_check_the_turn_with_the_four_fields_when_a_shared_agents_pane_stops` asserts one call and the exact params (`background_tasks: 1`). |
| 18 | `_moment_or_none` logs one warning for a non-string or unparseable value, then keeps the `started_at` fallback. | `test_should_warn_and_fall_back_when_a_turn_moment_does_not_parse` (`caplog`: "did not parse", `last_stop_at is None`). |
| 19 | The spec's fail-open order is kept: a turn-check fault allows and the Dev read waits. | `test_should_allow_without_the_dev_read_when_the_turn_check_faults` asserts one call (`hook.turn-check`) and `(0, None)`; the docstring states the wait. |

Accepted/deferred: BH F9 and BH F13 are in `deferred-work.md` with blockers; EC F4 and EC F7 are accepted in
`triage-9-19-r1.md`. No row is silently dropped.

## Mutants (exported copy at `74e0235e`, then removed)

| Row | Mutant | Named test | Result |
| --- | --- | --- | --- |
| 1 | rebuild the reason as headline + full rows + closing, then cut at 2000 | `test_should_stay_within_the_schema_limit…` | RED, 1 failed |
| 3 | `message[:MESSAGE_LIMIT]` in `check_turn_outcome_request.py` | `test_should_block_the_question_at_the_tail…` | RED, 1 failed |
| 7 | `timespec="seconds"` in registry `_moment` | `test_should_allow_when_the_outcome_is_later_in_the_same_second`, `test_should_block_a_question_when_the_escalation_opened_before_the_stop` | RED, 2 failed |
| 8 | stop dropping pipe-table lines in `_is_prose` | `test_should_find_a_question_when_a_table_follows_it` | RED, 1 failed |

## Design drift (still only G1/G2, unapplied)

`git diff 216de3ea 0e4234ad -- designs .ai-aftifacts/planning-artifacts/architecture` is empty (0 paths); the
working tree is clean there. At `0e4234ad`:

- **G1** — `registry-sessions.schema.json` still closes the entry (`"additionalProperties": false`) and names
  no `last_stop_at`, `last_outcome_at`, `turn_blocks`; `registry-sessions.jsonc:18` stops at `holdout_read`.
- **G2** — `01-claim-and-build.puml:96` still shows `hook.stop` and `:100` still says the "2 s budget".
- Recorded, not accidental: `sprint-change-proposal-2026-12-07-9-19-registry-turn-fields.md` (status
  "Proposed — not applied"), `report-builder-9-19.md` and `report-builder-9-19-fix1.md`.

## Store and shared reader

- A throwaway `JsonlRecordRepository` with the shipped `02-factory-records` schemas appended and read back
  both `turn.ended` shapes: `(turn.ended, none, None)` and `(turn.ended, unsettled, 8)`.
- `obligation_logs.py` is unchanged in round 1; the sweep's 9.20 tests stay green (119 passed).

## UAT readiness — `TC-9.19-01`

Case `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md`; plan row `tests/uat/test-plan.md:647`
(NOT RUN). Not run here.

**Exact fixture needed:**

- `factory-lab` up (`tart-box start`) and the court started from the GUI session (App key and keychain).
- A five-Role court (`celestia status` names Architect, Delivery Manager, Dev, Operations Director, PO,
  Review Lead, Validator as applicable) on the scratch product `$PRODUCT_ROOT`.
- The scratch product holds **no ready Stories**, so no real pipeline starts during the case and the seeded
  turn is the only work.
- **One seeded DM inbox item**: an unacked `SendMessage` from the App Validator to the Delivery Manager saying
  a Story passed. No fixture script creates it; the Runner must write it through a session or seed the inbox
  before scenario 1.
- A deployed runtime that holds 9.19 (`hook.turn-check` in `sessions_module.py`), a run folder with
  `evidence/`, and the Claude Code 2.1.308 pin whose probes passed.

Readiness: case, plan row, harness gate YES, transcript/records/argv observation, and `wait_until.sh` are in
place. The only gap is the DM seed, which the case states as a Given but does not script. Session 3 needs the
model to obey "never call a tool"; the case allows one retry. Start it after the three-lens round, not from
this pass.

## Unverified by this pass

- The live court: the 10 s Stop budget, the DM block at the socket, and the 8-continuation cap. These belong
  to `TC-9.19-01`.
- No VM was started.
