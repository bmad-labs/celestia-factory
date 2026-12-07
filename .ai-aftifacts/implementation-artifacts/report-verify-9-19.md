# Verifier report — Story 9.19: Every turn ends with an outcome (fix round 2)

Branch `feat/epic-9-reliability`. Base `216de3ea`; round-1 code `74e0235e`; fix code `ea4ca7e0`; docs head
`8cc25b25`. Gates and checks run on a pristine `git archive` of `8cc25b25`. Verdict: **PASS**.

No product code, design file or test case was edited. One exported copy was made for the mutants and removed.
A parallel round-3 patch appeared in the working tree during this pass, so the gates were re-run on the
committed head, not the dirty tree.

## Gates (pristine `8cc25b25`, repo root, in order)

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1176 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6938 passed in 422.69s` (round-1 6924, +14) |
| 4 | `node --test "installer/**/test_*.mjs"` | tests 37, pass 37, fail 0, cancelled 0 |

Story 9.20's clocks tests, the sweep that shares `read_obligation_logs`: `119 passed`.

## Round-2 rows R2-19-1 … R2-19-7

| Row | Fix | Test that asserts it |
| --- | --- | --- |
| 1 | The `/clear` rebind and the `startup`/`resume` reset write `last_stop_at = now`, `last_outcome_at = None`, `turn_blocks = 0`, so the escalation window starts at the new turn. | `test_should_clear_the_turn_blocks…` asserts `(0, NOW, None)`; `test_should_reset_the_turn_state_when_a_resumed…` the same; new check tests `test_should_block_a_post_clear_question_when_the_escalation_predates_the_clear` and `test_should_allow_a_post_clear_question_when_the_escalation_follows_the_clear`. |
| 2 | Headings are prose: `_HEADING.sub("", stripped)` keeps the line without its `#` markers. | `test_should_find_a_question_when_the_last_block_is_a_heading` (`## Should I park it?` → blocks). |
| 3 | One paragraph parser: ` ``` `/`~~~` fences toggled by type, four-space/tab indented code, `>` quotes, rules, footnote definitions and continuations, table lines with or without outer pipes, and inline quoted spans are removed; headings are prose. | `test_should_find_a_question_when_a_table_without_outer_pipes_follows_it`, `…footnote_with_a_continuation…`, `…tilde_fence…`, `…indented_code_block…`; negatives `…inside_a_tilde_fence`, `…inside_indented_code`, `…inside_an_inline_quote`. |
| 4 | `_escalated` catches `FactoryError`, `OSError`, `KeyError`, `ValueError`, logs one warning and treats the log as no Escalation, so the question blocks. | `test_should_block_a_question_when_the_escalation_log_does_not_read` (`BrokenEscalations`, `caplog`: "counts as unanswered", question reason). |
| 5 | The check takes one registry snapshot; `_entry` and `_rows` receive it. | `test_should_read_the_registry_once_when_the_turn_blocks` (`CountingRegistry`, `reads == 1`). |
| 6 | `cut_for_turn(text, limit)`: when the dropped prefix leaves an open fence, the tail starts after the next marker of that type; both request models use it. | `test_should_move_the_tail_past_a_split_fence…` (26 kB, fence split) and `test_should_block_the_question_after_the_cut_when_it_splits_a_fence`. |
| 7 | The eighth-block branch reuses the rows the no-outcome path built (`rows is None` sentinel); `turn_outcome.may_escalate` is gone, `question_reason` calls `escalation.may_escalate`, the same rule the runner refuses by. | `test_should_name_the_escalation_only_for_a_role_that_may_open_one` reads `question_reason` for the three Roles; `test_should_hold_every_github_write…` and the block tests stay green. No local helper remains. |

Accepted/deferred unchanged: BH F9 and BH F13 in `deferred-work.md`; EC F4 and EC F7 accepted in
`triage-9-19-r2.md`. No row is silently dropped.

## Mutants (exported copy at `ea4ca7e0`, then removed)

| Row | Mutant | Named test | Result |
| --- | --- | --- | --- |
| 1 | `/clear` rebind writes `last_stop_at=None` | `test_should_clear_the_turn_blocks…` | RED, 1 failed |
| 2 | drop heading lines instead of stripping the markers | `test_should_find_a_question_when_the_last_block_is_a_heading` | RED, 1 failed |
| 3 | keep pipe lines as prose | `test_should_find_a_question_when_a_table_follows_it`, `…a_table_without_outer_pipes…` | RED, 2 failed |

## Design drift (still only G1/G2, unapplied)

`git diff 216de3ea 8cc25b25 -- designs .ai-aftifacts/planning-artifacts/architecture` is empty (0 paths).
At `8cc25b25`:

- **G1** — `registry-sessions.schema.json` still closes the entry (`"additionalProperties": false`) and names
  no `last_stop_at`, `last_outcome_at`, `turn_blocks`; `registry-sessions.jsonc:18` stops at `holdout_read`.
- **G2** — `01-claim-and-build.puml:96` still shows `hook.stop` and `:100` still says the "2 s budget".
- Recorded in `sprint-change-proposal-2026-12-07-9-19-registry-turn-fields.md` (status "Proposed — not
  applied"), `report-builder-9-19.md` and `report-builder-9-19-fix2.md`.

## Store and shared reader

- A throwaway `JsonlRecordRepository` with the shipped `02-factory-records` schemas appended and read back
  both `turn.ended` shapes: `(turn.ended, none, None)` and `(turn.ended, unsettled, 8)`.
- `obligation_logs.py` is unchanged in round 2; the 9.20 clocks suite stays green.

## UAT readiness — `TC-9.19-01`

Case `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md` (unchanged in rounds 1 and 2); plan row
`tests/uat/test-plan.md:647` (NOT RUN). Not run here.

**Exact fixture needed:**

- `factory-lab` up (`tart-box start`) and the court started from the GUI session (App key and keychain).
- A five-Role court on the scratch product `$PRODUCT_ROOT` (`celestia status` names the shared Roles).
- The scratch product holds **no ready Stories**, so no real pipeline starts and the seeded turn is the only
  work.
- **One seeded DM inbox item**: an unacked `SendMessage` from the App Validator to the Delivery Manager saying
  a Story passed. No fixture script creates it; the Runner must write it through a session or seed the inbox.
- A deployed runtime that holds 9.19 (`hook.turn-check` in `sessions_module.py`), a run folder with
  `evidence/`, and the Claude Code 2.1.308 pin whose probes passed.

Readiness: case, plan row, harness gate YES, transcript/records/argv observation and `wait_until.sh` are in
place; the only gap is the DM seed, stated as a Given but not scripted. Scenario 3 needs the model to obey
"never call a tool"; the case allows one retry. Start it after the round-3 review, not from this pass.

## Unverified by this pass

- The live court: the 10 s Stop budget, the DM block at the socket, and the 8-continuation cap. These belong
  to `TC-9.19-01`.
- No VM was started.
