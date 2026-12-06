# Builder report — Story 9.19, fix round 1

Base: `ee46e3b5` (code `4bc27640`). Triage: `triage-9-19-r1.md`. Sources: `review-blind-hunter-r1-s9-19.md`,
`review-edge-cases-r1-s9-19.md`, `review-verification-gap-r1-s9-19.md`, `report-verify-9-19.md`.

Status: every row fixed except the accepted/deferred block. No design file touched; G1/G2 still pend.

## Commits

- Code commit: `74e0235edd4fa7e2d444cdd01d15ce56c84c04a8` (`fix(9-19): keep the turn reason whole and cut the message tail`).
- Docs commit (this report, the spec's Verification, `deferred-work.md`, the round's reports): the branch
  head after it.

Branch `feat/epic-9-reliability`. No merge, no push, no `Co-Authored-By`.

## Per-row state

| Row | State | What changed |
| --- | --- | --- |
| R1-19-1 | fixed | `no_outcome_reason` composes the closing clause first and gives the rows the rest of the 2000-char budget; `_rows_block` cuts each summary (or drops a row and raises `and N more`) until the clause fits. `test_should_stay_within_the_schema_limit…` now asserts `celestia turn done`, `--reason` and `Decide the next step`; `test_should_keep_every_row_key_when_the_summaries_are_cut` pins the cut. |
| R1-19-2 | fixed | The 02:41:02 fixture now holds the real `run.state-changed` claim at 02:40:48 (`runs/todo-cli.setup-readme/state.jsonl`) and a synthetic 02:40:50 stop boundary (commented), with `last_outcome_at` = the claim. The turn has no outcome since the stop, the test asserts the block, and the `> since` mutant is red. |
| R1-19-3 | fixed | Both request models keep the **last** 20000 characters. New test: a 26000-character message ending in a question blocks with the question reason; the stop-request test asserts the retained tail. |
| R1-19-4 | fixed | `question_reason(role)` and `may_escalate(role)`: only DM/Review Lead/Operations Director get `celestia escalation open`; the other four get "Ask the Agent that owns the answer with SendMessage." Tests for the DM, the PO and the three-role set. |
| R1-19-5 | fixed | The allow path reads no log. A question reads `escalations.jsonl` only (`_escalated`); the rows are built only on a block, and again at the eighth block for the unsettled reason. `ReadingRecords` spy test asserts `reads == 0` on the allow path. |
| R1-19-6 | fixed | Socket-level test in `test_runner_app.py`: `agent.turn.done` then `hook.turn-check` through the real composition root; the stop is allowed and `last_outcome_at` moved. The spec-named test now runs `EndTurnUseCase` + `NoteTurnOutcomeUseCase` before the check instead of setting the marker by hand. |
| R1-19-7 | fixed | `_moment` writes `last_stop_at`/`last_outcome_at` at milliseconds; `_date` (started_at, updated_at) is unchanged. Registry test pins the millisecond strings. New check tests over the real repository: an outcome later in the same second allows; an Escalation 800 ms before the stop blocks. |
| R1-19-8 | fixed | `_is_prose` drops thematic breaks, footnote definitions, pipe tables and headings before the last paragraph is taken. Tests for a trailing `---`, a footnote definition and a table. |
| R1-19-9 | fixed | The R1-19-6 test asserts `target.server._on_outcome.__func__ is SessionsController.note_outcome`; deleting the wiring also makes the second call block, so the same test fails twice over. |
| R1-19-10 | fixed | The outcome-set test asserts the exact 21-method set and a 14-method excluded set (reads, self-notes, channel housekeeping, `final-save`, `worktree.list`). |
| R1-19-11 | fixed | The nine phrases are a literal tuple in the test, not the production constant. |
| R1-19-12 | fixed | The eighth-block test asserts `blocks: 8` and one record; a new test starts with an earlier `unsettled` row and asserts the next request id ends `:2`. |
| R1-19-13 | fixed | The reason test adds a PO-owned inbox row and asserts its `item:<id>` is absent. |
| R1-19-14 | fixed | A `startup` or `resume` `SessionStart` clears `turn_blocks`, `last_stop_at` and `last_outcome_at`; a `/clear` rebind does the same; `compact` keeps them. Three register tests. |
| R1-19-15 | fixed | The skill paragraph lists every outcome class (run move, push, request, Help Request, Escalation, decision, handover, PR, comment, issue, holdout result, review verdict, wiki write); the skill test asserts each one. |
| R1-19-16 | fixed | `_entry` receives the one session snapshot and hands it to `open_obligations`; the check reads the registry once. |
| R1-19-17 | fixed | Hook-app test: a Review Lead Stop with the runner up reaches `hook.turn-check` first and carries `session_id`, `stop_hook_active`, `last_assistant_message` and `background_tasks` (the list counted to 1), and makes no other call. |
| R1-19-18 | fixed | `_moment_or_none` logs one warning for a moment that is not a string or does not parse, and keeps the `started_at` fallback; `caplog` test. |
| R1-19-19 | fixed | The spec's fail-open order is kept and pinned: `test_should_allow_without_the_dev_read_when_the_turn_check_faults` asserts one call and an allow. The use-case docstring says a Dev's build result waits for the next allowed stop. |

## Accepted / deferred

- **BH F9** — deferred to `deferred-work.md`: the duplicated `_background_count` and moment parsers. Blocker:
  a shared rule must read one API schema, and the moment format is a design decision.
- **BH F13** — deferred to `deferred-work.md`: an `unsettled` append lost after the state reset. Blocker: a
  retry marker is a design change.
- **EC F4** — accepted: an Escalation for another Story allows a pane question. The spec's rule is agent +
  time; narrowing it needs a spec change.
- **EC F7** — accepted: a Stop timeout consumes a block. The hook fails open by design; an ack would need a
  new hook answer.
- The seventh spec-named test (`test_should_allow_the_stop_when_turn_done_was_the_outcome`) is kept under its
  name and now runs the two-step sequence; the socket test carries the production wiring.

## Gates

From the repository root, in order:

1. `ruff format --check` — `1176 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `6924 passed` (round-1 base 6906; +18).
4. `node --test "installer/**/test_*.mjs"` — tests 37, pass 37, fail 0.

Design checks (no design file changed): `validate_json.py 02-factory-records .` `BAD 0`;
`check_records_negative.py` 492 cases, 0 wrongly accepted; `check_api.py` 49 methods, 291 negative cases,
0 problems. `git status` shows no path under `designs/`.

## Mutants (exported copy, then removed)

| Row | Mutant | Named test | Result |
| --- | --- | --- | --- |
| R1-19-1 | unbounded rows, then cut the whole reason at 2000 | `test_should_stay_within_the_schema_limit…` (and two more) | RED, 3 failed |
| R1-19-3 | `message[:20000]` | `test_should_block_the_question_at_the_tail…` | RED, 1 failed |
| R1-19-7 | `timespec="seconds"` in `_moment` | `test_should_allow_when_the_outcome_is_later_in_the_same_second`, `test_should_block_a_question_when_the_escalation_opened_before_the_stop`, the registry millisecond test | RED, 3 failed |
| R1-19-8 | keep table rows as prose | `test_should_find_a_question_when_a_table_follows_it` | RED, 1 failed |

## Notes for the next round

- The 10 s Stop budget under the UAT is still unproven; R1-19-5 removes the log read from the common allow
  path, which is the path most turn ends take.
- The question reason for the four Roles without `escalation.open` now names no Escalation route, as D-19-2's
  reroute text assumes the command list supplies it.
- No UAT was run in this round; `TC-9.19-01` and its fixture are untouched.
