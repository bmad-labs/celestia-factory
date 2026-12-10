# Blind Hunter review — Story 9.19, round 1

Story: 9.19 Every turn ends with an outcome.
Diff: `216de3ea...4bc27640` (code). Docs head: `ee46e3b5`.
Branch: `feat/epic-9-reliability`. Every file read at `ee46e3b5`.
Lens: Blind Hunter (`bmad-code-review`). Reviewer: deepseek-v4.1-flash, effort high. Date: 2026-12-07.

G1/G2 are deliberately open. This review does not report them.

## Finding floor

Diff size: 113,437 bytes = 110.8 kB. `sqrt(110.8) = 10.5`, `floor = 10`, `+1 = 11`, `min(11, 10) = 10`.
Found 14.

## Findings

### F1 — HIGH — the 2000 cut removes the AC-1 closing clause

`runtime/celestia/shared/domain/rules/turn_outcome.py:90`

```python
return "\n".join(lines)[:REASON_LIMIT]
```

`_row_line` (`:106-109`) puts the unbounded `row.summary` in each line. `P_INBOX_ITEM.schema.json`
allows `summary` up to 200 characters. Five open rows with 200-character summaries are legal input.
Measured on the production rule:

```
len 2000, "celestia turn done" in reason: False, "Decide the next step" in reason: True
```

The cut keeps the rows and drops the tail. AC 1 (`epics.md:2660-2662`, spec AC 1) requires the reason
to name the Role's outcome commands and `celestia turn done`. The cut can remove both. The supporting
test `runtime/celestia/shared/domain/rules/test_turn_outcome.py:93`
`test_should_stay_within_the_schema_limit_when_many_rows_and_commands_are_named` asserts only
`len(result) <= REASON_LIMIT`, so it passes while the required clause is gone.

Fix: compose the closing clause first, then add row lines until the budget ends. Cut each summary,
or drop rows and raise the "and N more" count.

### F2 — MEDIUM — the 20000 cut keeps the head and drops the paragraph the question rule reads

`runtime/celestia/modules/guarding/models/requests/report_stop_request.py:46`
`runtime/celestia/modules/sessions/models/requests/check_turn_outcome_request.py:39`

```python
last_assistant_message=message[:MESSAGE_LIMIT] if isinstance(message, str) else "",
```

`asks_the_user` reads the **last** non-empty paragraph (`user_question.py:35-50`). `message[:20000]`
drops that paragraph when the message is longer. Measured with a 26,025-character message ending in
`"Should I park todo-cli.1?"`:

```
orig 26025 kept 20000 kept has question: False
rule on kept: False | rule on whole: True
```

So a long final message bypasses AC 2 without a fault. The test
`test_should_cut_the_last_message_and_count_the_background_tasks_when_the_input_is_read` asserts only
the length, never the retained text. Fix: keep the last `MESSAGE_LIMIT` characters, or send the last
paragraph beside the cut text.

### F3 — MEDIUM — the question reason names a command four Roles cannot call

`runtime/celestia/shared/domain/rules/turn_outcome.py:49-53`

```python
QUESTION_REASON = (
    f"{QUESTION_HEADLINE} The User reads only GitHub. Ask the Agent that owns the answer "
    "with SendMessage, or open an Escalation with celestia escalation open."
)
```

`agent.escalation.open` is granted to `delivery-manager`, `review-lead` and `operations-director` only
(`agent_command_catalog.py:663-668`). `may_escalate` refuses every other Role (`escalation.py:62-64`,
`ESCALATION_ROLES` at `:30`). The PO, Dev, Architect and Validator receive a block that orders a
command the runner refuses with `CF201` (`rpc_server.py:231-233`).

The no-outcome reason is Role-aware through `outcome_commands`; the question reason is not. The test
`test_should_block_a_user_question_when_no_escalation_opened_in_the_turn`
(`test_check_turn_outcome_usecase.py:179`) uses the DM, so the gap is invisible. The PO is the Role
that asked in its pane in the Story's own evidence (J6). Fix: build the question reason per Role, or
name the three Roles that can open an Escalation.

### F4 — MEDIUM — every Stop reads eleven log families and builds the full projection, also when neither is used

`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:76-78`

```python
logs = read_obligation_logs(self._records)
escalated = escalation_opened_since(logs.get(ESCALATIONS, ()), entry.agent_id, since)
rows = self._rows(entry, logs)
```

`_rows` runs `open_obligations` (`:115`). On the common allow path (an outcome, no question) `logs`,
`escalated` and `rows` are all unused. The check runs inside the hook's 2 s answer budget
(`HOOK_ANSWER_TIMEOUT`), and the plan names this read as the fail-open risk
(`plan-9-19.md:387-390`). Fix: read the escalation log only when `question` is true, and build rows
only on a block path.

### F5 — MEDIUM — AC 4's mechanism has no test; the named test is a false pass

`test_should_allow_the_stop_when_turn_done_was_the_outcome`
(`runtime/celestia/modules/sessions/usecases/test_check_turn_outcome_usecase.py:271`) sets
`last_outcome_at=NEWER_OUTCOME` by hand. It never calls `agent.turn.done`, `EndTurnUseCase`, or the
transport callback. The only transport test marks `agent.channel.post`
(`test_rpc_server.py:521`). So "`celestia turn done` → outcome marked → next check allows" (AC 4) is
never exercised end to end. The outcome **set** membership is tested (`test_turn_outcome.py:71-74`),
but not the marking. Fix: one socket-level test that calls `agent.turn.done` and then `hook.turn-check`.

### F6 — LOW — second-precision storage can make the outcome and the stop compare equal

`runtime/celestia/shared/files/repositories/json_registry_repository.py:153-154`

```python
def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
```

`last_stop_at` and `last_outcome_at` are written at second precision. The check uses a strict `>`
(`check_turn_outcome_use_case.py:74`). An outcome at `T.9` and an earlier allowed stop at `T.1` read
back equal, so the turn blocks although it has an outcome. Every test uses `FakeRegistry` with
full-precision datetimes, so no test can catch this. Fix: store milliseconds (the record `time`
already does), or compare with `>=` on a last-stop value moved only at the stop.

### F7 — LOW — `/clear` resets the blocks but keeps the old outcome marker

`runtime/celestia/modules/sessions/usecases/register_session_start_usecase.py:58-70` replaces the
session id and `turn_blocks=0` but keeps `last_stop_at` and `last_outcome_at`. The first turn after a
`/clear` can pass with no outcome when the old session's outcome is newer than its last stop.
D-19-5 says a `/clear` "starts a new turn". Fix: reset `last_outcome_at` (or set `last_stop_at`) on the
rebind.

### F8 — LOW — the question rule handles only ``` fences and `>` quotes

`runtime/celestia/shared/domain/rules/user_question.py:35-50` drops lines that start with `>` or
toggle on a line that starts with ```. Measured false positives:

```
tilde fence     True   ("~~~ ... Is the branch clean? ~~~")
inline quote    True   ("I answered: \"Should I park it?\" is not a question for me.")
indented code   True   ("    Is the branch clean?")
```

The design says "A question inside a quoted message or a fenced block does not count"
(`spec-9-19:155-156`). The tests pin only `>` and ```. Fix: strip `~~~` fences and indented code, and
strip inline quoted spans before the phrase test.

### F9 — LOW — `_background_count` and `_moment` are duplicated

`report_stop_request.py:57-64` and `check_turn_outcome_request.py:49-56` hold the same
`_background_count`. `turn_outcome.py:110-119` and `json_registry_repository.py:143-151` hold the same
time parser. Duplicated Code: the two request models must agree with `_api.json`, so they will drift.
Fix: one helper each in `shared/domain/rules/`.

### F10 — LOW — a turn-check fault skips a Dev's build-result read

`runtime/celestia/modules/guarding/usecases/report_stop_usecase.py:30-40` returns `allow()` on a
`FactoryError` or a non-`ok` answer before the `is_dev` branch. The spec's step 3 says "Otherwise, for
a Dev Agent only, call `hook.stop` as today, then allow", and T28 repeats it. On that fault path the
Dev's build result is not read, unlike the old hook. The refused-case test asserts only `stdout is
None`; the down-case test asserts no calls. Fix: decide the order, and pin it in a test.

### F11 — LOW — the Role skill list omits several outcomes

`skills/factory-*/SKILL.md` names "(a run move, a request, a Help Request, an Escalation, a decision, a
handover, a PR, a comment)". `OUTCOME_METHODS` also counts `push`, `holdout result`, `review verdict`,
`wiki` and `issue open`. A Dev can read a push as "not an outcome" and add a redundant call. The test
(`test_turn_end_skill.py:33-35`) asserts five substrings, so it cannot catch the omission.

### F12 — LOW — the check reads the registry twice

`check_turn_outcome_use_case.py:96` reads `self._registry.sessions()` in `_entry`; `:115` reads it
again inside `_rows`. A timer save can land between the two (same worker thread, but a save is one
call), so the projection can see a different entry than the one checked. Fix: pass the first list.

### F13 — LOW — the unsettled record is lost if its append fails after the state reset

`check_turn_outcome_use_case.py:90-91` saves `last_stop_at` and `turn_blocks=0` before
`_write_unsettled`; `:143-144` swallows the append failure. The stop is allowed and the ledger row
never lands, with no retry. The plan accepts this ("a failing append logs and the stop is allowed"),
but the ledger is the guarantee AD-26 names. Fix: keep a retry marker, or write the record before the
state reset.

### F14 — LOW — no integration test for a non-Dev Stop with the runner up

`runtime/celestia/apps/test_hook_app.py` has the Dev stop (two calls) and a shared-agent stop with
`with_runner=False` (no calls). No test proves that a shared Agent's Stop reaches `hook.turn-check`
with the four fields. The unit test `test_should_read_the_build_result_for_no_other_role...` covers the
use case only. Fix: one hook-app test with a shared Role and the stub runner up.

## Verified — the hunt items that hold

- Fail-open: `RunnerRpcApi.call` turns a down socket, a connect timeout, an answer timeout, a cut
  answer and a refused call into `FactoryError`; `ReportStopUseCase` catches it; `hook_io.answer`
  catches any other raise and `refused("stop")` allows (`guarding_module.py:37-39`).
- Two-call budget: 1 s connect + 2 s answer per call = 6 s worst case, inside the 10 s Stop timeout in
  all seven `runtime/settings/*.json`.
- Resets: outcome (`note_turn_outcome_usecase.py:37`), allowed stop (`:80`), `/clear`
  (`register_session_start_usecase.py:65`); not on `compact`; not on a tool call.
- Eighth write: same-field replay returns the first record (`jsonl_record_repository.py:70-78`), and
  `<n>` counts the session's `unsettled` rows from the file.
- Command list: Role-filtered, catalog order, `agent.turn.done` removed (`turn_outcome.py:59-66`).
- Registry: old entries load; keys written only when set (`json_registry_repository.py:79-116,
  138-151`).
- Launch: `--disallowedTools AskUserQuestion` in both `launch_argv` and `SmokeLaunch.argv`, with tests;
  `CF208` unchanged.
- Obligations reader: `read_obligation_logs` reads the same eleven families as the old sweep
  `_read_logs`, and the keys are live paths.
- `background_tasks` list/int, `stop_hook_active` accepted and not read (D-19-4), caller binding
  `CF207` — all as the spec says.
- Role skills: the paragraph is present in all seven, before `## Commands`.

## Blocking

- F1. Legal input breaks AC 1, and the supporting test is a false pass.

## Verdict

**FAIL — round 1.** Fix F1. F2-F5 are strong recommendations before merge.
