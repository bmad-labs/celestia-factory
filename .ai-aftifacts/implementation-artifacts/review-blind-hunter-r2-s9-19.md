# Blind Hunter review — Story 9.19, round 2

Story: 9.19 Every turn ends with an outcome.
Fix diff: `ee46e3b5...74e0235e` (code). Docs head: `0e4234ad`.
Branch: `feat/epic-9-reliability`. Every file read at `0e4234ad`.
Lens: Blind Hunter (`bmad-code-review`). Reviewer: deepseek-v4.1-flash, effort high. Date: 2026-12-07.

Scope: the round-1 rows only. G1/G2 are deliberate design drift and are not reported.

## Finding floor

Fix diff: 59,200 bytes = 57.8 kB. `sqrt(57.8) = 7.6`, `floor = 7`. Found 7.

## Findings

### H1 — HIGH — a `/clear` widens the AC-2 escalation window to the original session start

`runtime/celestia/modules/sessions/usecases/register_session_start_usecase.py:65-75`

```python
replace(
    bound,
    session_id=request.session_id,
    ...
    last_stop_at=None,
    last_outcome_at=None,
    turn_blocks=0,
)
```

The rebind keeps `bound.started_at`, which is the **process** start. The check then reads the turn start as
`since = entry.last_stop_at or entry.started_at`
(`check_turn_outcome_usecase.py:75`). Before the fix the rebind kept `last_stop_at`, so `since` was the last
stop. Now `since` is the original launch time. `_escalated` (`:115-120`) accepts any `escalation.opened`
record with `time > since`. An Escalation the same Agent opened **before** the `/clear`, in an earlier turn,
therefore allows a `question` in the new turn. AC 2 says the record must be "in the turn".

Probe over the real `CheckTurnOutcomeUseCase` with `started_at = 2026-12-01T09:00Z`, an Escalation at
`2026-12-06T02:00Z`, `/clear` at `02:40Z`, outcome at `02:41Z`, message "Should I park todo-cli.1?":

```
last_stop_at=None        -> {}                       (allow)
last_stop_at=02:40Z      -> {"decision": "block", "reason": "This turn asks ..."}   (block)
```

`test_should_clear_the_turn_blocks_when_a_clear_report_rebinds_the_session`
(`test_register_session_start_usecase.py:124-153`) pins `last_stop_at is None`, so no test can catch it.
A `resume` is safe: the launcher saves a fresh `Session` with `started_at=now` (`launch_session_handler.py:157-168`).
The `/clear` rebind has no launch.

Fix: on the rebind set `last_stop_at=self._now()` and keep `last_outcome_at=None`, or reset `started_at`;
then assert a pre-clear Escalation still blocks.

### M1 — MEDIUM — `_is_prose` drops a heading that holds the question

`runtime/celestia/shared/domain/rules/user_question.py:59-68`

```python
return not stripped.startswith("#")
```

The round-1 fix (EC F3) required dropping trailing blocks that hold **no prose**. A heading line holds prose.
The rule now drops every line that starts with `#`. Before the fix the last paragraph was read whole, so a
heading question was caught. Probe:

```
"## Should I park it?"   old=True  new=False
"# Should I park it?"    old=True  new=False
"#### Should I close the run?" old=True new=False
```

A turn that ends with "## Should I park it?" now passes the question check. This is a new false pass on AC 2,
not a reopened round-1 row.

Fix: keep a heading whose text ends with `?` or holds a phrase; drop a heading only when prose follows it in
the block.

### L1 — LOW — the tail cut can invert a fence and lose a question the head cut kept

`runtime/celestia/modules/guarding/models/requests/report_stop_request.py:46`
`runtime/celestia/modules/sessions/models/requests/check_turn_outcome_request.py:39`

`_last_paragraph` toggles on a line that starts with ```. When `message[-20000:]` starts **inside** a
>20,000-char fenced block, the closing fence is read as an opening fence and everything after it is dropped.
Probe with `"Should I park it?\n\n```\n" + "x"*21000 + "\n```"`:

```
whole=True  head-cut=True (old)  tail-cut=False (new)
```

The common order (log, then question) is fixed. This order regressed. Fix: drop a leading unterminated fence
before parsing, or parse the full message and cut only the stored field.

### L2 — LOW — `_escalated` reads the log without the guard the old reader had

`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:115-120`

```python
return escalation_opened_since(self._records.records(path), entry.agent_id, since)
```

`records()` calls `Record.from_dict`, which raises `KeyError` on a line with a missing envelope field, and
`read_bytes` can raise `OSError`. `execute` has no catch, so the RPC answers not-ok and `ReportStopUseCase`
allows. The old `read_obligation_logs` swallowed that fault per file and returned `[]`, so the turn blocked.
On a corrupted `escalations.jsonl` a pane question now passes. Fix: reuse the guarded reader, or catch
`(FactoryError, OSError, KeyError, ValueError)` here too.

### L3 — LOW — `if not rows` cannot tell "not built" from "empty"

`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:93-94`

```python
if not rows:
    rows = self._rows(entry, sessions)
```

On the no-outcome path `rows` is already built. When the Agent owns no open row it is empty, so the eighth
block builds the full eleven-family projection a second time (and can log the fault warning twice). Use a
sentinel (`rows: tuple[Obligation, ...] | None`) so only the question path builds late.

### L4 — LOW — two `may_escalate` rules can drift and re-open round-1 F3

`runtime/celestia/shared/domain/rules/turn_outcome.py:64-67`
`runtime/celestia/shared/domain/rules/escalation.py:62-64`

`turn_outcome.may_escalate` reads `COMMANDS[...]["roles"]`; the runner refuses `celestia escalation open` by
`ESCALATION_ROLES` (`open_escalation_usecase.py:61`). The two lists agree today. A later catalog render or a
hand edit of `ESCALATION_ROLES` breaks the agreement, and the reason names a command the runner refuses —
the exact round-1 F3 defect. Fix: one rule; call `escalation.may_escalate`.

### L5 — LOW — the round-1 row fixed only the trailing-block half of the fence finding

`runtime/celestia/shared/domain/rules/user_question.py:44-48`

The fence toggle handles ``` only; `~~~`, 4-space indented code and an inline quoted span still count. Probe:

```
"~~~\nShould I park it?\n~~~"                    asks=True
"    Should I park it?"                          asks=True
'I answered: "Should I park it?" is not a question for me.'  asks=True
```

Spec AC 2 says a question inside a fenced block does not count. Round-1 row R1-19-8 named only the trailing
block, so this is the incomplete-fix case, not a new defect. Fix: treat `~~~` as a fence, drop indented code,
and strip inline quoted spans.

## Verified — the fixes that hold

- **Reason assembler.** Closing clause is composed first and always survives. Probe at five legal
  200-character summaries: `len 1746-1852 <= 2000`, `celestia turn done`, `--reason` and `Decide the next step`
  present for all seven Roles. The rows are cut per `width`; 8 rows give `and 3 more`; the budget overcounts the
  newlines by one, so the total stays under 2000. `test_should_stay_within_the_schema_limit`
  (`test_turn_outcome.py:128-139`) now asserts the clause. No disagreement with AC 1.
- **Tail cut.** A 26,028-character message that ends in a question keeps its last 20,000 characters and blocks;
  `test_should_cut_the_last_message_to_its_tail...` asserts the retained tail.
- **Per-Role question reason.** DM, Review Lead and Operations Director name `celestia escalation open`; the PO,
  Architect, Dev and Validator do not. `may_escalate` matches `ESCALATION_ROLES` for all seven Roles.
- **Conditional log read.** The allow path calls neither `records` nor `log_paths` (`ReadingRecords.reads == 0`);
  a question reads `escalations.jsonl` only; the rows are built on a block and on the eighth block.
- **Millisecond registry.** `_moment` writes `timespec="milliseconds"` for the turn moments only; `_date` keeps
  seconds for `started_at`/`updated_at`. The same-second outcome test passes over the real repository; the
  pre-stop Escalation test blocks.
- **SessionStart reset.** `startup`/`resume` clear the three turn fields; `compact` keeps them. The normal
  resume path refreshes `started_at` at launch, so the escalation window is correct there.
- **One registry read.** `execute` reads `self._registry.sessions()` once and passes the tuple to `_entry` and
  `_rows`.
- **Fault order.** A turn-check fault allows without the Dev `hook.stop` read; the test asserts one call. The
  docstring says the read waits for the next contract-allowed stop.
- **No round-1 defect reopened.** F1, F2, F3, F4, F5, F6, F7, F10, F11, F12 and F14 hold. F9 and F13 stay in
  `deferred-work.md`.

## Blocking

- H1. A reachable `/clear` lets a pane question pass on an Escalation from an earlier turn. AC 2 broken.

## Verdict

**FAIL — round 2.** One high (H1). Fix H1 before merge. M1 is a strong recommendation. L1-L5 are not blocking.
