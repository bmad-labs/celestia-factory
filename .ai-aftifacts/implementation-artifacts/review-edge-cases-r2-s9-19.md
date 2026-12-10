# Review — Edge Cases Hunter, Story 9.19, round 2

- Story: 9.19 "Every turn ends with an outcome" (`spec-9-19-every-turn-ends-with-an-outcome.md`).
- Diff: `ee46e3b5...74e0235e` (fix), docs head `0e4234ad`, branch `feat/epic-9-reliability`.
- Read at `0e4234ad`. No edits. Probes in `/tmp`, removed.
- Scope: the round-1 rows only. Repeat an old finding only when its fix is wrong or incomplete. G1/G2 are deliberate.
- Context read: `triage-9-19-r1.md`, `report-builder-9-19-fix1.md`, `review-edge-cases-r1-s9-19.md`,
  `review-blind-hunter-r1-s9-19.md`, `spec-9-19-every-turn-ends-with-an-outcome.md`.

## Verdict

**No high finding.** 2 medium, 2 low.

R1-19-1, R1-19-3 (main shape), R1-19-4, R1-19-5, R1-19-7, R1-19-14, R1-19-18 and R1-19-19 hold.
The two medium findings are incomplete repairs of R1-19-8 (`user_question.py`): a trailing code block
written as `~~~` or with four-space indentation, and a trailing table without outer pipes or a footnote
with a continuation line, still hide a pane question. Both are AC 2 false passes.

Counts: high 0 · medium 2 · low 2.

## Findings

```json
[
  {
    "id": "EC2-1",
    "severity": "medium",
    "location": "runtime/celestia/shared/domain/rules/user_question.py:44-49,59-68",
    "trigger_condition": "a question sits before a trailing ~~~ fence or an indented code block",
    "guard_snippet": "toggle the fence on ``` or ~~~ and on a 4-space-indented run; skip their lines",
    "potential_consequence": "AC 2 misses the question; a fence ending in '?' blocks a clean turn"
  },
  {
    "id": "EC2-2",
    "severity": "medium",
    "location": "runtime/celestia/shared/domain/rules/user_question.py:59-68",
    "trigger_condition": "a trailing table without outer pipes, or a footnote with an indented continuation",
    "guard_snippet": "drop a line with a pipe or a table rule; drop the whole footnote block, continuation too",
    "potential_consequence": "the question before the block is missed, so the stop is allowed"
  },
  {
    "id": "EC2-3",
    "severity": "low",
    "location": "runtime/celestia/modules/sessions/models/requests/check_turn_outcome_request.py:39; runtime/celestia/modules/guarding/models/requests/report_stop_request.py:46",
    "trigger_condition": "the 20000-char tail cut starts inside a ``` fence and a question follows the close",
    "guard_snippet": "count fences in the dropped prefix; when odd, start the tail after the next closing fence",
    "potential_consequence": "the fence state flips, so the question after it is skipped and the stop is allowed"
  },
  {
    "id": "EC2-4",
    "severity": "low",
    "location": "runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:115-120",
    "trigger_condition": "the escalations log raises while a question turn has an outcome",
    "guard_snippet": "catch FactoryError, OSError, KeyError and ValueError; warn; treat as not escalated",
    "potential_consequence": "the call fails open, so a pane question is allowed on a corrupt log"
  }
]
```

### EC2-1 — `~~~` and indented code blocks are prose to the filter (probe)

`_last_paragraph` toggles only on `line.lstrip().startswith("```")` (`user_question.py:45`). `_is_prose`
does not know a code block. Probes through the rule:

```
question then ~~~ fence      -> False   (expected True)
question then indented code  -> False   (expected True)
Done. \n\n ~~~ Should I wait? ~~~ -> True (expected False)
Done. \n\n     should i retry     -> True (expected False)
```

Both shapes are legal Markdown code blocks, and AC 2 says the paragraph is read "with code fences ...
removed". A model that closes a turn with a shell snippet after its question is missed. A fence that holds
"should i" or a code line ending in `?` blocks a clean turn.

### EC2-2 — a trailing block that keeps one prose line hides the question (probe)

`_is_prose` drops a footnote only by its first line (`_FOOTNOTE`, `:64`) and a table only when the line
starts **and** ends with `|` (`:66`). Probes:

```
question then footnote+continuation -> False   [^1]: note / 4-space "continued"
question then pipe-less table       -> False   a | b / -- | -- / 1 | 2
question then |table|               -> True    (fixed)
question then single-line footnote  -> True    (fixed)
```

The continuation line and the pipe-less row are valid GFM (outer pipes are optional). The block becomes
the last paragraph, so `asks_the_user` returns False and AC 2 lets the silent stop through.

### EC2-3 — the tail cut can land inside a fence (probe)

`message[-MESSAGE_LIMIT:]` keeps the tail, but `_last_paragraph` starts with `fenced = False`. When the
dropped 6000-char prefix held the opening ``` fence, the first closing fence in the tail flips the scanner
to "inside a fence" and every line after it is skipped. Probe through `CheckTurnOutcomeRequest.from_params`:

```
"x"*1000 + "```" + "y"*25000 + "```" + QUESTION   total 26066, tail 20000 -> False (expected True)
```

Narrow: it needs a >20000-char message whose code block spans the cut. The consequence is an AC 2 miss,
not a crash.

### EC2-4 — the escalations read lost its fault guard (deletion)

Round 1 read every log through `read_obligation_logs`, which catches `(FactoryError, OSError, KeyError,
ValueError)` per path and returns `[]`. The fix moved the question read to `_escalated`
(`check_turn_outcome_usecase.py:115-120`) with no `try`:

```python
return escalation_opened_since(self._records.records(path), entry.agent_id, since)
```

A valid-JSON line that lacks the record envelope, or an unreadable file, raises (`Record.from_dict` →
`KeyError`; `read_bytes` → `OSError`). `RpcServer._dispatch` turns it into `UNKNOWN`, the hook sees a
non-`ok` answer and allows (fail-open). Before the fix the same fault counted as "not escalated" and
blocked the question. The safe action is to block; add the guard and one warning.

## Corners checked

| Corner | Result |
| --- | --- |
| Five 200-char rows | PASS. DM: 1642 chars, `celestia turn done` present, every key whole |
| 20 rows | PASS. 1654 chars; first 5 keys and `and 15 more` |
| Command list longer than the budget | Not reachable. Longest closing 485 (DM, 16 commands); budget ≥ 1485. 4000-case fuzz: worst 2000, `turn done` always present |
| 26000-char message ending in a question | PASS. Tail kept; blocks |
| Question reason for each Role | PASS. Escalation named only for DM, Review Lead, Operations Director |
| Allow path with a 10 s Stop budget | PASS. No log read; one registry read and one save. Spy test `reads == 0` |
| Same-second outcome and stop | PASS. Both stored at milliseconds; `.100` stop and `.900` outcome allow |
| Pre-stop Escalation | PASS. `.100` escalation, `.900` stop blocks the question |
| `/clear` and resume mid-turn | PASS. Both reset stop, outcome and blocks; `compact` keeps them |
| Trailing `---` / single footnote / table with outer pipes | PASS. Question found |
| Trailing table without outer pipes | FAIL. EC2-2 |
| Footnote with a continuation line | FAIL. EC2-2 |
| Trailing `~~~` fence / indented code block | FAIL. EC2-1 |
| Unparseable `last_stop_at` | PASS. One warning, `started_at` fallback; `caplog` test |
| Turn-check fault with a Dev | PASS. One call, allow; `hook.stop` skipped (spec order) |
| Non-Dev Stop with the runner up | PASS. `hook.turn-check` first, four fields, background count 1 |
| Tail cut landing inside a fence | FAIL. EC2-3 |
| Corrupt escalations log on the question path | FAIL. EC2-4 |

## Deletion check

- The removed final `[:REASON_LIMIT]` cut is replaced by the budgeted composition. The cap now rests on
  the command catalog: closing 485 + headline 28 + 2 < 2000 today. No current defect; note it if the
  generated list grows.
- `QUESTION_REASON` became `question_reason(role)`; the dropped Escalation sentence for the four Roles
  without `escalation.open` is the triage's required change.
- The removed `read_obligation_logs` fault handling is EC2-4.
- `_date` still writes `started_at` and `updated_at`; only the turn moments moved to `_moment`.

## Claim check

The builder's claim "Trailing Markdown blocks no longer hide a question" is **partly false**: EC2-1 and
EC2-2 are trailing Markdown blocks that still hide one. The other fix claims (clause first, tail cut,
milliseconds, Role-aware question reason, allow path silent, reset on startup/resume/clear, fault order)
match the code.

## Not verified

- UAT `TC-9.19-01` is not run. The 10 s Stop budget and the 02:41:02 block at the real socket remain
  unproven on `factory-lab`.
- Claude Code 2.1.308 behaviour (`--disallowedTools`, the 8-continuation cap) rests on the pre-build
  probes in the spec; this review did not repeat them.
