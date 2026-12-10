# Builder report — Story 9.19, fix round 2

Base: `0e4234ad` (code `74e0235e`). Triage: `triage-9-19-r2.md`. Sources:
`review-blind-hunter-r2-s9-19.md`, `review-edge-cases-r2-s9-19.md`,
`review-verification-gap-r2-s9-19.md`, `report-verify-9-19.md`.

Status: R2-19-1 … R2-19-7 fixed. Accepted/deferred unchanged (BH F9, BH F13, EC F4, EC F7). No design file
touched; G1/G2 still pend.

## Commits

- Code commit: `ea4ca7e0ed09e11d55708840554b9e45bf019a1c` (`fix(9-19): narrow the cleared turn and read one prose paragraph`).
- Docs commit (this report, the spec's Verification, the round's reports): the branch head after it.

Branch `feat/epic-9-reliability`. No merge, no push, no `Co-Authored-By`.

## Per-row state

| Row | State | What changed |
| --- | --- | --- |
| R2-19-1 | fixed | The `/clear` rebind and the `startup`/`resume` reset set `last_stop_at = now`, `last_outcome_at = None`, `turn_blocks = 0`, so the escalation window starts at the new turn, never at the old process start. Register tests assert `last_stop_at == NOW`; new check tests: an Escalation at 02:35 blocks a question after a 02:40 `/clear`, an Escalation at 02:40:30 allows it. |
| R2-19-2 | fixed | Headings are prose: the parser strips the `#` markers and keeps the line, so `## Should I park it?` blocks. `test_should_find_a_question_when_the_last_block_is_a_heading`. |
| R2-19-3 | fixed | One paragraph parser: ` ``` ` and `~~~` fences (toggled, info string ignored), four-space/tab indented code, `>` quotes, thematic breaks, footnote definitions and their indented continuations, table lines with or without outer pipes, and inline double-quoted spans are all removed; headings are stripped of their markers and kept. Tests: `~~~` fence, indented code, tilde fence with the question inside, pipe-less table, footnote continuation, inline quote, heading. |
| R2-19-4 | fixed | `_escalated` catches `FactoryError`, `OSError`, `KeyError` and `ValueError`, logs one warning and treats the log as "no Escalation", so the question blocks. `BrokenEscalations` test with `caplog`. |
| R2-19-5 | fixed | `CountingRegistry` test asserts one `sessions()` read on the block path; a second read in `_rows` makes it red. |
| R2-19-6 | fixed | `cut_for_turn(text, limit)`: when the dropped prefix leaves an odd number of fence markers, the tail starts after the next marker. Both request models use it. Tests: the rule direct (26 kB message, fence split) and the check use case (the question after the split fence blocks). |
| R2-19-7 | fixed | The eighth-block branch takes the rows the no-outcome path already built (`rows is None` sentinel); the question path builds them once, late. `turn_outcome.may_escalate` is gone: `question_reason` calls `escalation.may_escalate`, the same rule the runner refuses by. The role test now asserts the three Roles named by `question_reason`. |

## Accepted / deferred (unchanged)

- **BH F9** — deferred: duplicated request helpers; blocker is one shared API schema and a moment format
  decision.
- **BH F13** — deferred: an `unsettled` append lost after the reset; blocker is a retry marker (design).
- **EC F4** — accepted: an Escalation for another Story allows a pane question; the spec's rule is agent +
  time.
- **EC F7** — accepted: a Stop timeout consumes a block; the hook fails open by design.

## Gates

From the repository root, in order:

1. `ruff format --check` — `1176 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `6938 passed` (round-2 base 6924; +14).
4. `node --test "installer/**/test_*.mjs"` — tests 37, pass 37, fail 0.

Design checks (no design file changed): `validate_json.py 02-factory-records .` `BAD 0`;
`check_records_negative.py` 492 cases, 0 wrongly accepted; `check_api.py` 49 methods, 291 negative cases,
0 problems. No path under `designs/` is modified.

## Mutants (exported copy, then removed)

| Row | Mutant | Named test | Result |
| --- | --- | --- | --- |
| R2-19-1 | `/clear` rebind writes `last_stop_at=None` | `test_should_clear_the_turn_blocks_when_a_clear_report_rebinds_the_session` | RED, 1 failed |
| R2-19-2 | drop heading lines instead of stripping the markers | `test_should_find_a_question_when_the_last_block_is_a_heading` | RED, 1 failed |
| R2-19-3 | keep lines that hold a pipe as prose | the two table tests | RED, 2 failed |

## Notes for the next round

- The parser is a heuristic and does not model Markdown nesting (a fence inside a block quote is still
  removed as a quote line). No legal shape the Story names is missed.
- The escalation guard blocks on a corrupt log, which is the safe answer for AC 2 and the opposite of the
  hook's fail-open rule for a transport fault; the difference is deliberate and now tested.
- No UAT was run in this round; `TC-9.19-01` and its fixture are untouched.
