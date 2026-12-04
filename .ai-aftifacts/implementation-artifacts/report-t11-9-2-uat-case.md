# T11 — TC-2.1-03 case repair for CAP-2

Round 1 triage item T11. Owner: verifier `verifier-9-2` as case owner. Case edit only. No UAT was run.

Rule that decides the case: `designs/03-ingress-api/agent-commands.md:12` and CAP-2
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:44-51`) — with any flag, stdin is not read; with no
flag, stdin is read only when input is ready at once.

## Changed

| File | Line | Change |
| --- | --- | --- |
| `tests/uat/testcases/TC-2.1-03-input-and-holdout-refusals.md` | 3-10 | Header states the new rule; `Status` becomes NOT RUN since the rule change, naming the last PASS run and the old rule |
| same | 23 | Case title: "a stdin object over flags" → "a stdin object ignored under flags" |
| same | 37-39 | Same pipe and same flags; evidence file renamed `tc-2103-stdin-wins.json` → `tc-2103-stdin-ignored.json` |
| same | 51 | The `**And**` line: the flags answer the call and exit 0; stdin holds `record: 'nope'`, so a read would have refused `CF101` |
| same | 61-73 | Observed table kept as the 2026-11-01 run under the old rule, with one sentence saying the second row must now answer `CF000` |
| `tests/uat/test-plan.md` | 371 | Row expected result: `CF101` naming the field, a stdin object ignored under flags, `CF103` for the holdout; status `PASS` → `NOT RUN` |
| `tests/uat/test-plan.md` | 696-699 | Environment note: TC-2.1-03's flags call now reaches the handler, so it needs a runner that carries `agent.records.tail` |

Unchanged: the Given/When/Then structure, priority `Critical`, the four commands' shape, `$FACTORY_HOME`
and `$RUN_DIR` paths, the design ref, the cleanup block. Every `**Given**`/`**When**`/`**Then**`/`**And**`
line still ends with two spaces.

## Why the new assertion is true

`records tail --record diary` with the caller bound as `po` resolves the path from the session's agent id,
and a missing diary file yields `RecordsPresenter.of_records([], "No records")` — `{"status": "ok", "code":
"CF000", …}`, exit 0 (`tail_records_usecase.py:28-33`, `records_presenter.py:9`). The verify line asserts
`code: CF000` and `exit=0` and not the message, so it holds whether or not a `po` diary exists. The stdin
object is `{"record": "nope", "n": 1}`; a read of it gives `CF101` naming `record: 'nope'`
(`agent_command.py:66-69`), so a `CF000` answer proves the stdin was not read.

## Open item for correct-course

`epics.md:883` still states the old rule:

> **Then** it is one JSON object on stdin or flags (`--<field>`, `_` as `-`), stdin wins when both are
> given, and a schema mismatch is refused with `CF101` naming the field

Story 2.1 AC3 contradicts `designs/03-ingress-api/agent-commands.md:12` and CAP-2. It needs a
`bmad-correct-course` clause to replace "stdin wins when both are given" with the CAP-2 rule. `epics.md`
was not edited here.

## Not checked

- The case was not run. Its new expected result is reasoned from the code paths above, not observed.
- `tests/uat/run/*/evidence/` holds four old skill captures that print "stdin wins when you give both"
  (e.g. `tests/uat/run/2026-11-08-02/evidence/tc-7602-installed-skill.md:374`). They are history of past
  runs; no current source under `skills/`, `bmad-custom/`, `installer/` or `runtime/` carries the sentence.
- The case now needs a runner built after Story 2.3; on a 2.1-era runner the second command answers
  `-32601`. Recorded in the plan's environment note.
