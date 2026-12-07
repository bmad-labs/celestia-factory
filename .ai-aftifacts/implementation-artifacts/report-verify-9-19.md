# Verifier report — Story 9.19: Every turn ends with an outcome (final, round 3)

Branch `feat/epic-9-reliability`. Base `216de3ea`; round-2 code `ea4ca7e0`; fix code `57ad1983`; docs heads
`01b5ac3b` and the leader docs `f74e5571`. Gates and checks run on a pristine `git archive` of `f74e5571`.
Verdict: **PASS**. The live UAT is the remaining proof, not the code.

No product code, design file or test case was edited. The mutant copies were removed.

## Gates (pristine `f74e5571`, repo root, in order)

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1176 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6948 passed in 442.07s` (round-2 6938, +10) |
| 4 | `node --test "installer/**/test_*.mjs"` | tests 37, pass 37, fail 0, cancelled 0 |

Story 9.20's clocks tests, the sweep that shares `read_obligation_logs`: `119 passed`.

## Round-3 rows R3-19-1 … R3-19-7

| Row | Fix | Test that asserts it |
| --- | --- | --- |
| 1 | A table is a block that holds a delimiter row (`_is_table_separator`); only that block's pipe lines drop. A lone pipe in prose stays. | `test_should_find_a_question_when_a_prose_line_holds_a_pipe` (`gh pr list | jq . … Should I do that?` blocks); the pipe-cell table tests still pass. |
| 2 | An indented line is code only when it is not a list item (`_LIST_ITEM`). | `test_should_find_a_question_when_a_nested_list_item_holds_it` (`    - Should I park it?` blocks). |
| 3 | One block scanner tracks the fence marker type (``` vs `~~~`), strips a heading's closing ` #+` only after whitespace, and drops a footnote block whole unless it holds a `?`. | `test_should_find_a_question_when_a_heading_closes_with_hashes`, `…when_a_footnote_continuation_is_lazy`, plus the existing tilde/indented/table shapes. |
| 4 | `_unquoted` keeps a `?` that closes the quoted span; `_escalated` catches `FactoryError`, `OSError`, `KeyError`, `TypeError`, `ValueError`. | `test_should_find_a_question_when_the_question_mark_closes_an_inline_quote` (`May I tag it "v1.2.3?"`); `test_should_block_a_question_when_the_escalation_log_does_not_read` is parametrized over missing-envelope, non-object, not-JSON and unreadable. |
| 5 | The guarding model's fence-aware cut is pinned through the request model. | `test_should_keep_the_question_when_the_tail_cut_splits_a_fence` reads `turn_check_params()` and asserts `asks_the_user(...)`. |
| 6 | The guard covers the fault the real reader raises. | Same parametrized test includes `KeyError("agent")` and `TypeError("a line that is not an object")`. |
| 7 | The eighth-block branch reuses the rows already built; both eighth paths run one projection; the quote test's last block is the quote itself. | `CountingConfig` asserts `config.loads == 1` in `test_should_write_turn_ended_unsettled…` and `test_should_write_one_unsettled_record_when_the_question_is_the_eighth_block`; `test_should_find_nothing_when_the_question_is_in_a_quoted_message` now ends with `> Should I park todo-cli.1?`. |

EC3-5 (an unterminated fence at the cut) is recorded in `cut_for_turn`'s docstring as a known limit; no repair
mechanism was added. Accepted/deferred unchanged: BH F9, BH F13, EC F4, EC F7.

## Mutants (exported copy at `57ad1983`, then removed)

| Row | Mutant | Named test | Result |
| --- | --- | --- | --- |
| 1 | drop every line with a pipe, as before | `test_should_find_a_question_when_a_prose_line_holds_a_pipe` | RED, 1 failed |
| 2 | treat every 4-space line as code | `test_should_find_a_question_when_a_nested_list_item_holds_it` | RED, 1 failed |
| 3 | strip only the heading's opening markers | `test_should_find_a_question_when_a_heading_closes_with_hashes` | RED, 1 failed |
| 4 | drop the `?` a quoted span ends with | `test_should_find_a_question_when_the_question_mark_closes_an_inline_quote` | RED, 1 failed |

## Design drift (still only G1/G2, unapplied)

`git diff 216de3ea f74e5571 -- designs .ai-aftifacts/planning-artifacts/architecture` is empty (0 paths).
At `f74e5571`:

- **G1** — `registry-sessions.schema.json` closes the entry (`"additionalProperties": false`) and names no
  `last_stop_at`, `last_outcome_at`, `turn_blocks`; `registry-sessions.jsonc:18` stops at `holdout_read`.
- **G2** — `01-claim-and-build.puml:96` still shows `hook.stop`; `:100` still says the "2 s budget".
- Recorded in `sprint-change-proposal-2026-12-07-9-19-registry-turn-fields.md` (status "Proposed — not
  applied") and the three builder reports.

## Store and shared reader

- A throwaway `JsonlRecordRepository` with the shipped `02-factory-records` schemas appended and read back
  both `turn.ended` shapes: `(turn.ended, none, None)` and `(turn.ended, unsettled, 8)`.
- `obligation_logs.py` is unchanged in round 3; the 9.20 clocks suite stays green.

## UAT readiness — `TC-9.19-01`

Case `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md`; plan row `tests/uat/test-plan.md:647`
(NOT RUN). The fixture is now scripted:

- `tests/uat/run/2026-12-07-03/fixture/setup.sh` runs in the guest GUI session. It stops the court, clears the
  state worktree and registry, deploys `runtime/celestia/` and `VERSION`, raises the budget to 250, resets
  `main`, and on `staging` copies the `2026-12-07-01` plan and seeds `todo-cli.4/.5/.6` as **done** (no ready
  Story).
- It then starts the five-Role court and appends one unacked `inbox.item` from `agent: lab-1-validator` to
  `delivery-manager` (`to`, `item: message`, `ref`, a 78-char summary) to the state worktree. The line matches
  the shipped envelope and `P_INBOX_ITEM` schema; it is a fixture, not a runner write.
- The referenced fixture files exist (`factory-plan.yaml`, `stories.yaml`, `stories/4-count.md`, `5-clear.md`,
  `6-stats.md`).

Ready: yes, for dispatch. The Runner must start the VM, sync with the §15 excludes (never host→guest
`--delete` over `tests/uat/run/`), run `setup.sh` in the GUI session, run the five scenarios, copy `evidence/`
to the host before any sync, and record PASS/FAIL/BLOCKED. Scenario 3 still needs the model to obey "never
call a tool"; the case allows one retry. A `tests/uat/run/2026-12-07-03/evidence-setup.txt` is untracked,
which suggests the run has started.

## Unverified by this pass

- The live court: the 10 s Stop budget, the DM block at the socket, and the 8-continuation cap. These belong
  to `TC-9.19-01`.
- No VM was started.
