# Review — Edge Cases Hunter, Story 9.19, round 1

- Story: 9.19 "Every turn ends with an outcome" (`spec-9-19-every-turn-ends-with-an-outcome.md`).
- Diff: `216de3ea...4bc27640` (code), docs head `ee46e3b5`, branch `feat/epic-9-reliability`.
- Read at `ee46e3b5`. No edits. One targeted probe in `/tmp`, removed.
- Context read: `plan-9-19.md`, `report-builder-9-19.md`, AD-26, AD-9, RD-14/RD-15, `_api.json`
  (`hook.turn-check`, `agent.turn.done`), `epics.md:2651-2675`.

## Verdict

**No high finding.** 3 medium, 6 low. No AC or contract break found. The two medium
product defects (F2, F3) are narrow but real. The medium test gap (F1) cannot fail on the
AC 1 content it is meant to guard.

Counts: high 0 · medium 3 · low 6.

## Findings

```json
[
  {
    "id": "F1",
    "severity": "medium",
    "location": "runtime/celestia/shared/domain/rules/turn_outcome.py:84-90; runtime/celestia/shared/domain/rules/test_turn_outcome.py:93-101",
    "trigger_condition": "five open rows with long summaries make the 2000-char cut drop the required closing clause",
    "guard_snippet": "build the rows and the command sentence, then cut the rows part so 'celestia turn done' always survives; assert it in the limit test",
    "potential_consequence": "block reason can omit 'celestia turn done', which AC 1 requires; the limit test still passes"
  },
  {
    "id": "F2",
    "severity": "medium",
    "location": "runtime/celestia/shared/files/repositories/json_registry_repository.py:153-154; runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:73-77",
    "trigger_condition": "an outcome lands in the same second as the last allowed stop, or an escalation just before it",
    "guard_snippet": "_date(moment, timespec='milliseconds') for last_stop_at/last_outcome_at, or compare with full precision in memory",
    "potential_consequence": "a compliant turn is blocked; an Escalation from before the stop lets a pane question pass"
  },
  {
    "id": "F3",
    "severity": "medium",
    "location": "runtime/celestia/shared/domain/rules/user_question.py:35-49",
    "trigger_condition": "the question paragraph is followed by a Markdown block: `---`, a footnote definition, or a table",
    "guard_snippet": "drop trailing blocks that hold no prose (rules, footnote defs, tables) before taking the last paragraph",
    "potential_consequence": "a pane question to the User is not caught, so AC 2 lets the silent stop through"
  },
  {
    "id": "F4",
    "severity": "low",
    "location": "runtime/celestia/shared/domain/rules/turn_outcome.py:65-73",
    "trigger_condition": "the same Agent opened an Escalation in the turn for a different Story",
    "guard_snippet": "also compare the escalation's story_id with the row the question is about",
    "potential_consequence": "an unrelated Escalation allows a pane question; the spec's rule (agent and time only) permits it"
  },
  {
    "id": "F5",
    "severity": "low",
    "location": "runtime/celestia/shared/files/repositories/json_registry_repository.py:142-150",
    "trigger_condition": "a registry entry holds an unparseable last_stop_at",
    "guard_snippet": "log one warning and treat the bad moment as a session with no allowed stop, as today, or reset the key",
    "potential_consequence": "no warning is written and a stale outcome counts forever, so the turn contract quietly stops blocking"
  },
  {
    "id": "F6",
    "severity": "low",
    "location": "runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:86-92; register_session_start_usecase.py:56-69",
    "trigger_condition": "the Claude process restarts mid-turn with turn_blocks at 7 (only /clear resets the count)",
    "guard_snippet": "reset turn_blocks on a resume or a new process registration, not only on SOURCE_CLEAR",
    "potential_consequence": "the next turn's first Stop allows and writes turn.ended unsettled with no block in that turn"
  },
  {
    "id": "F7",
    "severity": "low",
    "location": "runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:87-92",
    "trigger_condition": "the Stop hook times out after the runner saved the block count and answered",
    "guard_snippet": "answer before the save, or mark the increment only after the hook acks (a later Story)",
    "potential_consequence": "an undelivered block is consumed; eight timeouts write unsettled for a turn that saw no reason"
  },
  {
    "id": "F8",
    "severity": "low",
    "location": "runtime/celestia/apps/test_hook_app.py:494-503",
    "trigger_condition": "the shared-Agent Stop test runs with with_runner=False",
    "guard_snippet": "add a live-runner case for a shared Role and assert hook.turn-check is the first call",
    "potential_consequence": "the test passes for the runner-down reason, so a regression that skipped shared Roles stays green"
  },
  {
    "id": "F9",
    "severity": "low",
    "location": "runtime/celestia/shared/domain/rules/turn_outcome.py:84-90; plan-9-19.md D-19-2",
    "trigger_condition": "a no-outcome turn that also asks a question, for a Role that may not open an Escalation",
    "guard_snippet": "keep the 'ask the Agent who owns the answer, or open an Escalation' sentence for Roles without escalation.open",
    "potential_consequence": "po, architect, dev and validator see no Escalation route, so D-19-2's stated reroute is absent from the reason"
  }
]
```

### F1 — the 2000-char cut drops `celestia turn done` (probe)

`turn_outcome.py:84-90` joins the rows and the command sentence, then cuts the **whole** string at 2000.
Probe with the exact input of `test_turn_outcome.py:95` (5 rows, 300-char summaries):

```
len 2000 | turn done in reason: False
tail: '... who should act, celestia handover write, celestia wiki propose, celestia wiki write, celestia '
```

The test asserts `len(result) <= REASON_LIMIT` only, so it passes on a reason that breaks AC 1
("a reason that names ... `celestia turn done`"). The input is not schema-reachable today (an inbox
`summary` is capped at 200 by `P_INBOX_ITEM.schema.json:46`), so the product path is narrow. The rule
has no guard, and the only test for the cut cannot detect the loss.

### F2 — second-precision registry times break the AC 1 / AC 2 compare (probe)

`_date()` writes `timespec="seconds"` (`json_registry_repository.py:154`), while `Record.time` holds
milliseconds. Probe: `_date(2026-12-06T02:41:02.900Z)` → `"2026-12-06T02:41:02Z"`. So an outcome at
`02:41:02.100` and a stop at `02:41:02.900` are both `02:41:02`, and
`last_outcome_at > last_stop_at` (`check_turn_outcome_usecase.py:74`) is False. Same truncation makes
`escalation_opened_since` count an Escalation opened up to 999 ms **before** the stop. The registry test
(`test_json_registry_repository.py:290-306`) asserts the truncated values, so no test can catch it.

### F3 — a trailing Markdown block hides a question (probe)

`_last_paragraph` splits on blank lines and strips trailing `* _ ~ ` " ' ) ] }`. Probe:

```
question then hr        -> False
question then footnote  -> False
question then table     -> False
question then fence     -> True
```

`"Should I wait?\n\n---"` is a shape Claude writes. The plan's own algorithm gives the same result, so
the code follows the plan; AC 2's intent is still missed.

### Notes, not findings

- **Eighth block replayed.** `test_check_turn_outcome_usecase.py:256-268` asserts the second call answers
  `block`. One record is written (AC 3 holds); the extra answer is a fresh block, not a contract break.
- **`/clear` while blocked** resets `turn_blocks` and keeps the moments (D-19-5). A stale outcome older than
  the new turn allows the first post-`/clear` stop once. Accepted by the plan.
- **`compact` mid-turn** keeps the count. Correct per D-19-5.
- **600 chars / UTF-8.** `unsettled_reason` and `no_outcome_reason` slice by code point. A cut cannot split
  a UTF-8 sequence, and the JSON writer encodes the whole string. No defect.
- **Two sessions of one Agent** cannot both exist: `JsonRegistryRepository.save` replaces the entry by
  `agent_id`, and a Lab Agent has its own id. No shared/Lab collision.
- **`hook.message-sent` from a non-bound caller**: `ObservingController.hook_message_sent` raises CF207, the
  answer is not OK, `_report_outcome` marks nothing. Correct.
- **Outcome method refused by the Role / read method OK**: refusal returns before the handler; a read is not
  in `OUTCOME_METHODS`. Both covered by the three transport tests.
- **`turn.ended` retry with a different reason**: `append` raises CF104, the `_api.json` row for a reused id.
  **`celestia turn done` at 601 chars**: `CF101` from the generated schema and again in
  `EndTurnRequest.from_params:28`.
- **Launch argv with the settings deny.** No permission `deny` exists for `AskUserQuestion`; the settings
  carry a `PreToolUse` matcher (the CF208 hook). `--disallowedTools AskUserQuestion` sits after
  `--strict-mcp-config` in both builders, and the exact-argv tests were updated. No conflict.
- **Background tasks**: the answer changes nothing, so a task that ends after the stop leaves
  `last_stop_at` at the previous stop and the next turn is still judged against it. Correct.

### Deletion check

`sweep_obligations_usecase.py` lost six path constants and four helpers. Probe of
`record_globs()` for all eleven families returns exactly the removed literals
(`agents/*/inbox.jsonl` + Lab, `runs/*/state.jsonl`, `pushes.jsonl`, `channels/*.jsonl` + Lab …).
No consumer indexes a missing key (`obligations.py` uses `.get`). Behaviour preserved; no finding.
`report_stop_usecase.py` retired the Dev-only early return on purpose; its three tests were replaced.

## Corners checked, no defect

| Corner | Result |
| --- | --- |
| No outcome + a question (D-19-2) | No-outcome reason wins; both blocks count. F9 notes the Escalation wording |
| Outcome in the same millisecond as the stop | Fails (F2) |
| Background task ends after the stop | Handled: state unchanged, next check uses the older stop |
| Resume with an old `last_stop_at` | Compare handled; blocks carried (F6) |
| Unparseable `last_stop_at` | Falls back to `started_at`, silently (F5) |
| `/clear` while blocked | Handled: rebind resets blocks |
| `compact` mid-turn | Handled: no reset |
| 8th block replayed | One record; second answer `block` (accepted) |
| Two sessions, shared vs Lab | Not possible in the registry |
| Question inside a fence in the last paragraph | Handled (probe, both orders) |
| Question with trailing Markdown | Inline handled; trailing block missed (F3) |
| 600-char reason cut mid-UTF-8 | Not possible in Python |
| 2000-char reason, 20 open rows | 5 rows + "and N more"; cut can drop the clause (F1) |
| Escalation by the same Agent, another Story | Allowed (F4) |
| Outcome method refused / read OK | No mark, both covered |
| `hook.message-sent`, non-bound caller | CF207, no mark |
| Runner restart mid-turn | Count persists, correct (RD-15) |
| Stop hook timeout | Consumes a block (F7) |
| Session with no `started_at` | Entry skipped → CF207 → fail-open; whole contract off for that Agent |
| Role with no outcome commands | All seven have commands; the empty case reads correctly |
| `turn.ended` retry, different reason | CF104, per contract |
| `celestia turn done`, 601 chars | CF101 |
| Launch argv when a settings deny exists | No permission deny; only the CF208 matcher |

## Not verified

- The UAT run (`TC-9.19-01`, T39) is not run. The 10 s Stop budget and the 02:41:02 block at the real
  socket remain unproven until the leader runs the case on `factory-lab`.
- The Claude Code 2.1.308 behaviour of `--disallowedTools` and the 8-continuation cap rest on the
  pre-build probes recorded in the spec; this review did not repeat them.
