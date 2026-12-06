# Verification gap review — Story 9.19, round 2 (fix diff)

- **Lens:** Verification Gap Finder (`review-prompts/verification-gap.md`).
- **Range:** `ee46e3b5...74e0235e` (code `74e0235e`), docs head `0e4234ad`, branch `feat/epic-9-reliability`.
- **Read at:** `0e4234ad`.
- **Inputs:** `review-verification-gap-r1-s9-19.md`, `triage-9-19-r1.md`, `report-builder-9-19-fix1.md`,
  `spec-9-19`, `TC-9.19-01`.
- **Scope:** only the round-1 rows. A row the round-1 review closed stays closed.

## Method

Read every changed source and test file in the fix diff. Ran the nine Story test files that hold the
changed behavior: 196 passed. Ran four mutants in an exported copy under `/tmp` and removed the copy.

| Mutant | Where | Result |
| --- | --- | --- |
| Drop `> since` from `has_outcome` | `check_turn_outcome_usecase.py:76` | RED, 6 failed, including the named 02:41:02 test |
| Delete `on_outcome=sessions_controller.note_outcome` | `runner_app.py:874` | RED, `test_should_allow_the_turn_when_turn_done_was_the_outcome` |
| Drop the ownership filter in `_rows` | `check_turn_outcome_usecase.py:135` | RED, the reason test |
| Read the registry a second time inside `_rows` | `check_turn_outcome_usecase.py:122` | GREEN, 17 passed — this is finding 1 |

## Round-1 row closure

| Row | Claim to check | Evidence read | State |
| --- | --- | --- | --- |
| R1-19-1 | The limit test asserts the closing clause | `test_turn_outcome.py:128-139` asserts length, `celestia turn done`, `--reason`, `Decide the next step`; `no_outcome_reason` composes `_closing_clause` first and gives rows `REASON_LIMIT - len(headline) - len(closing) - 2` (`turn_outcome.py:81-120`). Measured worst case (DM, five rows, 300-char summaries): 1997 chars, all five keys present. | closed |
| R1-19-2 | The fixture holds the real claim and a synthetic stop, and asserts the block | `test_check_turn_outcome_usecase.py:140-164`: claim at `CLAIM_AT` 02:40:48 in `runs/todo-cli.setup-readme/state.jsonl`, comment names 02:40:50 as the synthetic boundary, `last_outcome_at=CLAIM_AT` < `last_stop_at=BOUNDARY`, asserts `block`. The `> since` mutant turns it red. | closed |
| R1-19-3 | The long-message test ends in a question and the tail is kept | Both request models use `message[-MESSAGE_LIMIT:]` (`check_turn_outcome_request.py:39`, `report_stop_request.py:46`); `test_check_turn_outcome_usecase.py:257-269` sends 26000 x's plus a question, asserts 20000 retained and the question block; the guard test asserts `endswith("Should I park todo-cli.1?")`. | closed |
| R1-19-4 | The PO test | `test_turn_outcome.py:168-179` asserts the PO reason ends at `with SendMessage.`, and `:182-193` asserts the allowed and refused Role sets exactly. | closed |
| R1-19-6 | A socket-level `agent.turn.done` then `hook.turn-check` | `test_runner_app.py:2352-2386` calls both through the real composition root, asserts the stop allows, `last_outcome_at` is set and `turn_blocks` is 0. With the wiring mutant it fails, and `agent.turn.done` leaving `OUTCOME_METHODS` would fail it through `rpc_server.py:181-193`. | closed |
| R1-19-9 | The wiring assertion | The same test asserts `target.server._on_outcome.__func__ is SessionsController.note_outcome` (`:2386`), and the behavioral half (`check["data"] == {}`) is red under the wiring mutant. | closed |
| R1-19-10 | The full outcome set | `test_turn_outcome.py:22-64` holds a literal 21-method `EXPECTED_OUTCOMES` and a 14-method excluded set; `:90` asserts equality, `:85-89` asserts no excluded method is a member. Deleting one member fails it. | closed |
| R1-19-11 | All nine phrases pinned in the test | `test_user_question.py:7-17` is a literal tuple, not the production constant; `:75-90` parametrizes over it, so a removed phrase fails its own case. | closed |
| R1-19-12 | `blocks: 8`, one record, and the counter | `test_check_turn_outcome_usecase.py:304` asserts `blocks == 8` and `:299-302` one record; `:310-322` starts with an earlier `unsettled` row and asserts `...:2`. `number = 1` would fail the `:2` case. | closed |
| R1-19-13 | The foreign row is absent | `test_check_turn_outcome_usecase.py:212-223` adds a PO-path row, whose obligation owner is the path folder (`obligations.py:164`), so the filter excludes it. The unfiltered mutant is red. | closed |
| R1-19-15 | Every outcome class in the skill section | `test_turn_end_skill.py:28-48` takes only the section (`po_skill_section.section`), then asserts all 13 classes. A removed class fails. | closed |
| R1-19-16 | The check reads the registry once | No test counts `sessions()` calls or answers a different list on a second call. The only read counter is `ReadingRecords`, for the record logs (`test_check_turn_outcome_usecase.py:55-68, 193-202`). The second-read mutant is green. | **OPEN** |
| R1-19-17 | A non-Dev Stop reaches `hook.turn-check` with the four fields | `test_hook_app.py:498-520` uses the Review Lead environment, the runner up (`_main` default `with_runner=True`, `:115-126`), asserts exactly one call and the four params with `background_tasks: 1`. | closed |

## Finding

### The one-snapshot fix of R1-19-16 has no test; a second registry read leaves every test green

- **Changed surface:** `sessions = tuple(self._registry.sessions())` once, passed to `_entry` and `_rows`
  (`runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:71-72, 87, 94`).
- **Impacted consumer:** `_rows` hands that list to `open_obligations` (`:131`), and
  `obligations._idle` (`runtime/celestia/shared/domain/rules/obligations.py:563-565`) picks the validating
  row's owner from it.
- **Existing test evidence:** no test in `test_check_turn_outcome_usecase.py` asserts a registry read count,
  and none returns two different session lists. A repo search for a counting registry fake found only
  `CountingRecords` in `modules/delivery/usecases/test_announce_release_usecase.py`, which counts records,
  not sessions.
- **Missing verification:** a registry fake that answers one list at `_entry` and a different list at
  `_rows` (for example, the App Validator idle at the first read and busy at the second), with an assertion
  that the reason keeps the row the first snapshot gives the DM.
- **Demonstration:** in a `/tmp` copy I added `sessions = tuple(self._registry.sessions())` at the top of
  `_rows`, which restores the double read. `test_check_turn_outcome_usecase.py`: **17 passed**.
- **Consequence:** a save that lands between the entry and the rows can make the projection choose the
  validating row's owner from a newer session list. The DM then loses a row it owns, or the reason names an
  owner the entry snapshot does not agree with. This is the exact fault the row was fixed for, and the suite
  would stay green.
- **Disposition:** `patch` — add the two-answer `FakeRegistry` case. It is small and it is the row's whole
  point.

## Proven only by the UAT

- AC 1, "the Agent chooses its own next step" after a block: the unit and socket tests prove the hook's
  answer, not that Claude continues and the Agent acts.
- AC 3 at the real socket: the runner counting across Claude's own 8-continuation cap and the turn actually
  ending on the eighth block. `TC-9.19-01` scenario 3 is the only check for it.
- AC 5's "no Agent is offered the tool": only the UAT proves the tool is absent from the model's context.
- No UAT ran in this round and `TC-9.19-01` is unchanged. Scenario 1 still orders the DM to make no write,
  so the fixed 02:40:48 replay has unit coverage only; the case remains the last proof of the real socket
  and the 8-block cap.

## Other findings

- `test_should_allow_the_stop_when_turn_done_was_the_outcome` (`test_check_turn_outcome_usecase.py:367-381`)
  asserts only the allow. Its `EndTurnUseCase.execute` call changes no asserted value, and
  `NoteTurnOutcomeUseCase.execute` marks unconditionally, ignoring its `method` argument
  (`note_turn_outcome_usecase.py:29-37`). The test would pass if `agent.turn.done` wrote no record and would
  pass with any method string. The record write is covered in `test_end_turn_usecase.py`, and the real
  socket path is covered by the runner test, so this is a weak name, not a hole.
- The drop-a-row path in `_rows_block` (`turn_outcome.py:110-118`) cannot be reached with the current
  command catalog: the longest closing clause is the DM's 485 characters, which leaves a row width near
  300, far above `MIN_ROW_WIDTH` 24. The `more = len(rows) - count` branch is therefore untested and dead
  today. It is future-proofing, not a defect.

## Counts and verdict

- High: 0. Medium: 0. Low: 1.
- Blocking: none.
- Verdict: **PASS**. Every round-1 row is closed except R1-19-16, which is a low regression gap with a
  cheap patch.
