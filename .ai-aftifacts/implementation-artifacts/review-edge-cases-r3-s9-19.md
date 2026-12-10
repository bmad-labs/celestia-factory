# Review — Edge Cases Hunter, Story 9.19, round 3

- Story: 9.19 "Every turn ends with an outcome" (`spec-9-19-every-turn-ends-with-an-outcome.md`).
- Diff: `0e4234ad...ea4ca7e0` (fix round 2), docs head `8cc25b25`, branch `feat/epic-9-reliability`.
- Read at `8cc25b25`. No edits. One probe in `/tmp`, removed. No claims file named.
- Scope: the round-2 rows only. G1/G2 deliberate.
- Context read: `triage-9-19-r2.md`, `report-builder-9-19-fix2.md`, `review-edge-cases-r2-s9-19.md`.

## Verdict

**No high finding.** 4 medium, 1 low.

R2-19-1, R2-19-5 and R2-19-7 hold. R2-19-2, R2-19-3, R2-19-4 and R2-19-6 are
incomplete at one named corner each. Every medium is an AC 2 false pass or a false block
in `user_question.py`, or a fail-open read in the turn check.

Counts: high 0 · medium 4 · low 1. The four changed test files pass: `85 passed` in 0.16 s.

## Findings

```json
[
  {
    "id": "EC3-1",
    "severity": "medium",
    "location": "runtime/celestia/shared/domain/rules/user_question.py:27,44,92",
    "trigger_condition": "an ATX heading closes with `##`, as GFM allows: `## Ready to merge? ##`",
    "guard_snippet": "strip the closing sequence: `_HEADING_CLOSE = re.compile(r\"\\s*#+\\s*$\")` after `_HEADING.sub`",
    "potential_consequence": "AC 2 misses the heading question; the stop is allowed"
  },
  {
    "id": "EC3-2",
    "severity": "medium",
    "location": "runtime/celestia/shared/domain/rules/user_question.py:28,31,88,90",
    "trigger_condition": "a footnote continuation is indented 0-3 spaces, a legal lazy continuation",
    "guard_snippet": "on a footnote line, skip following non-blank lines as one block; do not require 4 spaces",
    "potential_consequence": "the continuation becomes the last paragraph, so the question is missed"
  },
  {
    "id": "EC3-3",
    "severity": "medium",
    "location": "runtime/celestia/shared/domain/rules/user_question.py:90",
    "trigger_condition": "the last question line holds a pipe: `Should I pipe the output | head?`",
    "guard_snippet": "drop a pipe line only as a table row or separator, or when a delimiter row precedes it",
    "potential_consequence": "AC 2 misses a prose question that contains a pipe; the stop is allowed"
  },
  {
    "id": "EC3-4",
    "severity": "medium",
    "location": "runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:123",
    "trigger_condition": "escalations.jsonl holds valid JSON that is not an object: `[]`, `null`, `\"x\"`",
    "guard_snippet": "except (FactoryError, OSError, KeyError, TypeError, ValueError)",
    "potential_consequence": "TypeError escapes; the hook answers UNKNOWN and fails open, allowing the question"
  },
  {
    "id": "EC3-5",
    "severity": "low",
    "location": "runtime/celestia/shared/domain/rules/user_question.py:47-74",
    "trigger_condition": "the 20000-char cut starts inside an unterminated `~~~` fence",
    "guard_snippet": "when inside a fence and no closing marker follows, return \"\"; match marker type and length",
    "potential_consequence": "code text is read as prose, so a clean turn is blocked with a question reason"
  }
]
```

### EC3-1 — the heading fix strips only the opening marks (probe)

`_HEADING` (`:27`) removes `^#{1,6}\s*` and `:92` keeps the rest. `_TRAILING` (`:24`) has no `#`.
Probe:

```
"## Ready to merge? ##"  -> False   (expected True)
```

`## Should I park it? ##` returns True only because `should i` matches first. A bare `?` question
with the optional GFM closing sequence is missed. R2-19-2 required "strip the `#` markers"; the
closing ones are markers too.

### EC3-2 — a footnote's continuation needs 4 spaces, not 0-3 (probe)

`:90` drops the `[^1]:` line only. `:88` drops a following line only at 4+ spaces or a tab. A lazy
continuation is part of the footnote paragraph in CommonMark. Probes:

```
question + "[^1]: note" + 4-space continuation  -> True   (fixed)
question + "[^1]: note" + 2-space continuation  -> False  (expected True)
question + "[^1]: note" + plain continuation    -> False  (expected True)
```

The continuation becomes the last paragraph, so AC 2 lets the silent stop through.

### EC3-3 — any line with a pipe is dropped, not just a table row (probe)

`:90` tests `"|" in stripped`, so prose with one pipe is dropped as a table. Probe:

```
"Should I pipe the output | head?"  -> False
```

The pipe is legal in prose and in inline code. R2-19-3 said "table rows and separators"; this guard
is wider. A space-aligned table with no pipe is not Markdown, so its Python result (`False`) matches
the spec's last-paragraph rule; the defect is the over-broad drop above.

### EC3-4 — the escalation guard misses a non-object JSON line (probe)

`Record.from_dict` raises `KeyError` for a line without the envelope (caught), and `TypeError` for a
line that is not a mapping. `_read_records` appends that call outside its JSON `try`, so the error
reaches `_escalated`. Probes:

```
Record.from_dict([])    -> TypeError
Record.from_dict("x")   -> TypeError
Record.from_dict(None)  -> TypeError
```

The catch at `:123` names `KeyError`, not `TypeError`. The RPC turns the fault into `UNKNOWN`, and
the hook allows. R2-19-4 said "catch the read fault"; a non-object line is a read fault. The test
`BrokenEscalations` raises `ValueError` only, so the gap is untested.

### EC3-5 — the cut cannot recover a fence it never sees closed (probe)

`_inside_fence` sees the odd prefix; `_after_next_fence` finds no marker and returns `start`, so the
tail begins inside the block with `fence = None`. Probe (26000+ chars, opening `~~~`, no close):

```
tail of 20000 chars -> asks_the_user True   (code line `# should i retry`)
```

The code line is read as prose and blocks a turn that asks nothing. The same helper counts any
marker, so a `~~~` line inside a closed ``` block flips the parity and the reverse happens: a real
question after the split fence is missed. Both need the marker type and the unclosed case handled.
Narrow: it needs a >20000-char message. Low, like the round-2 cut finding.

## Corners checked

| Corner | Result |
| --- | --- |
| `/clear` with an outcome after the clear | PASS. The rebind writes `last_stop_at = clear time`, `last_outcome_at = None`; a later outcome is `> since`, so the stop allows. Register test asserts `(0, NOW, None)` |
| Heading with a trailing `#` | FAIL. EC3-1 |
| Table with no pipes | PASS/NA. Not GFM; the block reads as prose by AC 2. The over-broad pipe drop is EC3-3 |
| Footnote followed by indented prose | PASS at 4 spaces; FAIL at 0-3 spaces. EC3-2 |
| Unterminated `~~~` at the tail cut | FAIL. EC3-5 |
| Corrupt escalation log, DM owns the question | PASS for a missing envelope (`KeyError`); FAIL for a non-object line (`TypeError`). EC3-4 |
| Registry changes between the entry and the rows | PASS. One `sessions()` read; `_rows` takes the entry snapshot. `CountingRegistry.reads == 1` |
| Eighth block with 20 rows | PASS. `rows` reused when built; `unsettled_reason` shows the first 5, under 600 |
| Message that is only a fence | PASS. `"```\n```"`, `"~~~"` -> no question |
| Heading that is only `#` | PASS. Empty after the marker strip; the prior prose paragraph is read |
| Inline quotes in the same paragraph | PASS. `"Should I park it?"` inside the paragraph does not count; the same paragraph's own question does |
| Question reason per Role | PASS. Escalation named only for DM, Review Lead, Operations Director |
| Pre-clear Escalation | PASS. Blocks a post-clear question; a post-clear Escalation allows it |

## Deletion check

- `_is_prose` and `may_escalate` are gone; no orphan. `COMMANDS` still serves `outcome_commands`
  (`turn_outcome.py:59`), and no caller imports `turn_outcome.may_escalate`.
- The removed `[:MESSAGE_LIMIT]` slicing is replaced by `cut_for_turn` in both request models; EC3-5
  is the remaining behavior gap, not an orphan.
- No new dead code from the fix.

## Claim check

No claims file named. The builder report was context only; its claims were not used as input.

## Not verified

- UAT `TC-9.19-01` is not run. The 10 s Stop budget and the real-socket block remain unproven on
  `factory-lab`.
- Claude Code 2.1.308 behaviour (`--disallowedTools`, the 8-continuation cap) was not re-probed.
