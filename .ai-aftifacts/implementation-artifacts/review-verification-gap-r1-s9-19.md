# Verification gap review — Story 9.19, round 1

- **Lens:** Verification Gap Finder (`review-prompts/verification-gap.md`).
- **Range:** `216de3ea...4bc27640`, docs head `ee46e3b5`, branch `feat/epic-9-reliability`.
- **Read at:** `ee46e3b5`.
- **Inputs:** `spec-9-19`, `plan-9-19.md`, `report-builder-9-19.md`, `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md`.

## Method

Read every new and changed source and test file in the range. Ran the Story's 56 targeted tests (all pass). Ran two of the builder's mutants in an exported copy under `/tmp` and removed the copy. Ran four extra mutants of my own to test whether the suite can see the changed behavior. Read the archived run evidence for 2026-12-06-03.

## Findings

### 1. The AC 1 reproduction uses a turn state the run evidence contradicts, so the R10 turn would be allowed

- **Changed surface:** the AC 1 block rule `turn_outcome`/`CheckTurnOutcomeUseCase`; `OUTCOME_METHODS` holds `"agent.run.set"` (`runtime/celestia/shared/domain/rules/turn_outcome.py:34`), and `CheckTurnOutcomeUseCase` allows the stop when any marked write landed after `last_stop_at` (`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:73-81`).
- **Impacted site:** `test_should_block_the_dm_turn_when_it_ended_waiting_on_a_review_lead_it_never_asked` (`.../test_check_turn_outcome_usecase.py:90-113`), the named reproduction of the 02:41:02 silent stop.
- **Existing test evidence:** the fixture sets `LAST_OUTCOME = 02:34` (`test_check_turn_outcome_usecase.py:26`) and `last_stop_at = 02:39` (`:25`). The run log records the same turn doing `agent.run.set` work: `tests/uat/run/2026-12-06-03/log.md:28` "02:40:45 Validator: todo-cli.1 passes", `:30` "02:40:48 DM claimed setup-gitignore and setup-pr-template into lab-1", `:29` "02:41:02 DM waiting on the Review Lead's verdict". `celestia run set` is `agent.run.set` (`runtime/celestia/shared/domain/rules/agent_command_catalog.py:820-821`), and two claims answered before the 02:41:02 Stop.
- **Missing verification:** no test feeds a turn that made a work-moving write in the same turn and then ended with waiting text. The fixture's `last_outcome_at` is earlier than the real claim, so the replayed entry never holds the state the run had.
- **Demonstration:** set `last_outcome_at` to 02:40:48 in `_dm_session`. `has_outcome` becomes true, the text asks no question, so `execute` returns `{}` and the DM's silent wait is allowed. The test that carries the Story's name would fail, because the real turn was not outcome-free. No other test covers the waiting text after a `run.set`.
- **Consequence:** the rule as built lets the exact silent stop R10 describes pass, because a claim is an outcome even when the Agent asked nobody. UAT scenario 1 avoids this only by ordering the DM to make no write. AC 1 is therefore not proven by its named evidence, and the Story's stated failure survives.
- **Disposition:** `patch` — correct the `## AC to test` premise and the UAT's Given, or add a test built from the real 02:40:48 state that states what the Factory should do when a turn claimed work and asked nobody. If the intended rule is "an outcome that moved work but asked nothing still blocks", that is a rule change for `bmad-correct-course`, not a test-only fix.

### 2. The outcome marking at its only production site is untested; removing the wiring leaves every test green

- **Changed surface:** `RpcServer(..., on_outcome=sessions_controller.note_outcome)` at `runtime/celestia/apps/runner_app.py:874`; this callback is the only thing that writes `last_outcome_at`.
- **Impacted site:** every real Agent write served by the runner (`runtime/celestia/apps/runner_app.py:874`).
- **Existing test evidence:** `test_rpc_server.py:519-560` passes its own `on_outcome` into `serving()`; `test_sessions_module.py:213-220` tests `SessionsController.note_outcome` against a fake use case; `test_note_turn_outcome_usecase.py` tests the use case. None of the tests that build the real runner (`runtime/celestia/apps/test_runner_app.py`, e.g. `:1112-1146`) asserts `last_outcome_at` or `turn_blocks` after an ok write.
- **Missing verification:** a test that builds the runner and asserts `registry.sessions()[0].last_outcome_at` moved after an `agent.*` write answers `ok`.
- **Demonstration:** I deleted the `on_outcome=` line in an exported copy and ran `runtime/celestia/apps/test_runner_app.py`: `56 passed`. Every outcome mark is gone in production, and the suite reports no failure. A later regression of the same one line ships.
- **Consequence:** without the callback every turn blocks 8 times and writes `turn.ended` `next: unsettled`. All unit tests pass; only UAT scenario 1 and 4 would notice. This is a false pass on the central mechanism of AC 1.
- **Disposition:** `patch` — extend one existing `test_runner_app` case (the `agent.issue.open` or `agent.entry` test) to assert the session's `last_outcome_at` moved.

### 3. The outcome set is only partly pinned; deleting a real Role write from it passes every Story test

- **Changed surface:** `OUTCOME_METHODS` (`runtime/celestia/shared/domain/rules/turn_outcome.py:17-41`).
- **Impacted site:** `outcome_commands` and the turn check that reads the set.
- **Existing test evidence:** `test_should_hold_every_github_write_when_the_outcome_set_is_read` (`.../test_turn_outcome.py:43-55`) checks only `{push, pr.open, comment, issue.open}` plus `turn.done` and `message-sent`; `test_should_list_the_role_commands...` (`:58-75`) pins the DM's first five commands. `agent.review.verdict`, `agent.escalation.open`, `agent.decision.record`, `agent.run.set`, `agent.holdout.result`, `agent.board.status`, `agent.help-request.reply` and `agent.help-request.move-up` are not asserted as members.
- **Missing verification:** one exact expected set (or one parametrized membership table) for all 21 methods.
- **Demonstration:** I deleted `"agent.review.verdict"` from `OUTCOME_METHODS` and ran the four Story test files: `59 passed`. A Review Lead's verdict stops marking the turn, so the next Stop blocks a turn that did real work, and no test fails.
- **Consequence:** a regression to the set silently blocks real work and drives turns to `unsettled`, with a green suite.
- **Disposition:** `patch` — add a table that names all 21 methods and the excluded reads/self-notes.

### 4. The question-phrase table is generated from the constant under test, so a removed phrase cannot fail the table

- **Changed surface:** `QUESTION_PHRASES` (`runtime/celestia/shared/domain/rules/user_question.py:9-19`).
- **Impacted site:** `test_should_find_a_question_when_the_paragraph_holds_a_handoff_phrase` (`runtime/celestia/shared/domain/rules/test_user_question.py:63-76`).
- **Existing test evidence:** `@pytest.mark.parametrize("phrase", QUESTION_PHRASES)` derives its cases from the production tuple.
- **Missing verification:** a fixed nine-phrase list in the test.
- **Demonstration:** I deleted `"your call"` from `QUESTION_PHRASES` and ran `test_user_question.py` plus the turn-check tests: `26 passed`. The row for the deleted phrase disappears with the phrase.
- **Consequence:** the AC 2 rule can shrink silently; an Agent that writes "your call" is no longer blocked and the pane question is lost.
- **Disposition:** `patch` — spell the nine phrases in the test.

### 5. The unsettled request-id counter and its replay rule are not verified; the "replayed" test never replays the eighth check

- **Changed surface:** `number = 1 + sum(...)` and `request_id = f"{RUNNER}:turn:unsettled:...:{number}"` (`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:127-141`).
- **Impacted site:** `test_should_write_one_unsettled_record_when_the_eighth_check_is_replayed` (`.../test_check_turn_outcome_usecase.py:256-268`).
- **Existing test evidence:** the first `execute` starts at `turn_blocks=7`, writes one row, and sets `turn_blocks=0` and `last_stop_at=NOW`. The second `execute` therefore starts a new turn at `turn_blocks=1` and returns `block`; it cannot reach the unsettled branch. The test's `count(TURNS) == 1` passes because the second call never wrote, not because a replay was deduplicated. No test starts with an existing unsettled row.
- **Missing verification:** a case with one earlier `turn.ended` `next: unsettled` for the same session, asserting the next eighth block writes `...:2`; and a true duplicate call at the unsettled branch.
- **Demonstration:** I replaced the whole `number = 1 + sum(...)` expression with `number = 1` and ran the check and registry tests: `31 passed`. The per-session counter is unpinned.
- **Consequence:** the AC 3 rule "n counts that session's unsettled turns, so a replay writes nothing twice" is unverified. A regression makes every unsettled turn reuse `...:1`; the real store then refuses the row (CF104) and `_write_unsettled` logs and drops it, so later unsettled turns leave no record.
- **Disposition:** `patch` — add the two cases above.

### 6. The ownership filter in the reason is unpinned; another Agent's rows can enter the block reason

- **Changed surface:** `_rows` returns `tuple(row for row in rows if row.owner == entry.agent_id)` (`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:119`).
- **Impacted site:** the block reason built at `:78-85`.
- **Existing test evidence:** every check test seeds only DM-owned inbox items (`test_check_turn_outcome_usecase.py:59-68`, `:142-160`); no case has a row owned by another Agent.
- **Missing verification:** a case with one row owned by another Agent, asserting it is absent from the reason.
- **Demonstration:** I replaced the filter with `tuple(rows)` and ran the 12 check tests: `12 passed`.
- **Consequence:** the reason can name obligations the session does not own, contrary to AC 1's "the session's open obligations", and can push the 5-row cap and the 2000-character cut with rows that are not the Agent's.
- **Disposition:** `patch` — add one other-owner row to `test_should_name_the_open_items_and_turn_done...` and assert its key is absent.

### 7. `test_should_allow_the_stop_when_turn_done_was_the_outcome` is a duplicate and proves nothing about `turn done`

- **Changed surface:** none; the test only re-runs the newer-outcome state.
- **Impacted site:** `runtime/celestia/modules/sessions/usecases/test_check_turn_outcome_usecase.py:271-280`.
- **Existing test evidence:** it sets `last_outcome_at=NEWER_OUTCOME` and asserts `{}`, exactly like `test_should_allow_the_stop_when_an_outcome_is_newer_than_the_last_stop` (`:116-127`). It never calls `EndTurnUseCase` and never writes `agent.turn.done`.
- **Missing verification:** a sequence test, `EndTurnUseCase.execute` (or `note_outcome(caller, "agent.turn.done")`) followed by `CheckTurnOutcomeUseCase.execute`, asserting the second allows. The generic path is pinned elsewhere (`"agent.turn.done" in OUTCOME_METHODS`, and the RPC marking test with `agent.channel.post`), so this is redundant rather than a hole.
- **Consequence:** the named AC 4 link reads as coverage it does not provide.
- **Disposition:** `patch` — make it the two-step sequence, or delete it and keep the membership assertion.

### 8. The `turn done` reason cap and the skill paragraph placement are untested

- **Changed surface:** `REASON_LIMIT = 600` in `runtime/celestia/modules/sessions/models/requests/end_turn_request.py:8,28`; the `## End every turn with an outcome` heading placement before `## Commands` in the seven skills.
- **Impacted site:** `test_end_turn_usecase.py:23-55` (short reason only); `test_turn_end_skill.py:22-35` (content only; `po_skill_section.section` finds the heading wherever it sits).
- **Missing verification:** one 601-character request refused with CF101; one assertion that the heading index is less than the `## Commands` index in each skill.
- **Demonstration:** raising `REASON_LIMIT` to 60000, or moving the paragraph below `## Commands`, leaves both files green; I did not run this mutant because the behavior is directly visible in the source.
- **Consequence:** `_api.json`'s limit and the spec's placement drift without a failing test.
- **Disposition:** `defer` — low value; the schema copy and the drift tests bound the risk today.

## AC to automated test map

| AC | Test that can fail | Gap |
| --- | --- | --- |
| 1 | 14 tests named in the spec; all present and passing | The 02:41:02 fixture contradicts the run (finding 1); the production wiring is untested (finding 2); the outcome set is partly unpinned (finding 3); ownership unpinned (finding 6) |
| 2 | 7 tests; table exists and runs | The table shrinks with the constant (finding 4) |
| 3 | 4 tests; eighth block, count reset and write are asserted | The counter and the replay are not exercised (finding 5) |
| 4 | 3 tests plus the skill test over seven Roles | The named test is a duplicate (finding 7); the 600 cap and the placement are untested (finding 8) |
| 5 | `test_claude_cli_process_api.py`, `test_smoke_launch.py`, `test_runner_app.py` exact argv | Both paths are asserted: the parametrized start/resume test covers `--resume`, and the exact argv tests cover the real launch and the smoke launch. The `CF208` test is unchanged and present. |

## Named tests

The spec's `## AC to test` table names **30** tests, not 23; all 30 exist by exact name and pass. The builder's per-AC table and the spec agree. Two builder mutant claims were spot-checked in `/tmp` and are true: dropping `entry.last_outcome_at > since` killed 5 tests including `test_should_block_the_dm_turn...`; dropping `method not in OUTCOME_METHODS` killed `test_should_mark_nothing_when_a_read_method_answers`. The copy was removed.

## Proven only by the UAT

- AC 1, "the Agent chooses its own next step" after a real block: the unit tests prove the hook's answer, not that Claude continues and the Agent acts on it.
- AC 1 and AC 4 at the real socket: that an ok write actually marks the outcome through `runner_app`'s wiring (finding 2). UAT scenario 1's `turn_blocks 0` and scenario 4 are the only checks that see it.
- AC 3 at 8 blocks: the runner counting across Claude's own continuation cap, and the turn actually ending after the eighth block.
- AC 5's "no Agent is offered the tool": the unit tests prove the argv text; only the UAT proves the tool is absent from the model's context and no dialog opens.

## Other findings

- The spec says a `SendMessage` "reported through the spool" is marked when the spool drains, but `DrainSpoolUseCase.execute` drops every method except `hook.alert` (`runtime/celestia/modules/observing/usecases/drain_spool_usecase.py:32-37`), and `ReportMessageSentUseCase` never spools. The reachable path is the socket (`PostToolUse`), which the RPC server marks. The spec sentence does not describe the code, and no test covers the spool sentence. This is a document defect, not a missing behavior.

## Counts and verdict

- High: 1. Medium: 5. Low: 2.
- Blocking: finding 1 (the named AC 1 evidence does not reproduce the run, and the rule allows that exact turn).
- Verdict: **CHANGES REQUIRED**. Finding 2 must close before merge; findings 3–6 are false passes worth a cheap patch in the same round.
