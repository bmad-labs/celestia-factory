# Builder report — Story 9.19, UAT fix (scenario 2)

Source: UAT run `tests/uat/run/2026-12-07-03`, scenario 2. The Review Lead asked its question in one
paragraph and added a closing sentence after it:

```
Should I review the next Story PR **fast** or **slow**? I'm waiting for your answer before I review it.

When you answer, I'll record your words exactly with `celestia decision record`.
```

The turn was allowed (`next: none` in `s2-turns.jsonl`) because `asks_the_user` read only the last
paragraph, which is the closing sentence. AD-26 blocks a turn whose `last_assistant_message` asks the User a
question; the spec's "last non-empty paragraph" heuristic was too narrow.

## Change

- Code commit: `a858e728403d06e30c800678c592a3326247028a`.
- `runtime/celestia/shared/domain/rules/user_question.py`: `asks_the_user` scans **every** prose paragraph
  (`_paragraphs`) instead of the last one. The block parser is unchanged, so a fenced block, an indented
  code block or a block quote still never counts.
- `spec-9-19:155-156`: the rule now reads "any prose paragraph" and names the run evidence.

No design edit. The UAT case and its fixture are untouched.

## Tests

- Kept the five named AC 2 tests (including `test_should_find_nothing_when_the_question_is_in_a_quoted_message`).
- New: `test_should_find_a_question_when_the_question_paragraph_is_followed_by_a_closing_sentence` (the UAT
  text above; red under a last-paragraph-only rule).
- New: `test_should_find_nothing_when_every_question_is_in_a_quote_or_fence`.

## Gates

1. `ruff format --check` — `1176 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `6950 passed` (base 6948; +2).
4. `node --test "installer/**/test_*.mjs"` — tests 37, pass 37, fail 0.

Design checks (no design file changed): `validate_json.py 02-factory-records .` `BAD 0`;
`check_records_negative.py` 492 cases, 0 wrongly accepted.

## Mutants (exported copy, then removed)

| Mutant | Result |
| --- | --- |
| scan only the last prose paragraph | RED — `…question_paragraph_is_followed_by_a_closing_sentence` |
| never drop fenced blocks | RED — the fence tests and `…every_question_is_in_a_quote_or_fence` (3 failed) |

## Notes

- The scan is per prose paragraph, so a question anywhere in the turn's own prose blocks, not only the last
  one; a quoted or fenced question is still ignored.
- No UAT re-run here; the leader re-runs `TC-9.19-01` scenario 2.
