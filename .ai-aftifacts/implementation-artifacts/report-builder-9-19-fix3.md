# Builder report — Story 9.19, fix round 3 (final parser pass)

Base: `8cc25b25` (code `ea4ca7e0`). Triage: `triage-9-19-r3.md`. Sources:
`review-blind-hunter-r3-s9-19.md`, `review-edge-cases-r3-s9-19.md`,
`review-verification-gap-r3-s9-19.md`, `report-verify-9-19.md`.

Status: R3-19-1 … R3-19-7 fixed. The accepted/deferred rows (BH F9, BH F13, EC F4, EC F7) are unchanged.
No design file touched; G1/G2 still pend. The parser was not broadened beyond these rows.

## Commits

- Code commit: `57ad1983e7cb50977a044e8bfee5ae506ed47b3b` (`fix(9-19): read the turn's own prose paragraph`).
- Docs commit (this report, the spec's Verification, the round's reports): the branch head after it.

Branch `feat/epic-9-reliability`. No merge, no push, no `Co-Authored-By`.

## Per-row state

| Row | State | What changed |
| --- | --- | --- |
| R3-19-1 | fixed | A table is a block that holds a delimiter row (`_is_table_separator`); only its pipe lines are dropped. A lone pipe in prose stays. Tests: a sentence with `gh pr list | jq .` blocks, and the pipe-cell table rows still drop. |
| R3-19-2 | fixed | An indented line is code only when it is not a list item (`_LIST_ITEM`); `    - Should I park it?` is prose at four spaces. Test with the nested item. |
| R3-19-3 | fixed | `_open_fence` and `_blocks` both track the marker type, so a `~~~` line inside a ``` block does not close it; `cut_for_turn` reads the prefix with the same scanner, including a final marker line with no newline. A heading's closing ` #+` is stripped only after whitespace (`_HEADING_CLOSE`). A footnote block is dropped whole unless it holds a `?`, so an indented or lazy continuation leaves with it. Tests: closing-hash heading, lazy footnote continuation, plus the existing fence/table/indented shapes. |
| R3-19-4 | fixed | A quoted span that ends in `?` leaves the mark (`_unquoted`), so `May I tag it "v1.2.3?"` blocks while a quoted question mid-sentence does not. `_escalated` catches `FactoryError`, `OSError`, `KeyError`, `TypeError` and `ValueError`; the corrupt-log test is parametrized over all four read faults, including `KeyError` (the real one) and a non-object line (`TypeError`). |
| R3-19-5 | fixed | New test through `ReportStopRequest.from_hook_input`: a >20000-character message whose cut splits a ``` fence still carries a question in `turn_check_params()`. Reverting the guarding model's `cut_for_turn` to a plain slice makes it red. |
| R3-19-6 | fixed | `BrokenEscalations(error)` raises the fault the caller passes; the test covers `KeyError` (missing envelope), `TypeError` (non-object line), `ValueError` (not JSON) and `OSError` (unreadable). Dropping `KeyError` or `TypeError` from the tuple is red. |
| R3-19-7 | fixed | `CountingConfig` asserts one `config.load()` (one projection) on the no-outcome eighth block and on a question eighth block (new test, unsettled reason starts `This turn asks the User a question`). The quote test's last block is now the block quote itself, so removing the `_QUOTE` branch makes it red. |

## EC3-5

Kept the plain-fence cut test. `cut_for_turn`'s docstring records the limit: an unterminated fence at the
cut cannot be repaired, because no marker follows, and the parser then reads the tail from outside it. No
cut-repair mechanism added.

## Gates

From the repository root, in order:

1. `ruff format --check` — `1176 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `6948 passed` (round-3 base 6938; +10).
4. `node --test "installer/**/test_*.mjs"` — tests 37, pass 37, fail 0.

Design checks (no design file changed): `validate_json.py 02-factory-records .` `BAD 0`;
`check_records_negative.py` 492 cases, 0 wrongly accepted; `check_api.py` 49 methods, 291 negative cases,
0 problems.

## Mutants (exported copy, then removed)

| Row | Mutant | Named test | Result |
| --- | --- | --- | --- |
| R3-19-1 | drop every line with a pipe as before | `test_should_find_a_question_when_a_prose_line_holds_a_pipe` | RED, 1 failed |
| R3-19-2 | treat every 4-space line as code | `test_should_find_a_question_when_a_nested_list_item_holds_it` | RED, 1 failed |
| R3-19-3 | strip only the heading's opening markers | `test_should_find_a_question_when_a_heading_closes_with_hashes` | RED, 1 failed |
| R3-19-4a | drop the `?` a quoted span ends with | `test_should_find_a_question_when_the_question_mark_closes_an_inline_quote` | RED, 1 failed |
| R3-19-4b | remove `TypeError` from the escalation guard | `…the_escalation_log_does_not_read[non-object]` | RED, 1 failed |

## Notes for the next round

- The parser stays a heuristic over blocks; it does not nest a fence inside a list item or a table cell. No
  shape the Story names is missed after this pass.
- The footnote rule is block-level and conservative: a block that holds a `?` is kept whole, so a question
  in a footnote still counts as prose.
- No UAT was run in this round; `TC-9.19-01` and its fixture are untouched, and the UAT is the live proof
  the triage names.
