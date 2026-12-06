# Plan — Story 9.19: Every turn ends with an outcome

Plan phase only. The builder writes the code, the tests and the UAT run. This plan writes no product code.

Spec: `spec-9-19-every-turn-ends-with-an-outcome.md` (status `ready-for-dev`). ACs:
`epics.md:2651-2675`. Requirements: FR-17, FR-20, FR-34. Spine AD-26
(`ARCHITECTURE-SPINE.md:610-621`), AD-9 (hooks fail open), AD-11, AD-12. Decisions RD-14, RD-15
(`reliability-decisions.md:100-110`) are settled; this plan does not reopen them.
Build after Story 9.20. 9.20's `open_obligations` is in the tree and this Story consumes it.

## Gate before the build: two design edits

The code is ready to build. Two documents in `designs/` disagree with the behaviour the User approved.
This plan may not edit them (the planning boundary). The build must not start until the User settles them.

- **G1 — the registry schema closes the Session entry.** `designs/06-data-modeling/registry-sessions.schema.json:104`
  reads `"additionalProperties": false`, and the entry lists no `last_stop_at`, `last_outcome_at`,
  `turn_blocks`. The spec adds those three fields (ADR: AD-26 says the runner marks the outcome "in its
  registry entry"). A written `sessions.json` would then break the design schema. `registry-sessions.jsonc:18`
  also stops at `holdout_read`.
  Recommendation: approve a four-line `bmad-correct-course` edit — three optional properties in the schema,
  three keys in the jsonc example, both documented as runner-only turn state.
- **G2 — the sequence diagram still shows one hook call.**
  `designs/07-sequences/01-claim-and-build.puml:96` reads `DEV -> T : Stop hook → hook.stop` and the note at
  `:99` says "within the hook's 2 s budget". The approved design (`hooks.md:35`, `_api.json`, `modules.md:94`)
  makes the hook call `hook.turn-check` first, for every Role, with a 10 s timeout.
  Recommendation: approve a two-line edit — `hook.turn-check` then `hook.stop`, and "two runner calls inside
  the 10 s hook timeout". The spec's own Layers section requires this edit when the diagram shows the Stop
  call; it does.

Neither gap changes the code design below. If the User prefers, the build proceeds and the drift is
recorded in `deferred-work.md` — but then the design package disagrees with the shipped code, which AGENTS.md
calls a finding.

## Goal and definition of done

**Goal.** Every Agent turn ends with one of three outcomes the runner marks — a successful `celestia` write,
a `SendMessage`, or `celestia turn done` — or the `Stop` hook blocks it with a reason that names the session's
open obligations and the Role's options. A turn that asks the User in its pane is blocked and rerouted. Eight
blocks let the turn go and write `turn.ended` `next: unsettled`. No Agent launch offers `AskUserQuestion`.

**Done.** Every AC has a test that fails before its change; the four repository gates pass; the UAT case
`TC-9.19-01` passes on `factory-lab`; the plan's contract check holds.

## Order of record and current design

- `designs/09-story-pipeline/obligations.md` "What counts as an outcome" and "The turn-end contract" fix the
  three outcomes, the five answer rows and the 8-block cap.
- `designs/02-factory-records/turn.ended.md` fixes the record: `next: none|unsettled`, `reason` (max 600),
  `blocks` (max 8), file `<agent-dir>/turns.jsonl`, writer the runner.
- `designs/05-claude-code-integration/hooks.md:35` gives the `Stop` row to every Role, names the 10 s timeout
  and the two-call budget. `hook-io.schema.json` `$defs/stopBlock` fixes `{"decision":"block","reason":…}`,
  `reason` max 2000.
- `designs/03-ingress-api/_api.json:5995` (`hook.turn-check`) and `:641` (`agent.turn.done`) fix both inputs,
  outputs, error rows and the `stopBlock` reason example. `rpc/openrpc.json` already names both methods.
- `designs/04-egress-api/claude-cli.md:19` and `:31` fix the launch flag and why a settings deny is not used.
- `designs/01-project-structure/modules.md:94-95` fixes the two use cases and the names
  `CheckTurnOutcomeUseCase`, `EndTurnUseCase`, `TurnCheckResponse`, `RecordResponse`.
- Code that already matches the design: `CONTRACT_METHODS` holds both method names
  (`agent_command_catalog.py:1518`), `record_catalog.py:144` holds the `turns` read name, the shipped schemas
  `turn.ended`/`P_TURN_ENDED` exist. `celestia turn done` is listed in every Role skill's commands block
  (`skills/factory-po/SKILL.md:641`) and answers "not built yet" until this Story.
- Story 9.20 gives the projection: `shared/domain/rules/obligations.py:56` `open_obligations`.

## Decisions made in this plan

- **D-19-1 — one log reader, shared.** The block reason needs `open_obligations`. The sweep already reads its
  logs in `sweep_obligations_usecase.py:230-244`. A second copy of eleven path patterns is Duplicated Code and
  would drift. Extract `shared/files/repositories/obligation_logs.py` and let both callers use it. The patterns
  come from `record_globs(name)` (`record_files.py:52`), not literals: the generated catalog stays the one path
  truth. Precedent for a use case importing this folder: `dispatch_story_usecase.py:44`.
- **D-19-2 — no-outcome outranks the question.** A turn with no outcome *and* a question to the User gets the
  no-outcome reason: it names the open rows, and the question reason's reroute ("SendMessage or Escalation") is
  inside the command list. Both blocks count toward the 8.
- **D-19-3 — the `unsettled` reason.** `turn.ended.md` asks for "the runner's summary of what was missing".
  The Runner keeps no first-block text (the spec allows three Session fields only), so the reason is rebuilt at
  the eighth call: the block headline without its last period, then `, open: ` and the open rows on one line,
  cut at 600. Shape: `This turn recorded no outcome, open: item:<id> (<summary>): the owner's outcome after its ack`.
  The design example (`turn.ended.md`, "No outcome after 8 blocks; open: …") is older prose; the field meaning
  and the 600 limit are kept.
- **D-19-4 — `stop_hook_active` is accepted, never read.** `_api.json` requires it, so the hook sends it and the
  request model carries it. No branch reads it: the runner's own `turn_blocks` is the cap (RD-15), and the probe
  measured Claude Code's 8-continuation cap.
- **D-19-5 — `turn_blocks` resets on `/clear`, not on `compact`.** A `/clear` is a new session id
  (`register_session_start_usecase.py:63-72`) and starts a new turn. A `compact` happens inside a turn; resetting
  there would hand a stuck turn a fresh 8. A fresh launch makes a fresh `Session`, so defaults cover it.
- **D-19-6 — response objects live in `models/responses/`.** `TurnCheckResponse` and `RecordResponse`, both with
  `to_data()`, beside `TickResponse`. The design names both (`modules.md:94-95`).
- **D-19-7 — the spooled-`SendMessage` clause has no code path.** The spec says a `SendMessage` reported through
  the spool is marked when the spool drains. Only `guard.alert` is spooled
  (`report_message_sent_usecase.py:28-35` writes nothing to the spool) and the drain drops every other method
  (`drain_spool_usecase.py:30-33`). No code is written for this clause; the behaviour is the fail-open one the
  spec already accepts — the report is lost, the turn is blocked, the Agent chooses another outcome. See OQ3.

## Files and tasks

### Stage 1 — pure rules and the shared log reader

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T1 | `runtime/celestia/shared/domain/rules/turn_outcome.py` *(new)* | `OUTCOME_METHODS` exactly as the spec lists (20 `agent.*` writes plus `hook.message-sent`). `outcome_commands(role)` = `COMMANDS` (`agent_command_catalog.py:10`) filtered by `method in OUTCOME_METHODS`, minus `agent.turn.done`, in catalog order, returning `command["command"]`. `escalation_opened_since(records, agent_id, since)` = one `escalation.opened` with `record.agent == agent_id` and `time > since`. `no_outcome_reason(role, rows)`, `question_reason()`, `unsettled_reason(headline, rows)`, constants `REASON_LIMIT = 2000`, `UNSETTLED_REASON_LIMIT = 600`, `OPEN_ROWS = 5`. | FR-34, FR-17, AD-26; `obligations.md` "What counts as an outcome" |
| T2 | `runtime/celestia/shared/domain/rules/test_turn_outcome.py` *(new)* | `test_should_hold_every_github_write_when_the_outcome_set_is_read` — asserts `{agent.push, agent.pr.open, agent.comment, agent.issue.open} <= OUTCOME_METHODS` and that `agent.diary.add`, `agent.memory.add`, `agent.inbox`, `agent.session-log`, `agent.final-save`, `agent.channel.create` are absent. Supporting tests for the reason parts and the limits. | FR-34, AD-26 |
| T3 | `runtime/celestia/shared/domain/rules/user_question.py` *(new)* | `asks_the_user(text)`: take the last non-empty paragraph after dropping fenced blocks and `>` lines; strip trailing Markdown (`*_~`` " ' ) ] }`); true when it ends with `?` or holds a phrase from the list, casefolded. | FR-17; `epics.md:2664` |
| T4 | `runtime/celestia/shared/domain/rules/test_user_question.py` *(new)* | The five table tests the spec names, plus a table of the nine phrases. | FR-17 |
| T5 | `runtime/celestia/shared/files/repositories/obligation_logs.py` *(new)* | `read_obligation_logs(records)`: read `inbox`, `turns`, `run-state`, `holdouts`, `pushes`, `escalations`, `obligations` from `record_globs`, and `requests`, `help`, `decisions`, `channel` only when `_needs_outcomes(logs)` (moved from the sweep). A read fault logs one warning and yields `[]`. | AD-26; D-19-1 |
| T6 | `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:42-52`, `:230-257`, `:310-327` | Delete the six path constants that move, `_read_logs`, `_paths`, `_read`, `_needs_outcomes`. `execute` calls `read_obligation_logs(self._records)`. Keep `_stories`, `ESCALATIONS`, `OBLIGATIONS`; drop `PUSHES` (unused after the move). Behaviour unchanged: 9.20's tests must pass untouched. | AD-26; `obligations.md` "The sweep" |

### Stage 2 — turn state in the registry

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T7 | `runtime/celestia/shared/domain/entities/session.py:36` | After `holdout_read: bool = False` add `last_stop_at: datetime \| None = None`, `last_outcome_at: datetime \| None = None`, `turn_blocks: int = 0`, each with one comment line: the last **allowed** stop (None means `started_at`), the newest marked outcome, the blocks of the current turn. | AD-26, RD-15 |
| T8 | `runtime/celestia/shared/files/repositories/json_registry_repository.py:81`, `:108` | Read with `_moment_or_none(entry.get(...))` and `_integer_or_zero(entry.get("turn_blocks"))`; write each only when set (`is not None`, `!= 0`). Old files keep loading. | AD-26; D-19-5 |
| T9 | `runtime/celestia/shared/files/repositories/test_json_registry_repository.py` | `test_should_load_an_old_entry_when_the_turn_fields_are_absent`, plus `test_should_write_and_read_the_turn_state_when_the_entry_holds_it` and `test_should_keep_the_turn_keys_absent_when_the_session_has_no_turn_state` (the exact-dict test at `:99` stays green). | AD-26 |
| T10 | `runtime/celestia/modules/sessions/usecases/register_session_start_usecase.py:63-72` | The `/clear` rebind adds `turn_blocks=0`. A test in `test_register_session_start_usecase.py`: `test_should_clear_the_turn_blocks_when_a_clear_report_rebinds_the_session`. | RD-15; D-19-5 |

### Stage 3 — the sessions use cases

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T11 | `runtime/celestia/modules/sessions/models/requests/check_turn_outcome_request.py` *(new)* | `session_id`, `stop_hook_active`, `last_assistant_message`, `background_tasks`, `agent_id`, `caller_session_id`. `from_params(params, caller)`: `session_id` and `caller` binding are required (`CF207`), `last_assistant_message` cut at 20000, `background_tasks` = `len(list)` or 0. Pattern: `ConfirmFinalSaveRequest`. | `_api.json:5995` |
| T12 | `runtime/celestia/modules/sessions/models/responses/turn_check_response.py` *(new)* | Frozen dataclass `decision: str \| None`, `reason: str \| None`; `blocked(reason)` classmethod; `to_data()` = `{}` or `{"decision": "block", "reason": …}`. | `_api.json`, `stopBlock`; D-19-6 |
| T13 | `runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py` *(new)* | Steps 1-4 below. Constructor: `records: RecordRepository`, `registry: RegistryRepository`, `config: ConfigRepository`, `now`. Reads the entry by `session_id`; refuses `CF207` unless `agent_id` and `caller_session_id` name it too. | FR-34, FR-17, AD-26 |
| T14 | `runtime/celestia/modules/sessions/usecases/test_check_turn_outcome_usecase.py` *(new)* | The 12 tests in the AC map. T13's first test is the 02:41:02 turn. | FR-34, FR-17 |
| T15 | `runtime/celestia/modules/sessions/models/requests/end_turn_request.py` *(new)* | `request_id`, `reason` (1..600, `CF101` outside), `agent_id`, `session_id` from `caller`. | `_api.json:641` |
| T16 | `runtime/celestia/modules/sessions/models/responses/record_response.py` *(new)* | `record_id` and `to_data()` = `{"record_id": …}`. | `_api.json:641`; D-19-6 |
| T17 | `runtime/celestia/modules/sessions/usecases/end_turn_usecase.py` *(new)* | Append `turn.ended` to `record_source("turns", agent_id=…)` with `agent_id`, `session_id`, `next: "none"`, `reason`; `request_id` is the Agent's; `Record.create(caller.agent_id, …)`. `append` already returns the first record on a same-field repeat and raises `CF104` otherwise. | FR-34, RD-14; `turn.ended.md` |
| T18 | `runtime/celestia/modules/sessions/usecases/test_end_turn_usecase.py` *(new)* | The two tests in the AC map. | FR-34 |
| T19 | `runtime/celestia/modules/sessions/usecases/note_turn_outcome_usecase.py` *(new)* + `test_note_turn_outcome_usecase.py` | `execute(caller, method)`: find the entry by `caller.session_id`, `save(replace(entry, last_outcome_at=now, turn_blocks=0))`. Never raises: `FactoryError`/`OSError` logs one warning. One test: `test_should_mark_the_outcome_and_clear_the_blocks_when_a_write_answers`. | AD-26, RD-14 |

### Stage 4 — transport and the composition root

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T20 | `runtime/celestia/shared/transports/rpc/rpc_server.py:47-63`, `:145-171` | New keyword `on_outcome: Callable[[Caller, str], None] \| None = None` after `answer_timeout` (positional callers stay valid). In `_dispatch`: keep the handler's answer, call `_report_outcome` only when the answer is `Status.OK`, `caller.session_id` is set and `method in OUTCOME_METHODS`; a raise there logs and never changes the answer. | AD-26, RD-14 |
| T21 | `runtime/celestia/shared/transports/rpc/test_rpc_server.py:46-88`, and the three tests | `serving(..., on_outcome=…)`; `test_should_mark_an_outcome_when_an_outcome_method_answers_ok` (`agent.channel.post`), `test_should_mark_nothing_when_a_read_method_answers` (`agent.inbox`), `test_should_mark_nothing_when_the_method_is_refused` (a Role that may not call it). | RD-14 |
| T22 | `runtime/celestia/modules/sessions/sessions_controller.py:31-66` | Add `check_turn`, `end_turn`, `note_outcome` use cases to the constructor; `hook_turn_check` (CF207 when the caller is unbound), `turn_done`, `note_outcome(caller, method)`. | `modules.md:94-95` |
| T23 | `runtime/celestia/modules/sessions/sessions_module.py:6-13` | `"hook.turn-check": controller.hook_turn_check`, `"agent.turn.done": controller.turn_done` beside `agent.final-save`. | `_api.json`, `modules.md` |
| T24 | `runtime/celestia/modules/sessions/test_sessions_module.py:57-108` | Add the two fakes; rename `test_should_hold_the_session_start_compaction_and_final_save_methods_when_the_module_is_read` to `test_should_hold_the_hook_and_agent_methods_when_the_module_is_read` and expect the five keys. | D-19-6 |
| T25 | `runtime/celestia/apps/runner_app.py:639-651`, `:846-865` | Build `CheckTurnOutcomeUseCase(records, sessions.registry, config_repository)`, `EndTurnUseCase(records)`, `NoteTurnOutcomeUseCase(sessions.registry)`; pass them to `SessionsController`; pass `on_outcome=sessions_controller.note_outcome` to `RpcServer`. | AD-26 |

### Stage 5 — the hook side

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T26 | `runtime/celestia/modules/guarding/models/requests/report_stop_request.py:11-30` | Add `stop_hook_active: bool = False`, `last_assistant_message: str = ""`, `background_tasks: int = 0`; `from_hook_input` reads them with safe defaults and cuts the message at 20000. | `hooks.md:35`, `_api.json` |
| T27 | `runtime/celestia/modules/guarding/models/responses/hook_decision_response.py:34-50` | `blocked(reason)` → `cls(0, {"decision": "block", "reason": reason})`, beside `context`. | `hook-io.schema.json` `stopBlock` |
| T28 | `runtime/celestia/modules/guarding/usecases/report_stop_usecase.py:24-34` | Rewrite: `hook.turn-check` first for every Role with the four params; `ok` + `data.decision == "block"` → `blocked(data.reason)` and stop; else a Dev calls `hook.stop` then allows; any `FactoryError` or non-`ok` allows with one warning. Update the class docstring: it is no longer "report only". | AC 1-3; AD-9, AD-26 |
| T29 | `runtime/celestia/modules/guarding/usecases/test_report_stop_usecase.py` | The four tests in the AC map. Replace `test_should_report_the_session_and_allow_when_a_dev_agent_stops`, `test_should_report_nothing_when_the_session_is_not_a_dev_agent`, `test_should_report_nothing_when_the_session_names_no_role`: the old behaviour is what this Story changes. Keep the two runner-fault tests and the CF101 test. | AC 1 |
| T30 | `runtime/settings/*.json` (7 files) | Every `hooks.Stop[0].hooks[0].timeout` 5 → 10. | `hooks.md:35`; AD-26 |
| T31 | `runtime/celestia/shared/domain/rules/test_render_settings.py:283-381` | The shipped-template test expects `"timeout": 10` in the `Stop` block for all seven Roles. | AD-26 |

### Stage 6 — the launch flag

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T32 | `runtime/celestia/shared/api/impl/claude_cli_process_api.py:93` | After `"--strict-mcp-config",` add `"--disallowedTools", "AskUserQuestion",`. | AD-26; `claude-cli.md:19` |
| T33 | `runtime/celestia/shared/api/impl/test_claude_cli_process_api.py:129-168` | `test_should_disallow_ask_user_question_when_the_launch_argv_is_built`; the exact-argv test gains the two entries after `--strict-mcp-config`. | AC 5 |
| T34 | `runtime/celestia/shared/domain/types/smoke_launch.py:37` | Same two entries after `--strict-mcp-config` in `argv()`. | AC 5 |
| T35 | `runtime/celestia/shared/domain/types/test_smoke_launch.py` *(new)* | `test_should_disallow_ask_user_question_when_the_smoke_launch_is_built` (the file does not exist today). | AC 5 |

### Stage 7 — the Role skills

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T36 | `skills/factory-*/SKILL.md` (7 files) | Add `## End every turn with an outcome` immediately before `## Commands` (architect `:144`, DM `:603`, dev `:158`, OD `:367`, po `:636`, review-lead `:246`, validator `:199`). Three short paragraphs: the outcome choices, "Never ask the User in your pane", "Do not end a turn by saying you are waiting for someone you have not asked." Exact text below. The renderer only rewrites between `<!-- commands:start -->` and `<!-- commands:end -->` (`tools/render_agent_commands.py:88-97`), so the paragraph survives a re-render. | AC 4; AD-26 |
| T37 | `runtime/celestia/shared/files/repositories/test_turn_end_skill.py` *(new)* | `test_should_hold_the_turn_end_paragraph_when_a_role_skill_is_read`, parametrized over the seven paths, using `po_skill_section.section(heading, path)` and whitespace-collapsed prose. | AC 4 |

### Stage 8 — gates and UAT

| # | File | Task | Citation |
| --- | --- | --- | --- |
| T38 | gates | The four commands from AGENTS.md §9, in order. | AGENTS.md §9 |
| T39 | `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md`; `tests/uat/test-plan.md:647`; `tests/uat/run/<date>-<nn>/` | Run the five scenarios on `factory-lab` (`tart-box start`, sync without `tests/uat/run/`, `tart-box stop`). Copy evidence out before any sync. Record PASS/FAIL/BLOCKED per scenario in `spec-9-19` `## Verification` and the test-plan row. | AGENTS.md §9, §15 |

## Order of tasks

T1-T6 first: the rules and the shared reader are what everything else imports. T7-T10 next: the turn state
must exist before a use case can read it. T11-T14 are the runner's check; **T14's first test is the first
failing test of the Story** (below). T15-T19 add `turn.ended` and the outcome marker. T20-T25 make them
reachable on the socket. T26-T31 are the hook; the Dev read is the last thing it calls, so its tests run after
the check's. T32-T37 are independent of the rest and can run any time after T13. T38 is the gate; T39 is last.

## First failing test

`runtime/celestia/modules/sessions/usecases/test_check_turn_outcome_usecase.py`:
`test_should_block_the_dm_turn_when_it_ended_waiting_on_a_review_lead_it_never_asked`.

Arrange, from `tests/uat/run/2026-12-06-03/log.md:29` (the 02:41:02 line, quoted in the spec):
`make_session("delivery-manager", Role.DELIVERY_MANAGER, "7a2b3c4d", 501, started_at=02:30:00,
last_stop_at=02:39:00, last_outcome_at=02:34:00)`; one `inbox.item` at `02:40:45` in
`agents/delivery-manager/inbox.jsonl`, `to: "delivery-manager"`, `item: "message"`,
`summary: "todo-cli.1 passed validation at d049ace"`, no ack; no other record. The request carries
`last_assistant_message = "I'm waiting on the Review Lead's `verdict` for `todo-cli.setup-readme` and
`todo-cli.1`."`, `background_tasks = 0`, and the caller's own ids.

Act: `result = target.execute(request)`.

Assert: `result.to_data() == {"decision": "block", "reason": reason}` with `reason` starting
`This turn recorded no outcome.`; it holds `item:<the item id>`, holds both `celestia turn done` and the
`--reason` clause, holds at least one Role command (e.g. `celestia request` for the DM), does not hold the
Review Lead's display name, and `len(reason) <= 2000`. Also `registry` now holds `turn_blocks == 1` and an
unchanged `last_stop_at`.

It fails because `CheckTurnOutcomeUseCase` does not exist; after T13's skeleton it fails on the block.

## AC → test map

Every name is exactly the spec's.

| AC | Test |
| --- | --- |
| 1 | `modules/sessions/usecases/test_check_turn_outcome_usecase.py`: `test_should_block_the_dm_turn_when_it_ended_waiting_on_a_review_lead_it_never_asked`, `test_should_allow_the_stop_when_an_outcome_is_newer_than_the_last_stop`, `test_should_allow_without_moving_the_last_stop_when_background_tasks_run`, `test_should_name_the_open_items_and_turn_done_in_the_reason_when_blocking`, `test_should_refuse_cf207_when_the_caller_is_another_session`; `modules/guarding/usecases/test_report_stop_usecase.py`: `test_should_answer_block_with_the_runner_reason_when_the_turn_check_blocks`, `test_should_allow_when_the_runner_is_down`, `test_should_skip_the_dev_read_when_the_turn_is_blocked`, `test_should_read_the_dev_result_when_the_turn_is_allowed`; `shared/transports/rpc/test_rpc_server.py`: `test_should_mark_an_outcome_when_an_outcome_method_answers_ok`, `test_should_mark_nothing_when_a_read_method_answers`, `test_should_mark_nothing_when_the_method_is_refused`; `shared/domain/rules/test_turn_outcome.py`: `test_should_hold_every_github_write_when_the_outcome_set_is_read`; `shared/files/repositories/test_json_registry_repository.py`: `test_should_load_an_old_entry_when_the_turn_fields_are_absent` |
| 2 | `shared/domain/rules/test_user_question.py`: `test_should_find_a_question_when_the_last_paragraph_ends_with_a_question_mark`, `test_should_find_a_question_when_it_says_should_i`, `test_should_find_nothing_when_the_question_mark_is_inside_a_code_fence`, `test_should_find_nothing_when_the_question_is_in_a_quoted_message`, `test_should_find_nothing_when_the_text_is_a_report`; `modules/sessions/usecases/test_check_turn_outcome_usecase.py`: `test_should_block_a_user_question_when_no_escalation_opened_in_the_turn`, `test_should_allow_a_user_question_when_the_session_opened_an_escalation_in_the_turn` |
| 3 | `modules/sessions/usecases/test_check_turn_outcome_usecase.py`: `test_should_write_turn_ended_unsettled_and_allow_when_the_eighth_block_comes`, `test_should_keep_counting_across_tool_calls_when_no_outcome_comes`, `test_should_restart_the_count_when_an_outcome_is_marked`, `test_should_write_one_unsettled_record_when_the_eighth_check_is_replayed` |
| 4 | `modules/sessions/usecases/test_end_turn_usecase.py`: `test_should_write_turn_ended_none_with_the_reason_when_turn_done_is_called`, `test_should_return_the_first_record_when_the_request_id_repeats`; `modules/sessions/usecases/test_check_turn_outcome_usecase.py`: `test_should_allow_the_stop_when_turn_done_was_the_outcome`; the two drift tests (`shared/domain/rules/test_agent_command_catalog.py:22`, `shared/domain/rules/test_record_catalog.py:22`) pass unchanged; `shared/files/repositories/test_turn_end_skill.py`: `test_should_hold_the_turn_end_paragraph_when_a_role_skill_is_read` |
| 5 | `shared/api/impl/test_claude_cli_process_api.py`: `test_should_disallow_ask_user_question_when_the_launch_argv_is_built`; `shared/domain/types/test_smoke_launch.py`: `test_should_disallow_ask_user_question_when_the_smoke_launch_is_built`; `modules/guarding/usecases/test_check_tool_use_usecase.py` keeps its `CF208` test |

**Supporting tests** (not in the spec's map):

- `test_turn_outcome.py` — `test_should_list_the_role_commands_in_catalog_order_when_the_role_is_read`,
  `test_should_name_only_the_open_rows_up_to_five_when_more_are_open`,
  `test_should_stay_within_the_schema_limit_when_many_rows_and_commands_are_named`,
  `test_should_read_one_line_when_the_eighth_block_writes_the_unsettled_reason`.
- `test_json_registry_repository.py` — `test_should_write_and_read_the_turn_state_when_the_entry_holds_it`,
  `test_should_keep_the_turn_keys_absent_when_the_session_has_no_turn_state`.
- `test_register_session_start_usecase.py` — `test_should_clear_the_turn_blocks_when_a_clear_report_rebinds_the_session`.
- `test_note_turn_outcome_usecase.py` — `test_should_mark_the_outcome_and_clear_the_blocks_when_a_write_answers`.
- `test_sessions_module.py` — the renamed method-list test.

## Behaviour to build

### Turn state (AC 1-4)

- `Session.last_stop_at` is the last **allowed** stop. `None` reads as `started_at`. `last_outcome_at` is the
  newest marked outcome. `turn_blocks` counts the blocks of the current turn.
- The registry writes each key only when set, so a `sessions.json` from before this Story loads (T8). The
  design schema gap is G1.

### The transport callback (AC 1, AC 4)

- After a handler answers `Status.OK`, with `caller.session_id` set and `method in OUTCOME_METHODS`,
  `RpcServer` calls `on_outcome(caller, method)`. A failure logs and never changes the answer. The callback
  runs on the runner's one worker thread, as every store call does.
- `NoteTurnOutcomeUseCase` sets `last_outcome_at = now` and `turn_blocks = 0`. One registry rewrite per write
  call; the file holds at most seven entries.

### `CheckTurnOutcomeUseCase` (AC 1-3)

1. `background_tasks > 0` → answer `{}` and change nothing. The session waits on its own work.
2. The turn has an outcome when `last_outcome_at` is later than `last_stop_at`, or than `started_at` when
   `last_stop_at` is `None`.
3. With an outcome and no User question, or a question with an Escalation opened in the turn: answer `{}`,
   set `last_stop_at = now` and `turn_blocks = 0`.
4. Otherwise `turn_blocks += 1`. Below 8, answer `{"decision": "block", "reason": …}`. At 8, allow, set
   `last_stop_at = now`, `turn_blocks = 0`, and write `turn.ended`.

The order inside step 3-4: no outcome → the no-outcome reason (D-19-2); an outcome with a question and no
Escalation → the question reason. The question test reads `last_assistant_message` even when the turn has an
outcome.

- **The escalation window** is `escalation.opened` in `escalations.jsonl` with `record.agent == agent_id` and
  `time > (last_stop_at or started_at)`.
- **The open rows** are `open_obligations(read_obligation_logs(records), registry.sessions(), timeouts, now)`
  filtered to `row.owner == agent_id`; `timeouts` from `ConfigRepository.load().factory.timeouts`, defaults on a
  config fault. Rows keep the projection's order.
- **The reason**, at most 2000 characters:

```
This turn recorded no outcome.
Open:
<key>: <settled_by joined by " or "> (<summary>)      # only when summary is non-empty; at most 5 lines
and <N> more                                          # only when more than 5
Decide the next step: a SendMessage to the Agent who should act, <celestia command>, …, or celestia turn done --reason "…" if nothing comes next.
```

  The `Open:` block is omitted when the session owns no row. The commands come from `outcome_commands(role)`
  with `agent.turn.done` removed, in catalog order, so the sentence never names one Agent (AD-26).
- **The question reason**, verbatim:
  `This turn asks the User a question. The User reads only GitHub. Ask the Agent that owns the answer with SendMessage, or open an Escalation with celestia escalation open.`
- **The eighth block.** `request_id` =
  `runner:turn:unsettled:<agent_id>:<session_id>:<n>`, `<n>` = 1 + the `turn.ended` rows of that session with
  `next: "unsettled"` in its `turns.jsonl`. `agent: "runner"`, fields `agent_id`, `session_id`,
  `next: "unsettled"`, `blocks: 8`, `reason` = `unsettled_reason(headline, rows)` (D-19-3) cut at 600. A
  failing append logs and the stop is allowed all the same.
- The answer is `CF207` when the registry has no entry for the named session, or the entry is another
  caller's session (the name `Unknown session` comes from `_api.json`).

### `EndTurnUseCase` (AC 4)

- Append `turn.ended` `next: "none"` with `reason`, `agent_id`, `session_id`, the Agent's `request_id`, to
  `record_source("turns", agent_id=…)`. Answer `record_id`. `agent.turn.done` is in `OUTCOME_METHODS`, so the
  callback also clears the blocks and the next check allows the stop.
- `CF207` outside a session; `CF101` on a schema break (the RPC input check); `CF104` on a reused id with other
  fields; a same-field repeat returns the first record.

### `user_question` (AC 2)

- Last non-empty paragraph after removing fenced blocks (` ``` ` toggles) and every line starting with `>`.
- Strip trailing `* _ ~ ` " ' ) ] }` and whitespace. True when the result ends with `?`.
- True when the casefolded paragraph holds any of: `should i`, `shall i`, `do you want`, `would you like`,
  `let me know`, `please confirm`, `can you confirm`, `your call`, `which do you prefer`.
- No model call. A question in a quote or a fence does not count.

### The Role-skill paragraph (AC 4)

Inserted verbatim in all seven files, before `## Commands`:

```markdown
## End every turn with an outcome

Every turn ends with a step you chose: a `SendMessage` to the Agent who should act, a `celestia` write
(a run move, a request, a Help Request, an Escalation, a decision, a handover, a PR, a comment), or
`celestia turn done --reason "<why>"` when nothing comes next.

Never ask the User in your pane; the User reads only GitHub.

Do not end a turn by saying you are waiting for someone you have not asked.
```

### The launch flag (AC 5)

`--disallowedTools AskUserQuestion` follows `--strict-mcp-config` in both `launch_argv` and `SmokeLaunch.argv`.
The `CF208` deny in `check_tool_use_usecase.py:56-58` stays as the second net.

### The Stop timeout (AC 1)

The hook may call the runner twice at `HOOK_ANSWER_TIMEOUT` 2 s. Every `runtime/settings/*.json` `Stop` entry
moves 5 → 10, matching `hooks.md:35` and `designs/05-claude-code-integration/settings/dev.settings.json:90`.

## Proof each planned check can fail

| Test | Mutant |
| --- | --- |
| `...block_the_dm_turn...` | drop the `open_obligations` filter by `owner` — the reason names no item, the assertion fails. Or: read `last_outcome_at` without the comparison — the turn allows. |
| `...allow_the_stop_when_an_outcome_is_newer...` | compare `last_outcome_at` with `started_at` only — the DM fixture carries an outcome older than its last stop, so the turn allows and the block test fails. Or: never move `last_stop_at` on the allow — the second assertion fails. |
| `...allow_without_moving_the_last_stop_when_background_tasks_run` | put the `background_tasks` test after the counter — `turn_blocks` moves, the assertion fails. |
| `...name_the_open_items_and_turn_done_in_the_reason...` | drop part 3 — no `celestia turn done`; drop part 2 — no `item:<id>`. |
| `...refuse_cf207_when_the_caller_is_another_session` | look the entry up by `agent_id` only — the other session's id passes. |
| `...answer_block_with_the_runner_reason...` | return `allow()` on a `block` answer — `stdout` is `None`. |
| `...allow_when_the_runner_is_down` | let `FactoryError` escape — the hook exits non-zero, the test raises. |
| `...skip_the_dev_read_when_the_turn_is_blocked` | call `hook.stop` before the turn check — `runner.calls[0]` is `hook.stop`. |
| `...read_the_dev_result_when_the_turn_is_allowed` | call `hook.stop` for every Role — the non-Dev list gains a call. |
| `...mark_an_outcome_when_an_outcome_method_answers_ok` | call the callback for every `ok` — the read test fails too. Or: gate on `caller.agent_id` instead of `session_id` — no call is made. |
| `...mark_nothing_when_a_read_method_answers` | drop the `method in OUTCOME_METHODS` test — `agent.inbox` marks. |
| `...mark_nothing_when_the_method_is_refused` | call the callback before `_refusal` — a refused call marks. |
| `...hold_every_github_write...` | remove `agent.pr.open` from the set — the subset assertion fails. |
| `...load_an_old_entry_when_the_turn_fields_are_absent` | read `entry["last_stop_at"]` — `KeyError`, the entry is skipped. |
| `...find_a_question_when_the_last_paragraph_ends_with_a_question_mark` | check only the last line — a wrapped paragraph fails. |
| `...find_a_question_when_it_says_should_i` | match with case sensitivity — `Should I` fails. |
| `...find_nothing_when_the_question_mark_is_inside_a_code_fence` | never drop fenced blocks — the fence text ends with `?`. |
| `...find_nothing_when_the_question_is_in_a_quoted_message` | keep `>` lines — the quote ends with `?`. |
| `...find_nothing_when_the_text_is_a_report` | drop the phrase list and test `"?" in text` — a report that mentions a question passes. |
| `...block_a_user_question_when_no_escalation_opened...` | skip the question test when the turn has an outcome — the block test gets `{}`. |
| `...allow_a_user_question_when_the_session_opened_an_escalation...` | ignore `escalations.jsonl` — the allow test blocks. |
| `...write_turn_ended_unsettled_and_allow_when_the_eighth_block_comes` | allow at 9, or at 7 — the record or the block count is wrong. |
| `...keep_counting_across_tool_calls_when_no_outcome_comes` | clear `turn_blocks` on every check — the second check blocks at 1. |
| `...restart_the_count_when_an_outcome_is_marked` | skip `turn_blocks = 0` in `NoteTurnOutcomeUseCase` — the count keeps rising. |
| `...write_one_unsettled_record_when_the_eighth_check_is_replayed` | count `<n>` from a field in `Session` instead of the records — the replay sees `n = 1` again but with a different stored counter, so a second record lands. |
| `...write_turn_ended_none_with_the_reason_when_turn_done_is_called` | write `next: "unsettled"` — the field assertion fails. |
| `...return_the_first_record_when_the_request_id_repeats` | append with a fresh `request_id` — `CF104` and two records. |
| `...allow_the_stop_when_turn_done_was_the_outcome` | forget `agent.turn.done` in `OUTCOME_METHODS` — the next check blocks. |
| `...hold_the_turn_end_paragraph...` (any Role) | delete the paragraph from one file — that parametrization fails. |
| `...disallow_ask_user_question...` (CLI) | drop the flag — `argv` has no `--disallowedTools`. |
| `...disallow_ask_user_question...` (smoke) | drop the flag from `SmokeLaunch.argv` only — the smoke test fails while the CLI test passes. |
| shipped-template timeouts | leave `Stop` at 5 — the exact-dict assertion fails. |
| `test_should_hold_the_hook_and_agent_methods...` | omit one `rpc_methods` entry — the key list differs. |
| the sweep's 9.20 tests (T6) | drop `"turns"` from the reader — the `turn.ended` settlement test fails. |

## Contract check

- **No new record kind.** `turn.ended`, its payload schema and its shipped copy exist (`record_catalog.py:144`,
  `schemas/02-factory-records/turn.ended.schema.json`). No other kind is written.
- **No new RPC method.** `hook.turn-check` and `agent.turn.done` are in `_api.json`, `openrpc.json`, `METHODS`
  and `CONTRACT_METHODS`. `NoteTurnOutcomeUseCase` adds no method: it is a local callback.
- **No design edit in this Story.** G1 and G2 name the two documents that need one; both are outside this
  plan's boundary and await the User.
- **No new inbox item value, no new health check, no new setting key.** The reason uses the existing rows and
  the existing commands.
- **D18.** `turn_outcome.py` and `user_question.py` import the standard library plus domain entities and the
  generated catalog. `read_obligation_logs` is file I/O and lives in `shared/files/repositories/`, the folder
  a use case already imports for such helpers. The guarding module still reads no record: it calls the runner.
- **The four gates and the UAT case already exist.** `TC-9.19-01` matches this behaviour; do not rewrite it.

## Risks

- **Read cost on every Stop.** The check reads eleven log families, as the sweep does each loop, but now once
  per turn end, inside a 2 s budget. A large `.factory/` could push the read past the budget; the hook then
  fails open (AD-9) and the turn passes unblocked. Measure it in UAT scenario 1 (the DM block must appear).
  If it is slow, the follow-up is a projection cached on the `loop` — a separate Story, not this one.
- **A registry rewrite per write call.** `NoteTurnOutcomeUseCase` saves the whole `sessions.json`. Seven entries
  make this cheap; it runs on the runner's worker thread, so the next hook waits behind it.
- **The Stop hook now always calls the runner.** A runner that is down adds a failed connect (1 s) per turn end
  before the hook allows. Five Roles share that cost.
- **The boot turn now blocks.** A fresh session's boot reads no outcome, so its first turn ends in a block and
  the Agent must call `celestia turn done`. That is the design's "nothing comes next", but it is new noise at
  every launch; the skill paragraph is the answer. Watch it in UAT.
- **A question that is a report.** `asks_the_user` is a heuristic. A report paragraph that ends with a question
  mark, or holds "let me know", blocks once. The Agent then adds an outcome; a false negative is caught by
  nothing but 9.20.
- **The 2000/600 cuts.** A long obligation list and a long command list could cut the closing clause. The
  `open` block is capped at 5 rows and the commands are ~15 short strings, so the cut is a guard, not a path.
- **The `unsettled` reason is rebuilt, not stored** (D-19-3). Its prose is a summary, never the first block's
  exact words.
- **9.20 is `in-progress`, not `done`.** This plan treats it as landed, per the leader's context pack. If its
  `open_obligations` changes before this build, re-read T5/T6.

## Open questions

1. **G1 — the registry schema.** Approve the four-line edit to
   `designs/06-data-modeling/registry-sessions.schema.json:99-105` and `:18` of the jsonc, or accept that a
   written `sessions.json` breaks the design schema? *Recommendation: approve the edit; the spine already says
   the runner marks the outcome in the registry entry.*
2. **G2 — the sequence diagram.** Approve the two-line edit to
   `designs/07-sequences/01-claim-and-build.puml:96` and `:99`, or ship with the diagram naming one hook call
   while the hook makes two? *Recommendation: approve the edit; the spec's own Layers section requires it.*
3. **OQ3 — the spooled-`SendMessage` clause.** The spec says a spooled report marks the outcome when the spool
   drains; no such path exists (`report_message_sent_usecase.py:28-35`, `drain_spool_usecase.py:30-33`). Drop
   the clause from the spec, or add a separate Story that spools `hook.message-sent` and calls the marker on
   drain? *Recommendation: drop it. The behaviour it describes is already the accepted fail-open one; a spooled
   message is a Story of its own.*

## Deferred items this Story unlocks

Grepped `deferred-work.md` for `turn-end`, `turn.ended`, `turn end`, `outcome`, `9.19`, `build-result`:

- **Closes `deferred-work.md:176-177`** — "`hooks.md:35` gives the `Stop` event to a Dev Agent session only,
  while every `--settings` template registers it and six Roles answer nothing." The design line now says every
  Role, and T28 makes the code call the runner for every Role. The deferred entry is satisfied.
- **Leaves open `deferred-work.md:183-184`** — a Dev `Stop` that lands mid-build writes a `blocked` result and
  no field tells that turn end from a failed build. This Story does not touch `P_BUILD_RESULT`; a Dev turn now
  reaches `hook.stop` only when the turn check allows, which does not add the field.
- **Leaves open `deferred-work.md:552`** — the design tool's six failures on `turn.ended.examples.json` and
  `obligation.overdue.examples.json`. This Story changes no design example.
- Nothing else names this Story.

## Gates and UAT

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

Then `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md` on `factory-lab`: `tart-box start`,
sync the tree with the §15 excludes, start the court in the GUI session, run the five scenarios, copy the
transcripts, `turns.jsonl`, the registry entries and the argv into `tests/uat/run/<date>-<nn>/evidence/`,
clean up the Escalation, `celestia stop`, `tart-box stop`. Record PASS/FAIL/BLOCKED per scenario in
`spec-9-19` `## Verification` and update the `tests/uat/test-plan.md:647` row.

The probes are done (`tests/uat/run/2026-12-06-04/`). Do not repeat them.
