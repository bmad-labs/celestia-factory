# Review round 1 — Blind Hunter, Story 9.9

- Object: `git diff af9112dc..87459f9c` on `feat/9-9-small-failures-speak-once`
- Story: `epics.md:2424-2442`, CAP-9 (FR-27). Model: deepseek-v4.1-flash, effort high.
- Session: `review-blind-hunter-r1-s9-9`. Lens: Blind Hunter only. No editing.
- Tests re-run: the six touched test modules, `390 passed` in 4 min 14 s.

Counts: **0 high, 5 medium, 5 low**.

## Medium

### M1. The destructive keys come before the record, so a failed append loses the text

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:110-119`

```python
        self._tmux.press_key(entry.window_id, "Escape")
        self._tmux.clear_line(entry.window_id)
        record = Record.create(
...
        self._records.append(inbox_log(agent_id), record)
```

What is wrong: AC 9.9-4 says the cleared text must be in a record *so a destructive line cannot
fire later unseen*. Here the line is already cleared when `append` runs. `JsonlRecordRepository`
can raise (`CF305` lock wait, `OSError`, schema refusal). The CLI then exits with a `CF` code, the
draft is gone, and no record holds it. A `clear_line` failure after `Escape` has the same shape.
The docstring at line 92 ("then record exactly the text that was there") does not hold on a failed
write.

Smallest fix: swap the order. Read `text`, append the `hold.draft-cleared` record, then press
`Escape` and `C-u`. The record is the safety artifact; the keys are recoverable by a retry with the
same request id.

### M2. `prompt_line_text` records Claude Code's grey hint as the cleared draft

`runtime/celestia/shared/domain/rules/prompt_draft.py:43`

```python
    return "".join(token for token, is_escape in _tokens(line) if not is_escape).strip()
```

What is wrong: `prompt_has_draft` walks `_next_hint` to tell a hint span from typed text. This new
function drops every escape and keeps every visible run, so the hint is kept as text. Measured:

```text
prompt_line_text('❯ \x1b[2mAsk Claude to build a feature…\x1b[0m') -> 'Ask Claude to build a feature…'
prompt_line_text('❯ \x1b[2mhint\x1b[0m fix it')                    -> 'hint fix it'
```

So a clear on an empty prompt writes a record that claims the User's hint text was cleared, and a
line with a hint beside typed text records the hint too. No test calls `prompt_line_text`; the use
case test uses `FakeTmux(prompt="❯ delete …")`, which has no hint.

Smallest fix: reuse `_next_hint` and keep only runs outside a hint span; return `""` when the line
is hint-only. Add the `DIM_HINT` and `GREY_HINT` fixtures from `test_prompt_draft.py`.

### M3. `control.status` now carries `ended` outside its declared contract, and no test can see it

`runtime/celestia/modules/control/models/presenters/status_presenter.py:71` and
`designs/03-ingress-api/_api.json:4725`

```python
            "ended": [step.to_data() for step in self.ended],
```

```json
      "additionalProperties": false
```

What is wrong: the published output schema for `control.status` lists no `ended`, and
`designs/03-ingress-api/rpc/control.status.md` does not name it. The field is emitted on **every**
answer, running included, so a client that validates the answer against the contract rejects it.
Worse for this review: nothing validates the presenter against `_api.json`, so a wrong shape
(a string list, `agent` instead of `name`, a reason enum) passes all tests. The spec records the
gap as a design finding "outside this Story", but the code ships before the correction.

Smallest fix: do not close the Story until the design correction lands (add `ended` to
`_api.json` and `rpc/control.status.md`, re-run `tools/render_api.py`, via `bmad-correct-course`),
and add one test that validates `StatusPresenter.to_data()` against the generated schema so the
next drift fails.

### M4. `board_is_missing` accepts any `HTTP 404`, so a wrong fault asks the User to create a project

`runtime/celestia/shared/domain/rules/board.py:26`

```python
_MISSING_BOARD = re.compile(r"could not resolve to a projectv2|http 404", re.IGNORECASE)
```

What is wrong: `SyncBoardHandler.execute` catches a `FactoryError` from the whole `_sync`, not only
`board_read`. A 404 from an unreadable owner, a missing repo, or an issue write matches the second
alternative and writes "Project N does not exist; create it …". The `HTTP 404` branch has no test;
the fixture uses only the GraphQL sentence.

Smallest fix: keep `could not resolve to a projectv2` and, if the 404 form is needed, require a
project context (for example `project` within the same message). Add a test for the 404 shape the
adapter really prints.

### M5. The two new idempotency tests run against fakes that drop the real store's content rule

`runtime/celestia/modules/control/usecases/fakes.py:307` and
`runtime/celestia/modules/publishing/commands/handlers/test_sync_board_handler.py:232`

```python
            return first
```

What is wrong: the real `JsonlRecordRepository.append` returns the first record only when
`first.same_content(record)`; otherwise it refuses with `CF104`. Both new fakes return the first
record for the request id alone. So:
- the board notice could carry a varying field (a time, the GitHub message) and the "one item"
  test still passes while production writes a warning on every sync;
- `runner:hold:draft-cleared:<agent>:<second>` has 1-second granularity. A same-second retry with
  different text raises `CF104` in production after the keys were sent. No test can see it.

The control module now holds a second, weaker `FakeRecords` while
`celestia.modules.sessions.usecases.fakes.FakeRecords` already models the contract.

Smallest fix: delete the new control fake and use the sessions `FakeRecords`, or use the real
`JsonlRecordRepository` in both tests. Add one control test where the second call in the same
second reads a different text.

## Low

### L1. A step marked `DONE` without a termination is reported as "ended (stop)"

`runtime/celestia/modules/control/usecases/get_status_usecase.py:128`

```python
        if step.phase is ShutdownPhase.DONE
```

`AdvanceStopUseCase.execute` marks a step `DONE` when its registry entry is already gone
(`advance_stop_usecase.py:75-80`). That step has `term_at is None` and keeps `end_reason="stop"`,
so `celestia stop` says "X was ended (stop)" for a session the stop never signalled. The branch is
defensive and rare, but the sentence is false when it fires.

Smallest fix: require `step.term_at is not None` before listing a step. Add a case with a `DONE`
step and no `term_at`.

### L2. A stop that hits its wait limit prints none of the Agents it already ended

`runtime/celestia/shared/transports/cli/runner_commands.py:257-260`

```python
    if stopped is None:
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _limit_message(watch.limit, names))
    for line in _ended_lines(stopped):
```

What is wrong: on timeout the function returns before the ended loop, although earlier steps reached
`DONE`. The User gets the limit message and never learns which Agents ended. AC 9.9-3 is about
"every Agent it terminated", which the timeout case drops.

Smallest fix: return the last healthy status answer from `_wait_until_stopped` with the failure and
print its `ended` list before the failure line. Add a test for the timeout path.

### L3. The ended sentences live only on stderr, and the response summary does not name the Agents

`runtime/celestia/shared/transports/cli/runner_commands.py:259-260` with `_report_progress` at 226-232

```python
    for line in _ended_lines(stopped):
        report(line)
```

`report` defaults to `_report_progress`, which writes to `sys.stderr`. `celestia stop 2>/dev/null`
prints only "Stopped. No Agent runs."; the `summary` field never names an Agent. AC 9.9-3 says "the
summary names every Agent". A terminal User sees the lines; a redirected one does not.

Smallest fix: either accept it in writing (progress is stderr by 9.8) or put the sentences in the
final summary before the terminal sentence while keeping the last line unchanged.

### L4. UAT scenario 1 depends on a Story it does not establish

`tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md:59,66`

```text
**Given** a court whose plan on `staging` holds the approved unit and no Story `9-99`
**When** the PO merges a Plan PR that adds Story `9-99` with `depends_on: [9-98]`
```

`plan_check.py:54-56` refuses a dependency the plan does not list. If `9-98` is not on `staging`,
the Plan PR never merges and the case fails on the harness, not the product. The Given names only
the absence of `9-99`.

Smallest fix: state that `9-98` is on `staging` and ordered before `9-99`.

### L5. UAT scenario 2 does not assert the order it claims

`tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md:105-112`

```text
**Then** the output names the ended Agent and its reason before `Stopped. No Agent runs.`
grep -n 'Stopped. No Agent runs.' "$RUN_DIR/evidence/tc-9901-s2-stop.log"
```

The case greps both lines and never compares their line numbers, so an implementation that prints
"Stopped. No Agent runs." first passes. The same weakness is in the unit test: `stop` never prints
the summary, so no test pins the order.

Smallest fix: compare the two `grep -n` line numbers in the case; in the unit test assert that the
caller's write of the summary happens after `stop` returns (or add a small function that renders
both in order and test it).

## What a wrong implementation could still pass

| AC | Passes a wrong build because |
| --- | --- |
| 9.9-1 dependency diff | The logic is sound: `is_new` is keyed on Story absence from the base, and both variants (skip all empty `before`, or report "gained") fail a test. The key still digests `before`, so a later change re-keys and removes the old row. No finding. |
| 9.9-2 board item | A notice whose fields vary per sync passes (M5). A 404 that is not the board passes (M4). |
| 9.9-3 ended agents | A `DONE` step with no termination passes (L1). A timeout drops the names (L2). An order violation passes (L5). A record shape no client reads passes (M3). |
| 9.9-4 cleared draft | A hint recorded as text passes (M2). A failed append after the clear passes (M1). A same-second `CF104` path is invisible (M5). |

## Clean

- `changed_dependencies` (`plan_change.py:102-113`) is correct for the previous-revision rule, and
  the same flag flows through `_reconcile_merged_dependencies`.
- `_reconcile_dependencies` keeps the key digest on `before`, so the remove loop still drops the old
  key for an existing Story.
- `control.hold` request, `hold.draft-cleared` schema and `inbox` catalog already match the design;
  the only contract drift is `control.status` (M3).
- `hold --clear-draft` sends no `hold` field alone; `--off --clear-draft` sends both. The idle and
  stop-in-flight refusals run before any key. Registry status lags one tick, so an Agent that started
  a turn in the last tick can still be treated as idle; the guard itself matches RD-2.
- The record carries `session_id` and a 4000-character cut, and the repository schema agrees.
