# Verification gap review — Story 9.19, round 3 (round-2 fix diff)

- **Lens:** Verification Gap Finder (`review-prompts/verification-gap.md`).
- **Range:** `0e4234ad...ea4ca7e0` (code `ea4ca7e0`), docs head `8cc25b25`, branch `feat/epic-9-reliability`.
- **Read at:** `8cc25b25`.
- **Inputs:** `review-verification-gap-r2-s9-19.md`, `triage-9-19-r2.md`, `report-builder-9-19-fix2.md`,
  `spec-9-19`, `TC-9.19-01`.
- **Scope:** only the round-2 rows. A row the earlier reviews closed stays closed.

## Method

Read every changed source and test file in the fix diff. Read the guarding Stop path the diff also touched.
Ran the sessions, guarding and parser test files in an exported copy under `/tmp`, then removed the copy.
Ran six mutants there. No repository file was edited.

| Mutant | Where | Result |
| --- | --- | --- |
| `/clear` rebind writes `last_stop_at=None` | `register_session_start_usecase.py:71` | RED, the named register test |
| `since = entry.started_at` (drop `last_stop_at`) | `check_turn_outcome_usecase.py:75` | RED, 8 failed, including the pre-clear check test |
| `_FENCE` matches only ` ``` ` | `user_question.py:25` | RED, both tilde-fence tests |
| Drop the `_escalated` guard | `check_turn_outcome_usecase.py:121-125` | RED, the corrupt-log test |
| Second `sessions()` read in `_rows` | `check_turn_outcome_usecase.py:127` | RED, the one-read test (reads 2) |
| `if rows is None` → `if not rows` | `check_turn_outcome_usecase.py:94` | **GREEN, 22 passed** — finding 2 |
| `cut_for_turn` → `message[-MESSAGE_LIMIT:]` in the guarding model | `report_stop_request.py:47` | **GREEN, 9 passed** — finding 1 |
| `except` drops `KeyError` | `check_turn_outcome_usecase.py:123` | **GREEN, the corrupt-log test** — finding 3 |
| Drop the `_QUOTE` branch | `user_question.py:88` | **GREEN, 27 passed** — finding 4 |

## Round-2 row closure

| Row | Claim to check | Evidence read | State |
| --- | --- | --- | --- |
| R2-19-1 | `/clear` and resume start the window at the reset time | `register_session_start_usecase.py:71, 100` set `last_stop_at=self._now()`; `test_register...:153` and `:181` assert `(0, NOW, None)`. The `None` mutant is RED. `test_check...:437-464` pin `since = last_stop_at`: the started_at mutant is RED 8 failed. | closed |
| R2-19-2 | A heading with a question blocks | `test_user_question.py:201-209`; `user_question.py:27, 92` strips `#{1,6}`. Dropping the heading line makes the last paragraph `The verdict is in.` and the test red by inspection (builder ran it: RED). | closed |
| R2-19-3 | One parser covers the named shapes | Tests at `test_user_question.py:124-209` cover tilde fence, indented code, pipe-less table, footnote continuation, inline quote and heading. The tilde mutant is RED (2 failed). The quote shape is not pinned — finding 4. | closed with a low gap |
| R2-19-4 | A corrupt Escalation log blocks | `check_turn_outcome_usecase.py:121-125` catches and warns; `test_check...:467-479` asserts the block and the warning. Guard removal is RED. The test uses the wrong fault class — finding 3. | closed with a medium gap |
| R2-19-5 | One registry read | `CountingRegistry` at `test_check...:65-74`; `:482-491` asserts `reads == 1`. A second read in `_rows` is RED (reads 2). | closed |
| R2-19-6 | Both request models move the tail past a split fence | `check_turn_outcome_request.py:40` and `report_stop_request.py:47` both call `cut_for_turn`; `test_check...:494-504` is RED when the sessions model reverts. The guarding model reverts green — finding 1. | closed with a medium gap |
| R2-19-7 | Rows are passed to the eighth block; one `may_escalate` | `check_turn_outcome_usecase.py:94-95` uses the `None` sentinel; `test_check...:374-386` asserts one `turn.ended` record and is green. A `not rows` mutant is green — finding 2. `question_reason` calls `escalation.may_escalate` (`turn_outcome.py:119`); `test_turn_outcome.py:181-191` asserts the three Roles through it. | closed with a low gap |

## Findings

### The guarding Stop model's fence-aware cut has no test; the plain tail keeps the suite green

- **Severity:** medium — false pass.
- **Changed surface:** `runtime/celestia/modules/guarding/models/requests/report_stop_request.py:47` now calls
  `cut_for_turn(message, MESSAGE_LIMIT)`.
- **Impacted consumer or site:** every Role's `Stop` hook. `ReportStopRequest.turn_check_params` (`:28-35`)
  sends `last_assistant_message` to the runner's `hook.turn-check` (`report_stop_usecase.py:29`). The runner
  cannot repair the cut: `check_turn_outcome_request.py:40` calls `cut_for_turn` again, where `len == limit`
  returns the text unchanged (`user_question.py:54-55`). So the hook's window is the final window.
- **Existing test evidence:** `test_report_stop_usecase.py:121-140` sends `"x" * 26000 + " Should I park
  todo-cli.1?"` — no fence. Plain `message[-20000:]` and `cut_for_turn` give the same 20000 characters and the
  same suffix, so both assertions (`:138-139`) pass for either. A repo search found no test that constructs
  `ReportStopRequest` with a fence.
- **Missing verification:** a Stop message whose 20000-character cut lands inside a fence, asserting the
  question still reaches `turn_check_params()["last_assistant_message"]` and `asks_the_user` is true.
- **Demonstration:** in `/tmp` I restored `message[-MESSAGE_LIMIT:]` at `:47`; `test_report_stop_usecase.py`:
  **9 passed**. The cut-rule test and the sessions-model test cover the other two sites only.
- **Consequence:** a revert of this line ships the split-fence fault on the primary Stop path for all Roles.
  A question cut inside a fence is then hidden, the turn ends with no block, and AC 2 silently fails while
  every test stays green.
- **Disposition:** patch — add a split-fence case to `test_report_stop_usecase.py` (or a sibling
  `test_report_stop_request.py`) with the same shape as `test_user_question.py:212-221`.

### The corrupt-log test models `ValueError`, but the real corrupt line raises `KeyError`

- **Severity:** medium — false pass.
- **Changed surface:** `runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:123` catches
  `(FactoryError, OSError, KeyError, ValueError)`.
- **Impacted consumer or site:** `_escalated` on the question path (`:83, 116-125`), reached for every Stop
  whose text asks a question.
- **Existing test evidence:** `BrokenEscalations` (`test_check...:56-62`) raises
  `ValueError("a line without its envelope")`. The real reader does not: `_read_records`
  (`jsonl_record_repository.py:220-229`) skips a `ValueError` from `json.loads`, and a valid JSON line
  without its envelope reaches `Record.from_dict` (`record.py:33-36`), which raises `KeyError` for the missing
  envelope field. In `/tmp`, `Record.from_dict({"time": …})` and `Record.from_dict({"id": …})` both raise
  `KeyError`.
- **Missing verification:** a fake that raises the fault the reader actually raises — `KeyError` from
  `Record.from_dict`, not `ValueError` — so the assertion fails when `KeyError` leaves the tuple.
- **Demonstration:** in `/tmp` I removed only `KeyError` from the tuple; the corrupt-log test: **1 passed**.
  The code is correct today; the test does not pin the class that matters.
- **Consequence:** a future edit that drops `KeyError` (or replaces the guard with the `FactoryError`-only
  shape used at `:131`) ships the fail-open crash on the real corrupt log, and this test still passes.
- **Disposition:** patch — make `BrokenEscalations` raise the real fault (a `KeyError` from a line without
  its envelope), or add a second case that raises `KeyError`.

### The eighth-block "pass the rows" fix has no failing test

- **Severity:** low — regression gap, internal behavior.
- **Changed surface:** `runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:78, 88,
  94-95`: the `None` sentinel makes the eighth block reuse the rows the no-outcome path built.
- **Impacted consumer or site:** the eighth-block branch on the no-outcome path with no owned rows. A reverted
  `if not rows:` evaluates true on the empty tuple and calls `_rows` a second time (`:88` then `:95`), which
  reads `config.load()` and the obligation logs twice.
- **Existing test evidence:** `test_should_write_turn_ended_unsettled_and_allow_when_the_eighth_block_comes`
  (`:310-329`) and `test_should_write_one_unsettled_record_when_the_eighth_check_is_replayed` (`:374-386`)
  assert record content and count, not `_rows` calls. `CountingRegistry` counts `sessions()` only, and the
  one-read test (`:482-491`) runs the block path, not the eighth block. No test counts `config.load()` or the
  obligation-log reads.
- **Missing verification:** a count of `config.load()` (or of `_rows` calls) on the eighth block with no owned
  rows, asserting one.
- **Demonstration:** in `/tmp` I changed `if rows is None:` to `if not rows:`; `test_check_turn_outcome_
  usecase.py`: **22 passed**. The double read is invisible to every assertion.
- **Consequence:** a revert reintroduces two projections in one check. A record that lands between them
  changes the `turn.ended` reason or drops a row, and nothing fails.
- **Disposition:** patch — add a counting config fake and assert one `load()` in the eighth-block test
  (`:310-329`), which already runs with no owned rows.

### The parser rewrite's `>` quote removal is not pinned; its only test passes for a different reason

- **Severity:** low — broken verification.
- **Changed surface:** `runtime/celestia/shared/domain/rules/user_question.py:88` removes `>` lines, part of
  the r2 `_last_paragraph` rewrite named by R2-19-3.
- **Impacted consumer or site:** `asks_the_user` on any turn that quotes a pane message and then writes a
  closing sentence.
- **Existing test evidence:** `test_should_find_nothing_when_the_question_is_in_a_quoted_message`
  (`test_user_question.py:53-61`) ends with `I answered it.`, which is the last paragraph. The expected
  `False` comes from that sentence, not from dropping the quote. The spec cites this test for AC 2
  (`spec-9-19:220`).
- **Missing verification:** a case whose last block is the block quote, asserting `False`.
- **Demonstration:** in `/tmp` I removed the `_QUOTE` branch; `test_user_question.py`: **27 passed**.
- **Consequence:** the r2 rewrite could keep quote lines as prose and no test fails; a quoted pane question
  would then block the turn as the Agent's own question.
- **Disposition:** patch — change the test text to end with the quote, or add a sibling case.

## Proven only by the UAT

- `TC-9.19-01` scenario 3 still proves the real socket, the runner's count across Claude's 8-continuation cap,
  and one `turn.ended` with `blocks: 8`; it is unchanged and did not run this round. No new UAT claim is made.
- AC 1 after a block, AC 3 at the real socket, and AC 5's tool absence stay UAT-only, as round 2 recorded.

## Other findings

- `test_should_block_a_post_clear_question_when_the_escalation_predates_the_clear` (`:437-449`) and its
  sibling (`:452-464`) set `last_stop_at=cleared` on a `FakeRegistry`; they do not drive the `/clear` rebind.
  The rebind half is pinned only by the register test, and the `since` half only by these two. The names
  overclaim the composition; the two halves are each covered.
- The pre-existing weak quote test above also means the `>` shape is proven only by inspection, not by a
  failing assertion.

## Counts and verdict

- High: 0. Medium: 2. Low: 2.
- Blocking: none. Both medium rows are test gaps, not shipped defects; the code is correct at `ea4ca7e0`.
- Verdict: **PASS**, with four tests to patch before the Story is marked complete.
