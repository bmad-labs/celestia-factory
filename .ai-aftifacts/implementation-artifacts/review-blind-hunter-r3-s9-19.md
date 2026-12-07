# Blind Hunter review — Story 9.19, round 3

Story: 9.19 Every turn ends with an outcome.
Fix diff: `0e4234ad...ea4ca7e0` (code). Docs head: `8cc25b25`.
Branch: `feat/epic-9-reliability`. Every file read at `8cc25b25`.
Lens: Blind Hunter (`bmad-code-review`). Reviewer: deepseek-v4.1-flash, effort high. Date: 2026-12-07.

Scope: the round-2 rows only. An old finding is repeated only when its fix is wrong or incomplete.
G1/G2 are deliberate design drift and are not reported.

Context read: `review-blind-hunter-r2-s9-19.md`, `review-edge-cases-r2-s9-19.md`,
`review-verification-gap-r2-s9-19.md`, `triage-9-19-r2.md`, `report-builder-9-19-fix2.md`.

## Finding floor

Fix diff: 23,752 bytes = 23.2 kB. `sqrt(23.2) = 4.8`, `floor(4.8 + 1) = 5`. Found 6.

## Findings

### M1 — MEDIUM — a prose line with a pipe is dropped whole, so a Dev question passes

`runtime/celestia/shared/domain/rules/user_question.py:90`

```python
if _RULE.match(stripped) or _FOOTNOTE.match(stripped) or "|" in stripped:
    continue
```

R2-19-3 asked for "table rows and separators". The rule drops every line that holds a `|`, table or
not. A question sentence that names a shell pipe is one line, so the whole line leaves the paragraph.
Probe through `asks_the_user`:

```
"I can run `gh pr list | jq .` for you. Should I do that?"   -> False   (expected True)
"Pick A | B. Which do you prefer?"                          -> False   (expected True)
"Should I pipe it to `jq`?"                                 -> True    (no pipe character)
```

This is a **new false pass** on AC 2. At `0e4234ad`, `_is_prose` dropped a line only when it started
**and** ended with `|`, so it kept this text and answered True. A Dev Agent writes shell pipes in most
turns, so the reachable wording is not exotic.

Fix: drop a line only when it is a table row or separator (two or more cells, or a separator rule), not
on any `|`. Add one test that pins the tradeoff.

### M2 — MEDIUM — a legal nested list item at four-space indent holding the question is dropped as code

`runtime/celestia/shared/domain/rules/user_question.py:88`

```python
if _QUOTE.match(stripped) or _INDENTED.match(raw):
    continue
```

`_INDENTED` is `^(?: {4,}|\t)` on the raw line. A nested list item is indented four spaces and is not
code (CommonMark reads it as a child of the parent item). Probe:

```
"- Decide next:\n    - Should I park it?"   -> False   (expected True)
"Done.\n\n    should i retry"               -> False   (expected False, correct)
```

The fix for R2-19-3 drops indented code correctly, and drops a nested question with it. AC 2 false
pass. Fix: keep an indented line while the previous line is a list item or is not blank-separated from
one, or accept it and write it down. Add one test for the nested case.

### M3 — MEDIUM — `cut_for_turn` reads fence state as a marker count, so R2-19-6 is still incomplete

`runtime/celestia/shared/domain/rules/user_question.py:62-65`

```python
complete = prefix[: prefix.rfind("\n")] if "\n" in prefix else ""
return sum(1 for line in complete.splitlines() if _FENCE.match(line.strip())) % 2 == 1
```

The parity count ignores the fence **type** and the marker's own line boundary. `_last_paragraph`
toggles by type (`fence = marker.group(1)`), so the two disagree on legal input.

Probe 1 — a `~~~` line inside a ``` block (type mismatch, parity even, parser still open):

```
text = "```\n" + "a"*24900 + "\n~~~\n" + "z"*100 + "\n```\n\nShould I park it?"    (25,032 chars)
cut_for_turn(text, 20000) starts at "zzz..."  (not moved)
asks_the_user(cut) -> False   (expected True)
```

Probe 2 — the cut lands at the newline of the opening marker (`prefix` ends with `"```"`, no newline;
`rfind("\n")` drops a complete marker line):

```
prefix = "a"*100 + "\n\n```"   tail = "\n" + code + "\n```\n\nShould I park it?"   (tail = 20000)
asks_the_user(cut_for_turn(text, 20000)) -> False   (expected True)
```

Both keep the defect R2-19-6 named: the tail starts inside a fence, the closing fence reads as an
opening one, and the question after it is dropped. The builder's test
(`test_should_move_the_tail_past_a_split_fence_when_the_message_is_cut`) covers only a plain ```
fence whose close is the next marker. Fix: derive the cut's fence state from the same scanner
`_last_paragraph` uses (type-aware, whole prefix including a final marker line), or parse the whole
message and cut only the stored field.

### M4 — LOW — an inline quoted span removes the sentence's own final question mark

`runtime/celestia/shared/domain/rules/user_question.py:96`

```python
return " ".join(_QUOTED_SPAN.sub("", paragraph).split())
```

`_QUOTED_SPAN` removes `"..."` before `asks_the_user` checks the final `?`. When the mark sits inside
the quoted value, the mark leaves with the span. Probe:

```
'May I tag it "v1.2.3?"'          -> False   (0e4234ad: True)
'Ready to ship the "rc1?"'        -> False   (0e4234ad: True)
'Should I tag it "v1.2.3"?'       -> True    (phrase "should i")
```

A sentence-final quote with the punctuation inside is a legal style, and the old `rstrip(_TRAILING)`
caught it. AC 2 false pass. Low: the phrase list catches most of these; only a phrasing without a
`QUESTION_PHRASES` entry and without an outside `?` is missed. Fix: strip a span only when it does not
end the sentence, or keep a `?` that sits directly before the closing quote.

### L1 — LOW — the corrupt-log guard misses `TypeError`, so a non-object JSON line still fails open

`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:123`

```python
except (FactoryError, OSError, KeyError, ValueError) as error:
```

`jsonl_record_repository._read_records` skips a line that `json.loads` refuses, then calls
`Record.from_dict(document)`. `from_dict` does `document[name]`, so a valid-JSON line that is not an
object raises `TypeError`. That type is not in the catch list, so `_escalated` raises, the RPC answers
not-ok and the hook allows. This is the exact outcome R2-19-4 was fixed for. Probe over the use case
with a reader that raises what the real reader raises:

```
Record.from_dict(json.loads("[]"))  -> TypeError
Record.from_dict(json.loads("null")) -> TypeError
Record.from_dict(json.loads("42"))  -> TypeError
Record.from_dict(json.loads('"x"')) -> TypeError
Record.from_dict(json.loads("{}"))  -> KeyError   (caught)
use case with the TypeError      -> RAISED TypeError, no block
```

Fix: add `TypeError`, and let the `BrokenEscalations` test raise a `TypeError` once (or parametrize
the four fault classes).

### L2 — LOW — the R2-19-4 test pins one fault class and the warning text only

`runtime/celestia/modules/sessions/usecases/test_check_turn_outcome_usecase.py:56-61,467-480`

`BrokenEscalations` raises `ValueError` for the whole path, so the catch list, the `path is None`
branch and the `OSError` branch stay unproven. The warning assertion also passes if the message changes.
This is a narrow gap, not a defect: the `ValueError` case proves the guard exists. Name it so the next
round does not read the test as full coverage.

## Verified — the round-2 fixes that hold

- **R2-19-1 (`/clear` window).** `register_session_start_usecase.py:71` and `:100` write
  `last_stop_at=self._now()`. `since` is then the clear time, so a 02:35 Escalation cannot allow a
  02:41 question, and a 02:40:30 one can. The register test asserts `NOW`. `grep last_stop_at` shows one
  consumer, `check_turn_outcome_usecase.py:75`, so the write has no side effect elsewhere.
- **R2-19-2 (heading).** `_HEADING.sub` keeps the text; `## Should I park it?` asks. No false pass found.
- **R2-19-5 (one read).** `sessions` is read once at `:71` and passed to `_entry` and `_rows`. The
  `CountingRegistry` test pins the no-outcome path; a second read makes it red.
- **R2-19-7 (eighth-block rows).** Probe over the use case with `_rows` counted:
  no-outcome eighth block -> 1 call; question eighth block -> 1 call. The sentinel is correct, and the
  single `may_escalate` agrees with `ESCALATION_ROLES` for all seven Roles.
- **R2-19-3/4/6.** The named shapes hold: `~~~` fence, indented code, pipe-less table, footnote
  continuation, inline quote, heading, a split plain ``` fence, one warning on a `ValueError`. The gaps
  are M1-M4 and L1.
- **No r1/r2 defect reopened.** The r2 L1 order (question, then a fence longer than the limit) still
  returns False. That is the 20,000-character window, not the parser: the question sits before the
  cut, so no tail can keep it. R2-19-6 named the tail-starts-inside case, and that case is fixed for a
  plain fence.

## Tests run

The four changed test files at `8cc25b25`: `85 passed`. I did not re-run the full suite, the design
checks, the installer tests or the UAT; the builder's claim for those is unverified here.

## Blocking

None by the severity rule. The leader should treat **M1** and **M3** as required fixes: each is a
defect in a fix that this round made or left, not a pre-existing edge. M2 and M4 need a decision
(fix, or record in `deferred-work.md`). L1 and L2 are cheap and belong with M1's fix.

## Verdict

**PASS — no high.** Three medium (M1, M2, M3) and three low (M4, L1, L2). The AC-2 main path holds;
the remaining false passes are parser shapes the round-2 rule over-broadened or the cut still splits.
