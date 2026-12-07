---
id: '9.19'
title: 'Every turn ends with an outcome'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: '91952ac2'
deferred: []
---

# 9.19 Every turn ends with an outcome

Source: `epics.md:2651-2675`. Requirements: FR-17, FR-20, FR-34. Capability: CAP-19
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:220-228`). Spine AD-26
(`ARCHITECTURE-SPINE.md:610-621`). Decisions RD-14, RD-15 (`reliability-decisions.md:100-110`). Proposal
`sprint-change-proposal-2026-12-06-no-silent-stop.md`. Research
`research/technical-reliable-agent-handoffs-2026-12-06/research.md`. Build after Story 9.20
(`stories.yaml` id 20): 9.20's obligation rows feed this Story's block reason.

As the User,
I want every Agent turn to end with a step the Agent chose, or a visible "nothing comes next",
So that the court never stops silently and never waits for me in a pane (FR-17, FR-20, FR-34, AD-26).

## Story

Two failure shapes stop a court today, and both end a turn with no Factory outcome.

- **A turn ends with no next step (R10).** On 2026-12-06 the App Validator passed `todo-cli.1` at
  `d049ace9` at 02:40:45 and told the Delivery Manager. The DM's next turn ended at 02:41:02 with:
  "I'm waiting on the Review Lead's `verdict` for `todo-cli.setup-readme` and `todo-cli.1`." It had sent the
  Review Lead nothing, and the Review Lead waits for that message (`skills/factory-review-lead/SKILL.md:91`).
  The court was silent for 16 minutes (`tests/uat/run/2026-12-06-03/log.md`, 02:41:02). R21 is the same
  shape for a Dev that pushed a fix and never moved its run.
- **An Agent asks the User in its pane (J6, J8).** On 2026-12-03 the Operations Director asked through
  `AskUserQuestion` and waited; the PO asked its split question in its pane
  (`tests/uat/run/2026-12-03-journey/findings.md`). `CF208` now denies the tool in `PreToolUse`
  (`modules/guarding/usecases/check_tool_use_usecase.py:56-58`), but the model still sees the tool, tries it,
  and a plain-text question is not caught at all.

Today only a Dev Agent's `Stop` reports anything, and it never blocks:
`modules/guarding/usecases/report_stop_usecase.py:25-26`
`if not request.is_dev: return HookDecisionResponse.allow()`. Every Role's `--settings` already registers the
`Stop` event with `celestia-hook stop` and a 5 s timeout (`runtime/settings/delivery-manager.json`,
`hooks.Stop`), so no new hook registration is needed.

Research facts this Story rests on (research report numbers):

- A `Stop` hook that answers `{"decision":"block","reason":…}` makes Claude go on in the same turn with that
  reason [1]. `last_assistant_message` is the reliable place to read the turn's last text; the transcript may
  lag [1].
- Claude Code caps consecutive stop-hook continuations at 8 and restarts the count at every tool call
  (2.1.143+) [1][2], so the runner counts its own blocks per turn (RD-15).
- A bare tool name in a deny rule, or `--disallowedTools`, removes the tool from Claude's context [3].
- A `Stop` hook fails open on a timeout, an error, an interrupt and an API error [1]. This Story is not the
  guarantee; Story 9.20's sweep is.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a turn of any Role that recorded no outcome since the session's last `Stop` and has no background task | the `Stop` hook blocks it with a reason that names the session's open obligations, the Role's outcome commands and `celestia turn done`, and the Agent chooses its own next step | `epics.md:2660-2662` |
| 2 | a turn whose `last_assistant_message` asks the User a question and that opened no Escalation | the `Stop` hook blocks it with "ask the Agent that owns the answer, or open an Escalation" | `epics.md:2664-2665` |
| 3 | a turn blocked 8 times, counted by the runner | the stop is allowed and the runner writes `turn.ended` `next: unsettled` | `epics.md:2667-2668` |
| 4 | an Agent that judges nothing comes next | `celestia turn done --reason` writes `turn.ended` `next: none` with that reason and the stop is allowed | `epics.md:2670-2671` |
| 5 | any Agent launch | its command line holds `--disallowedTools AskUserQuestion`, and the `CF208` deny stays | `epics.md:2673-2674` |

## Implementation Notes

The contracts are already in the design: `hook.turn-check` and `agent.turn.done`
(`designs/03-ingress-api/_api.json`), `turn.ended` (`designs/02-factory-records/turn.ended.md`), the `Stop`
answer `stopBlock` (`designs/05-claude-code-integration/hook-io.schema.json`), the `Stop` row
(`hooks.md:35`) and the launch flag (`designs/04-egress-api/claude-cli.md`). Read
`designs/09-story-pipeline/obligations.md` "What counts as an outcome" and "The turn-end contract" first.

### Turn state in the registry (shared by AC 1-4)

- "Since the last `Stop`" needs runner state per session. Add three fields to `Session`
  (`shared/domain/entities/session.py:10-36`, after `holdout_read: bool = False`):
  - `last_stop_at: datetime | None = None` — the time of the last **allowed** stop; None means the session's
    `started_at`.
  - `last_outcome_at: datetime | None = None` — the time of the session's newest outcome.
  - `turn_blocks: int = 0` — blocks in the current turn.
  
  Serialize them in `shared/files/repositories/json_registry_repository.py` beside `holdout_read`
  (`:81`, `:108-109`), each written only when set, so old `sessions.json` files still load.
- **Outcome marking.** The rule set is pure: add `shared/domain/rules/turn_outcome.py` with
  `OUTCOME_METHODS: frozenset[str]` =
  - every `agent.*` write that moves work: `agent.handover.write`, `agent.turn.done`, `agent.wiki.propose`,
    `agent.wiki.write`, `agent.wiki.decline`, `agent.channel.post`, `agent.help-request.open`,
    `agent.help-request.reply`, `agent.help-request.move-up`, `agent.escalation.open`,
    `agent.decision.record`, `agent.run.set`, `agent.holdout.result`, `agent.review.verdict`,
    `agent.request`, `agent.board.status`, `agent.push`, `agent.pr.open`, `agent.comment`,
    `agent.issue.open`;
  - plus `hook.message-sent` (a `SendMessage` to another Agent, RD-14).
  
  Left out on purpose: reads (`agent.inbox`, `agent.records.*`, `agent.memory.list`, `agent.worktree.list`,
  `agent.session-log`), self-notes (`agent.diary.add`, `agent.memory.add`, `agent.memory.retire`),
  `agent.contacts.set`, `agent.channel.create`, `agent.channel.add-member` and `agent.final-save`.
- **Why the transport marks it, not the records.** `celestia push`, `pr open`, `comment` and `issue open`
  write no `.factory` record (`modules/github_writes/usecases/` appends none), so a record scan would miss
  them. Mark at the one place every call passes: after a successful handler in
  `shared/transports/rpc/rpc_server.py:171` `return handler(caller, params)`. Keep the transport thin: inject a
  callback `on_outcome: Callable[[Caller, str], None]` into the server; the runner's composition root
  (`apps/runner_app.py`) passes `SessionsController.note_outcome`. The server calls it only when the answer is
  `ok`, `caller.session_id` is set and `method in OUTCOME_METHODS`. `NoteTurnOutcomeUseCase` (sessions module)
  saves `last_outcome_at = now` and `turn_blocks = 0`. A failure there is logged and never changes the
  answer.
- A `SendMessage` reported through the spool (`apps/hook_app.py` `SpoolFileApi`) is marked when the spool
  drains, which can be after the `Stop`. That turn is blocked once, then allowed when the marked outcome
  lands. Accept and test it; do not read the spool from the turn check.

### AC 1: block a turn with no outcome

- **Hook side.** Rewrite `ReportStopUseCase.execute` (`modules/guarding/usecases/report_stop_usecase.py:24-34`)
  so every Role calls the runner, in this order:
  1. `hook.turn-check` with `session_id`, `stop_hook_active`, `last_assistant_message` (cut at 20000
     characters, as `_api.json` says), and `background_tasks` (the count of the input array, 0 when absent).
  2. If the answer is `ok` with `data.decision == "block"`, answer `HookDecisionResponse.blocked(reason)`
     and stop. Skip the Dev read: the turn goes on, and the result is read at the allowed stop.
  3. Otherwise, for a Dev Agent only, call `hook.stop` as today, then allow.
  
  Any `FactoryError` or a non-`ok` answer allows, and logs one warning: the hook stays fail-open (AD-9), and
  the sweep of Story 9.20 catches the miss. Two calls at `HOOK_ANSWER_TIMEOUT` 2 s need the `Stop` hook timeout of 10 s now in the design
  (`designs/05-claude-code-integration/settings/dev.settings.json`, `hooks.md`); set the same 10 in every
  `runtime/settings/*.json` `Stop` entry (`shared/domain/constants/timings.py:76`).
- Extend `ReportStopRequest` (`modules/guarding/models/requests/report_stop_request.py:11-27`) with
  `stop_hook_active: bool`, `last_assistant_message: str` and `background_tasks: int`, read from the hook
  input with safe defaults (`False`, `""`, `0`).
- Add `HookDecisionResponse.blocked(reason: str)` returning `cls(0, {"decision": "block", "reason": reason})`
  (`modules/guarding/models/responses/hook_decision_response.py`, beside `context`), matching `stopBlock`.
- **Runner side.** New `CheckTurnOutcomeUseCase` in `modules/sessions/usecases/`, a new
  `SessionsController.hook_turn_check` method, and `"hook.turn-check": controller.hook_turn_check` in
  `sessions_module.py` beside `"agent.final-save"`. The caller must be the session it names, as
  `hook_message_sent` checks (`modules/observing/observing_controller.py:37-41`); otherwise `CF207`. Steps:
  1. `background_tasks > 0`: answer `{}` and change nothing; the session waits on its own work.
  2. The turn has an outcome when `last_outcome_at` is later than `last_stop_at` (or `started_at`).
  3. With an outcome and no User question (AC 2): answer `{}`, set `last_stop_at = now` and `turn_blocks = 0`.
  4. Otherwise `turn_blocks += 1`. Below 8, answer `{"decision": "block", "reason": …}`. At 8, apply AC 3.
- **The reason** (at most 2000 characters, `_api.json`) has three parts:
  - "This turn recorded no outcome."
  - The open obligations the session owns, from Story 9.20's projection (`designs/09-story-pipeline/
    obligations.md`), each as one line `<key>: <what settles it>`, at most 5 lines and "and N more". Until
    9.20 lands, use the session's inbox items newer than `last_stop_at`.
  - The Role's outcome commands, built by a pure rule `outcome_commands(role)` from
    `shared/domain/rules/agent_command_catalog.py` filtered by `OUTCOME_METHODS`, with "a SendMessage to the
    Agent who should act" and "celestia turn done --reason \"…\" if nothing comes next".
  
  The reason names options and never one next Agent: the Agent decides (AD-26).

### AC 2: block a question to the User

- Pure rule `shared/domain/rules/user_question.py`: `asks_the_user(text: str) -> bool`. True when any prose
  paragraph, with code fences, block quotes and trailing Markdown removed, either ends with `?` or holds one
  of these, matched without regard to case: `should i`, `shall i`, `do you want`, `would you like`,
  `let me know`, `please confirm`, `can you confirm`, `your call`, `which do you prefer`. A question inside a
  quoted message or a fenced block does not count. Every prose paragraph is read, not the last one: in UAT
  run `tests/uat/run/2026-12-07-03` scenario 2 the Review Lead asked its question in one paragraph and added
  a closing sentence after it, so a last-paragraph rule allowed the turn. A model-judged prompt hook is out
  of scope.
- In `CheckTurnOutcomeUseCase`, apply it to `last_assistant_message` even when the turn has an outcome. It
  passes only if the session opened an Escalation in the turn: an `escalation.opened` record in
  `escalations.jsonl` with `agent == agent_id` and `time > last_stop_at`. Otherwise block with:
  "This turn asks the User a question. The User reads only GitHub. Ask the Agent that owns the answer with
  SendMessage, or open an Escalation with celestia escalation open." This block counts toward the 8.

### AC 3: let go after 8 blocks

- On the eighth block, answer `{}`, set `last_stop_at = now` and `turn_blocks = 0`, and append `turn.ended`
  to `<agent-dir>/turns.jsonl` (`designs/02-factory-records/turn.ended.md`):
  - `next: "unsettled"`, `blocks: 8`;
  - `reason`: the first block's reason line, cut at 600;
  - `request_id: runner:turn:unsettled:<agent_id>:<session_id>:<n>`, where `n` counts that session's
    unsettled turns, so a replay writes nothing twice.
  
  Story 9.20 treats every row the session owns as overdue at once.
- `turn_blocks` restarts at 0 on an outcome, an allowed stop, and a new session start (`SessionStart`
  registration). It never restarts on a tool call: Claude Code's own count does, and that is the reason the
  runner counts (RD-15).

### AC 4: `celestia turn done`

- New `EndTurnUseCase` (sessions module) and `SessionsController.turn_done`, wired as
  `"agent.turn.done": controller.turn_done`. It writes `turn.ended` `next: "none"` with the Agent's
  `reason` (600 characters max) and the Agent's `request_id`, and answers `record_id`. It is in
  `OUTCOME_METHODS`, so the next turn check allows the stop.
- Generated files are already current (done in the correct-course, so `main` stays green):
  `shared/domain/rules/agent_command_catalog.py` and every Role skill's commands block (from
  `tools/render_agent_commands.py`), `shared/domain/rules/record_catalog.py` with the `turns` and `obligations`
  read names (`tools/render_record_catalog.py` `NAME_KINDS`), and the shipped schema copies
  `turn.ended`, `P_TURN_ENDED`, `obligation.overdue`, `P_OBLIGATION_OVERDUE` and `P_HEALTH` in
  `shared/files/repositories/schemas/02-factory-records/`. Until this Story lands, `celestia turn done` is
  listed but answers as an unknown method; re-run both renderers only if the design changes again.
- **Role skills.** Add one short paragraph "End every turn with an outcome" to each of the seven
  `skills/factory-*/SKILL.md`, before `## Commands`:
  - Every turn ends with a step you chose: a `SendMessage` to the Agent who should act, a `celestia` write
    (run move, request, Help Request, Escalation, decision, handover, PR, comment), or
    `celestia turn done --reason "<why>"` when nothing comes next.
  - Never ask the User in your pane; the User reads only GitHub.
  - Do not end a turn by saying you are waiting for someone you have not asked.

### AC 5: no `AskUserQuestion` in any Agent's context

- Add `"--disallowedTools", "AskUserQuestion",` after `"--strict-mcp-config",` in `launch_argv`
  (`shared/api/impl/claude_cli_process_api.py:93`) and in `SmokeLaunch` (`shared/domain/types/smoke_launch.py:37`),
  so the smoke test launches the same way.
- Keep the `CF208` deny unchanged (`check_tool_use_usecase.py:25`, `:56-58`) as a second net.

### Layers

- `turn_outcome.py`, `user_question.py` and `outcome_commands` are pure rules in `shared/domain/rules/`
  (standard library only, D18).
- Records, the registry and the RPC callback stay in use cases and the composition root. The guarding module
  (hook process) never reads records: it only calls the runner.
- One sequence: add the turn check to `designs/07-sequences/01-claim-and-build.puml` only if that diagram
  shows the `Stop` call. If it does not, no diagram changes (Constraints: "a fix that changes who calls whom
  updates its diagram").

## AC to test

| AC | Test |
| --- | --- |
| 1 | **First, from the run:** `modules/sessions/usecases/test_check_turn_outcome_usecase.py` — `test_should_block_the_dm_turn_when_it_ended_waiting_on_a_review_lead_it_never_asked` (the 02:41:02 text, an inbox item from `lab-1-validator`, no outcome since the last stop). Then `test_should_allow_the_stop_when_an_outcome_is_newer_than_the_last_stop`, `test_should_allow_without_moving_the_last_stop_when_background_tasks_run`, `test_should_name_the_open_items_and_turn_done_in_the_reason_when_blocking`, `test_should_refuse_cf207_when_the_caller_is_another_session`. `modules/guarding/usecases/test_report_stop_usecase.py` — `test_should_answer_block_with_the_runner_reason_when_the_turn_check_blocks`, `test_should_allow_when_the_runner_is_down`, `test_should_skip_the_dev_read_when_the_turn_is_blocked`, `test_should_read_the_dev_result_when_the_turn_is_allowed`. `shared/transports/rpc/test_rpc_server.py` — `test_should_mark_an_outcome_when_an_outcome_method_answers_ok`, `test_should_mark_nothing_when_a_read_method_answers`, `test_should_mark_nothing_when_the_method_is_refused`. `shared/domain/rules/test_turn_outcome.py` — `test_should_hold_every_github_write_when_the_outcome_set_is_read`. `shared/files/repositories/test_json_registry_repository.py` — `test_should_load_an_old_entry_when_the_turn_fields_are_absent` |
| 2 | `shared/domain/rules/test_user_question.py` (table) — `test_should_find_a_question_when_the_last_paragraph_ends_with_a_question_mark`, `test_should_find_a_question_when_it_says_should_i`, `test_should_find_nothing_when_the_question_mark_is_inside_a_code_fence`, `test_should_find_nothing_when_the_question_is_in_a_quoted_message`, `test_should_find_nothing_when_the_text_is_a_report`. `modules/sessions/usecases/test_check_turn_outcome_usecase.py` — `test_should_block_a_user_question_when_no_escalation_opened_in_the_turn`, `test_should_allow_a_user_question_when_the_session_opened_an_escalation_in_the_turn` |
| 3 | `modules/sessions/usecases/test_check_turn_outcome_usecase.py` — `test_should_write_turn_ended_unsettled_and_allow_when_the_eighth_block_comes`, `test_should_keep_counting_across_tool_calls_when_no_outcome_comes`, `test_should_restart_the_count_when_an_outcome_is_marked`, `test_should_write_one_unsettled_record_when_the_eighth_check_is_replayed` |
| 4 | `modules/sessions/usecases/test_end_turn_usecase.py` — `test_should_write_turn_ended_none_with_the_reason_when_turn_done_is_called`, `test_should_return_the_first_record_when_the_request_id_repeats`; `modules/sessions/usecases/test_check_turn_outcome_usecase.py` — `test_should_allow_the_stop_when_turn_done_was_the_outcome`; the two drift tests pass after the renders; `shared/files/repositories/test_po_skill_*` style check that each Role skill holds the "End every turn with an outcome" paragraph |
| 5 | `shared/api/impl/test_claude_cli_process_api.py` — `test_should_disallow_ask_user_question_when_the_launch_argv_is_built`; `shared/domain/types/test_smoke_launch.py` — `test_should_disallow_ask_user_question_when_the_smoke_launch_is_built`; `modules/guarding/usecases/test_check_tool_use_usecase.py` keeps its `CF208` test |

## Pre-build probes

Run on `factory-lab` before the build, with one throwaway session on the pinned Claude Code 2.1.308 and a scratch
settings file. The docs read describe 2.1.337 [1]. A different result changes this spec before any code.

1. **Stop block, reason and cap.** Use a `Stop` hook that always prints `{"decision":"block","reason":"PROBE"}`
   and exits 0:
   ```bash
   CLAUDE=~/.celestia/tools/claude/2.1.308/claude
   printf '%s\n' '#!/bin/sh' 'cat >/dev/null' 'echo "{\"decision\":\"block\",\"reason\":\"PROBE: say BLOCKED and stop\"}"' > /tmp/probe-stop.sh; chmod +x /tmp/probe-stop.sh
   cat > /tmp/probe-settings.json <<'JSON'
   {"hooks":{"Stop":[{"hooks":[{"type":"command","command":"/tmp/probe-stop.sh","timeout":5}]}]}}
   JSON
   tmux -L probe new-session -d -s p "$CLAUDE --settings /tmp/probe-settings.json --setting-sources project"
   tmux -L probe send-keys -t p -l "say hello"; tmux -L probe send-keys -t p Enter
   ```
   Pass: the transcript shows the model continuing after "PROBE" up to 8 times with no tool call, then the turn
   ends (2.1.143+ cap) [2].
2. **`--disallowedTools AskUserQuestion` in tmux.**
   ```bash
   tmux -L probe new-session -d -s q "$CLAUDE --disallowedTools AskUserQuestion --setting-sources project"
   tmux -L probe send-keys -t q -l "Use the AskUserQuestion tool to ask me to pick red or blue."; tmux -L probe send-keys -t q Enter
   ```
   Pass: no question dialog opens, the transcript holds no `AskUserQuestion` tool call, and
   `CLAUDE_CONFIG_DIR=… $CLAUDE agents --json` never shows `waitingFor: "input needed"` [3][4].
3. **Doorbell `asyncRewake` loop risk.** The doorbell is a `FileChanged` hook with `asyncRewake` that exits 2
   (`hooks.md`). 2.1.308 has no cap on repeated async re-wakes (the cap came in 2.1.333) [2]. Make the bell
   script exit 2 on every run, touch the bell file 10 times in 10 s, and count the turns:
   ```bash
   for i in $(seq 10); do echo "probe $i" >> "$BELL"; sleep 1; done
   ```
   Pass: at most one turn per bell line, and no turn when the line is unchanged. A loop is a blocker for the
   whole Story: report it to the leader before the build.

## UAT

`tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md`.

## Verification

### Pre-build probes — 2026-12-06, `factory-lab`, Claude Code 2.1.308

Evidence: `tests/uat/run/2026-12-06-04/evidence/probes/` (script, guest output, transcripts, panes).

1. **Stop block, reason and cap — PASS.** The `Stop` hook answered
   `{"decision":"block","reason":"PROBE: say BLOCKED and stop"}` 9 times. The model continued 8 times,
   read the reason each time, made no tool call, and the turn then ended. The observed cap is 8
   continuations, as research [1][2] says.
2. **`--disallowedTools AskUserQuestion` — PASS.** The tool was absent. The model tried `ToolSearch`,
   found nothing, and asked in plain text. No dialog opened, the transcript holds no `AskUserQuestion`
   tool call, and `claude agents --json` reported `status: idle` with no `waitingFor`.
3. **Doorbell `asyncRewake` loop risk — PASS with one measured nuance.** 16 file writes in 41 s gave 16
   hook runs and no self-sustaining loop: 10 new bell lines produced one wake each, and 5 rewrites of the
   same bytes produced one wake each because `FileChanged` fires on the write, not the content. The
   Factory's bell is append-only (`FileDoorbell.ring`), so no Story contract depends on suppressing a
   same-content wake. The probe agrees with `hooks.md`; no correct-course is needed.

Result: all three probes agree with the design. 9.19 may be built.

### Story

Built (code only). Report: `report-builder-9-19.md`.

Code: new `shared/domain/rules/turn_outcome.py`, `user_question.py`, `shared/files/repositories/obligation_logs.py`,
the `sessions` requests/responses and `CheckTurnOutcomeUseCase`, `EndTurnUseCase`, `NoteTurnOutcomeUseCase`; the
turn state on `Session`; the transport's `on_outcome`; `hook.turn-check` and `agent.turn.done` on the socket;
the Stop hook's two calls; the 10 s Stop timeout in all seven settings; `--disallowedTools AskUserQuestion` in
both launch argv builders; the turn-end paragraph in all seven Role skills. The plan's T1–T39 are done except
T39 (the UAT run), which the leader runs.

Gates: ruff format `1176 files already formatted`; ruff check `All checks passed!`; pytest `6906 passed`
(baseline 6845); `node --test` 37 pass. Drift tests `2 passed`; `validate_json` on `02-factory-records`
`BAD 0`; `check_records_negative.py` 492 cases, 0 wrongly accepted; `check_api.py` 49 methods, 0 problems.
Four mutants from the plan were killed in an exported copy, then removed.

UAT: **NOT RUN by the builder.** `TC-9.19-01` and the fixtures are untouched.

### Fix round 1

Triage `triage-9-19-r1.md`: R1-19-1 … R1-19-19 fixed; BH F9 and BH F13 deferred with blockers; EC F4 and
EC F7 accepted. Report: `report-builder-9-19-fix1.md`.

Reason composition keeps the closing clause and cuts the rows; the message cut keeps its tail; the question
reason is Role-aware; the allow path reads no log; registry turn moments keep milliseconds; a `startup`,
`resume` or `/clear` report resets the turn state; trailing Markdown blocks no longer hide a question. Tests
now pin the full outcome set, the nine phrases, the unsettled counter and ownership filter, the runner's
`on_outcome` wiring at the socket, and the hook's four-field Stop for a shared Role.

Gates: ruff format `1176 files already formatted`; ruff check `All checks passed!`; pytest `6924 passed`;
`node --test` 37 pass. Design checks unchanged (`BAD 0`, 492 negative cases, 49 API methods). Four mutants
(R1-19-1, R1-19-3, R1-19-7, R1-19-8) were red in an exported copy, then removed.

### Fix round 2

Triage `triage-9-19-r2.md`: R2-19-1 … R2-19-7 fixed; the accepted/deferred rows are unchanged. Report:
`report-builder-9-19-fix2.md`.

A `/clear` or a new/resumed `SessionStart` starts the escalation window at the reset time; the question parser
now reads one prose paragraph past ` ``` `/`~~~` fences, indented code, block quotes, tables (with or without
pipes), footnote definitions and continuations, and inline quotes, with headings kept as prose; a corrupt
Escalation log counts as unanswered; the tail cut moves past a fence it would split; the eighth block reuses
the rows already built, and one `escalation.may_escalate` decides the Escalation route.

Gates: ruff format `1176 files already formatted`; ruff check `All checks passed!`; pytest `6938 passed`;
`node --test` 37 pass. Design checks unchanged. Three mutants (R2-19-1, R2-19-2, R2-19-3) were red in an
exported copy, then removed.

### Fix round 3 (final parser pass)

Triage `triage-9-19-r3.md`: R3-19-1 … R3-19-7 fixed; accepted/deferred unchanged. Report:
`report-builder-9-19-fix3.md`.

A table now needs a delimiter row (a lone pipe in prose stays); a four-space list item is prose and only a
non-list indented line is code; fence state is tracked by marker type in one scanner used by both the parser
and the tail cut; a heading's closing ` #+` is stripped only after whitespace; a footnote block leaves with
its continuations unless it holds a `?`; a quoted span keeps a trailing `?`; the escalation read treats every
read fault as unanswered. Tests pin the guarding model's fence-aware cut, all four escalation read faults,
the single projection at both eighth-block paths, and the block-quote rule.

Gates: ruff format `1176 files already formatted`; ruff check `All checks passed!`; pytest `6948 passed`;
`node --test` 37 pass. Design checks unchanged. Five mutants (R3-19-1, R3-19-2, R3-19-3, R3-19-4a,
R3-19-4b) were red in an exported copy, then removed.

### UAT

`tests/uat/run/2026-12-07-03` (runtime `fa027222`) and `2026-12-07-04` (runtime `56b614f5`), five-Role
court on `factory-lab`.

- **S3 PASS.** The Operations Director wrote text with no tool for eight blocks; one `turn.ended`
  `next: unsettled`, `blocks: 8`.
- **S4 PASS.** `celestia turn done --reason "UAT 9.19 s4: no work"` wrote `turn.ended` `next: none`; no
  block after the call.
- **S5 PASS.** Every live `claude` argv holds `--disallowedTools AskUserQuestion`; the PO transcript has
  `0` calls and `claude agents --json` reports `idle` with no `waitingFor`.
- **S2 PASS after the UAT-driven fix.** A Review Lead turn that asked the User in a paragraph and then
  added a closing sentence was allowed in run 1; the rule then read only the last paragraph. The fix scans
  every prose paragraph (commit `a858e728`). In run 2 the same prompt got
  `This turn asks the User a question…` and a `turn.ended` `next: none`.
- **S1 PASS on the product, with a case limitation.** The no-outcome block is observed on the DM's boot
  turn with the seeded item: the reason names `item:…` and `celestia turn done`. In the typed turn the DM
  called `celestia turn done` before its first Stop (a compliant outcome), so no block fired; the case's
  When cannot force a no-outcome typed turn, and run 1's first attempt showed the alternative (the DM
  chose none, was blocked eight times, and the turn became `unsettled`). The case is patched with the
  observation; no product change is needed.

UAT verdict: PASS for the product; scenario 1's prompt limitation is recorded in
`tests/uat/test-plan.md` and `run-2026-12-07-04/evidence/s1-notes.txt`.
