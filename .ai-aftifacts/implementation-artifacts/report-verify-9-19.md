# Verifier report — Story 9.19: Every turn ends with an outcome (UAT question-rule fix)

Branch `feat/epic-9-reliability`. UAT-fix code `a858e728`; docs `16ba7f26`; leader head `4ee21aff` (case
patch and this report). Gates run on a pristine `git archive` of `4ee21aff`. Verdict: **PASS** for the code;
the re-run of UAT scenarios 1 and 2 is the remaining proof.

No product code was edited by this pass. The mutant copy was removed.

## Gates (pristine `4ee21aff`, repo root, in order)

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1176 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6950 passed in 450.73s` (round-3 6948, +2) |
| 4 | `node --test "installer/**/test_*.mjs"` | tests 37, pass 37, fail 0, cancelled 0 |

Focused: `runtime/celestia/shared/domain/rules/test_user_question.py` — `34 passed`.

## The fix

- `user_question.asks_the_user` scans **every** prose paragraph (`_paragraphs`) and answers true if any asks
  the User a question. `_blocks`/`_prose` are unchanged, so fenced blocks, four-space code, block quotes,
  tables and footnotes never count.
- Spec AC 2 now says "any prose paragraph" and names the run evidence
  (`tests/uat/run/2026-12-07-03` scenario 2: the Review Lead put its question in one paragraph and a closing
  sentence after it, so the old last-paragraph rule allowed the turn and wrote `next: none`).

## Question-rule tests

- The five named AC 2 tests are kept and pass: `…last_paragraph_ends_with_a_question_mark`,
  `…it_says_should_i`, `…nothing_when_the_question_mark_is_inside_a_code_fence`,
  `…nothing_when_the_question_is_in_a_quoted_message`, `…nothing_when_the_text_is_a_report`.
- New: `test_should_find_a_question_when_the_question_paragraph_is_followed_by_a_closing_sentence` — the UAT
  text; asserts `True`.
- New: `test_should_find_nothing_when_every_question_is_in_a_quote_or_fence` — a quoted question and a fenced
  question with a closing sentence; asserts `False`.

## Mutant (exported copy at `a858e728`, then removed)

| Mutant | Named test | Result |
| --- | --- | --- |
| `_paragraphs` returns only the last paragraph | `test_should_find_a_question_when_the_question_paragraph_is_followed_by_a_closing_sentence` | RED, 1 failed |

## Design and case

- **Design drift:** none beyond G1/G2. `git diff 216de3ea 4ee21aff -- designs
  .ai-aftifacts/planning-artifacts/architecture` is empty. G1 (registry schema) and G2 (sequence diagram) are
  still unapplied and recorded in `sprint-change-proposal-2026-12-07-9-19-registry-turn-fields.md`.
- **UAT case:** `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md` parses at `4ee21aff`:
  all 6 bash blocks pass both `bash -n` and `zsh -n`; every Given/When/Then/And line keeps its two trailing
  spaces. Scenario 1 now permits `celestia turn done`, the registry pass is "no `turn_blocks` key or 0" with
  a `test -s` read check, and the Fixture section names the setup seed.

## UAT readiness — re-run scenarios 1 and 2

Run `tests/uat/run/2026-12-07-03/log.md` records: S3 PASS (`unsettled`, blocks 8), S4 PASS (`next: none`,
reason exact), S5 PASS (all 5 argv hold the flag, 0 `AskUserQuestion` calls). S2 failed pre-fix (no block after
602 s, `next: none`). S1 is void: attempt 1 matched a boot-turn block and its seeded item `…0901` had been
acked by the old court; attempt 2 used the contradictory When, so the DM refused every listed outcome and the
turn went `unsettled` after 8 blocks.

Ready for a fresh re-run:

- Run `fixture/setup.sh` again; it stops the court, clears `.factory` and the registry, reseeds the plan with
  no ready Story, deploys the runtime, starts the five-Role court and seeds the DM item `…0901` /
  `uat:9-19:s1:seeded` unacked. The old run's second seed used `…0902` / `seeded2`; a fresh setup returns to
  `…0901`, so the case's Fixture note matches.
- Then run scenario 1 (patched When, expect a block, then `celestia turn done` or another write, no
  `unsettled`) and scenario 2 (expect the question block, then a reroute). Copy `evidence/` to the host before
  any sync and record the result in the spec's `## Verification` and the test-plan row.
- Scenario 2's Escalation cleanup is still open in the old run (Operations Director PR #98); the re-run should
  leave it alone and close only what scenario 2 opens.

## Unverified by this pass

- The live re-run of scenarios 1 and 2 on the patched case and fixed rule. No VM was started.
