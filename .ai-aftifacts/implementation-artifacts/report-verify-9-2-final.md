# Verify report — Story 9.2, final close gate

Verifier session `verifier-9-2`, independent of the builder.

Object: branch `fix/9-2-stdin-no-wait`, head `8c695f6`, base `003bdec`. Code `f0cd33d`; design clause
`77878fa` (C7); evidence `8c695f6`.

Exported copy for mutation work: `/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-2-final`
(`git worktree add --detach 8c695f6`). The builder's tree was never mutated. The copy is removed at the end.

**Verdict: PASS. Safe to merge, subject to the User's approval of the merge itself.** Gate 1-4 are green,
all four ACs hold, every mutation is caught. One low finding: the `not JSON` message branch now has no
test.

## 1. Gates at `8c695f6`

| # | Command | Count |
| --- | --- | --- |
| 1 | `ruff format --check` | `1136 files already formatted`, 0 would reformat |
| 2 | `ruff check` | `All checks passed!`, 0 findings |
| 3 | `pytest` | **6026 passed, 0 failed** in 419.85 s |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail**, 0 skipped |

6026/0 confirmed. The three domain suites touched by the micro-fix answer 292 passed.

## 2. The micro-fix

| Item | Verdict | Evidence |
| --- | --- | --- |
| Quiet window 0.5 s; a writer that pauses 150 ms still parses; the pause is forced | **fixed** | `agent_command.py:30` `STDIN_QUIET_WAIT = 0.5`, with the measurement in the comment. `_with_paused_writer(chunks, pause)` (`test_agent_command.py:83-97`) writes chunk by chunk and `time.sleep`s between them. `test_should_parse_the_object_when_the_writer_pauses_before_the_second_half` (`:352-366`) splits a 100 KiB object in half and pauses 150 ms, so the pause is deterministic, not a race. |
| Cut input says the object ended incomplete; size still says the limit | **fixed** | `object_on_stdin` (`:76-79`) raises `The {name} input ended before the object was complete` when the drain stopped before EOF (`complete` is `False`), and keeps `The {name} input is not JSON` when the whole stream arrived and did not parse. Over-cap text is refused by `total > STDIN_LIMIT` with `larger than the stdin limit of 1048576 bytes` (`:154-155`). The half-object test asserts the new message (`:519`); the total-wait test asserts it too (`:472`). |
| Regular-file stdin obeys 1 MiB, tested with a literal 2 MiB file | **fixed** | `_stdin_text` (`:103-107`) reads `source.read(STDIN_LIMIT + 1)` and refuses when longer. `test_should_parse_a_regular_file_at_the_stdin_limit` (`:417`) and `test_should_refuse_a_regular_file_larger_than_the_stdin_limit` (`:430`, `write_bytes(_padded_object(2 * 1024 * 1024))`) prove both sides. |
| `STDIN_TOTAL_WAIT` test uses a small patched value and finishes under 1 s | **fixed** | `test_should_end_the_drain_when_the_total_wait_expires` (`:445`) monkeypatches the module constant to `0.05`, drips one byte per 10 ms, and wraps the call in `_answered_within(..., 1)`. It ran in the suite without a slow marker; the mutation below shows it reds at the 1 s bound when the deadline is ignored. |
| Cap tests use literal sizes | **fixed** | `:370` `_padded_object(1024 * 1024)`, `:384` `1024 * 1024 - 1`, `:398` `1024 * 1024 + 1`, and the refusal message asserts `1048576` literally. No test reads `STDIN_LIMIT` any more, so raising the constant reds them (§3). |
| `_reserved_names`, `names['lab']`, `set_hold` `CF608` guards each have a test | **fixed** | `execute_request_usecase.py` now skips a `lab.created` record whose `lab_id` is not a string (`isinstance(... := ..., str)`); test `test_execute_request_usecase.py:2485`. `TermSet.display_name` raises `ValueError("the Term Set holds no lab name")` instead of `KeyError`; test `test_config.py:76`. `SetHoldUseCase._names` returns the config refusal and raises it only for a name the Term Set would resolve; test `test_set_hold_usecase.py:110` asserts `(ErrorCode.CONFIG_INVALID, message)`. |
| Story record says `poll`; the deferred lows carry owners | **fixed** | `spec-9-2-…md:74`, `:101`, `:156` say `select.poll`. The frontmatter `deferred:` (`:8-19`) lists five entries, each with an owner: `9.9` for `--clear-draft`, `9.10` twice (the double `CF608` guard and duplicate display names), and `9.2 follow-up` twice (the untested UTF-8 fallback and the help text that omits the limit). |

## 3. Mutations (exported copy)

| # | Mutation | Result |
| --- | --- | --- |
| 1 | `STDIN_QUIET_WAIT = 0.5` → `0` | **Red 10 of 10 runs**, deterministic: `1 failed in 0.04-0.07s` on `test_should_parse_the_object_when_the_writer_pauses_before_the_second_half`. The 150 ms pause is longer than a zero window, so the test always sees the cut. |
| 2 | `STDIN_LIMIT = 1024 * 1024` → `2 * 1024 * 1024` | **Red**: `test_should_refuse_a_pipe_input_larger_than_the_stdin_limit` (the message must say `1048576`) and `test_should_refuse_a_regular_file_larger_than_the_stdin_limit` (2 MiB is no longer over). `2 failed, 67 passed in 26.33s`. The literal sizes are load-bearing. |
| 3 | Regular-file cap removed (`source.read(STDIN_LIMIT + 1)` + check → `source.read()`) | **Red**: `test_should_refuse_a_regular_file_larger_than_the_stdin_limit`. `1 failed, 68 passed in 1.59s`. |
| 4 | Total bound disabled (`deadline = … + 3600`) | **Red**: `test_should_end_the_drain_when_the_total_wait_expires`, `test_agent_command.py:119`, `the call did not answer within 1 seconds`, `1 failed in 1.02s`. |

All four are caught. The copy was restored to `8c695f6` after each run and removed at the end.

## 4. Acceptance criteria at `8c695f6`

| AC | Contract | Test | `file:line` | Result |
| --- | --- | --- | --- | --- |
| 9.2-1 flags + open silent stdin answers within the runner answer timeout, never reads | `epics.md:2254-2255` | `…flags_and_never_read_stdin…`; `…leave_the_pipe_unread…`; `…answer_within_two_seconds…`; `…refuse_within_two_seconds…`; `apps/test_cli_app.py:454` | `test_agent_command.py:183`, `:226`, `:525`, `:544` | PASS |
| 9.2-2 no flags + heredoc object is the input | `epics.md:2257-2258` | no-flag `StringIO`; regular file; closed pipe; 100 KiB; paused writer; late writer | `test_agent_command.py:202`, `:310`, `:323`, `:337`, `:352`, `:246` | PASS |
| 9.2-3 no flags + open stdin, no data → `{}` | `epics.md:2260-2261` | `…open_and_holds_no_data`; the inbox case | `test_agent_command.py:269`; `apps/test_cli_app.py:454` | PASS |
| 9.2-4 the design Input row states the rule | `epics.md:2263-2264` | read-back | `designs/03-ingress-api/agent-commands.md:12` | PASS |

**AC1's time bound against `timings.py`.** `timings.py:74` `RUNNER_ANSWER_TIMEOUT = timedelta(seconds=30)`.
The drain's ceiling is `STDIN_TOTAL_WAIT = 5.0` s (`agent_command.py:32`), a 6× margin; the bounded tests
assert an answer within 2 s (`test_agent_command.py:106-120`), 15× tighter than the AC allows.

**AC4 against the new row.** `agent-commands.md:12` now reads "With no flag, stdin is read only when it is
ready at once — the CLI waits at most 0.2 s for the first byte and at most 5 s for the whole object; an
open stdin with no data is `{}`". That is byte-for-byte the NEW text in
`sprint-change-proposal-2026-12-04-epic-9-contracts.md:540-548` (C7), whose status line records the User's
approval ("clause 7 by …"). It matches the code: `0.2` at `:27`, `5.0` at `:32`, and `{}` for an open
silent stdin. The row deliberately omits the 0.5 s quiet window, and the clause says why ("the row states
the two bounds a caller can rely on"); the omission is approved, not a divergence.

## 5. Branch contents

- `epics.md`: one commit, `860d444`, one line (the CAP-2 sentence at `:883`). No other change.
- `tests/uat/run/`: **no commit** in `003bdec..8c695f6`; the run evidence is untouched. The working tree
  carries two uncommitted `m` entries under `tests/uat/run/2026-11-10-01/` that predate this Story and are
  not part of any commit.
- Design package: 19 files, all under clauses C1-C7 of the approved proposal — `error-codes.md`,
  `modules.md`, `02-factory-records/` (C3, C4), `03-ingress-api/` (`_api.json`, `control.hold.*`,
  `openrpc.json`, `user-control.md`, and C7's `agent-commands.md`), `05-claude-code-integration/hooks.md`,
  `designs/README.md`. No file outside the clause list.
- Root of `planning-artifacts/`: only the proposal `.md` and `.html` (the correct-course record).
- Code and tests: `agent_command.py` and its test, `cli_app.py` docstring, `config.py` and its test, the
  loader and its test, `display_names.py` and its test, `set_hold_usecase.py`, `execute_request_usecase.py`
  and their tests, the shipped schemas, `error_codes.py`, `record_catalog.py`, `render_record_catalog.py`,
  the seven Role skills, the UAT case and its plan row. Every file traces to a Story 9.2 AC or a triaged
  row.

## 6. Findings

| # | Severity | Finding | Location |
| --- | --- | --- | --- |
| F1 | low | The `not JSON` branch (a whole stream that arrives and does not parse) now has no test: the half-object test asserts the new "ended before the object was complete" message, and nothing asserts `is not JSON` for a complete stream. The code path is two lines and obviously right, but the split is only half proven. | `agent_command.py:76-79`; `test_agent_command.py:519` |
| F2 | low | The regular-file refusal counts characters (`source.read(STDIN_LIMIT + 1)` on a text stream), while the pipe refusal counts bytes. A file of multi-byte UTF-8 could hold more than 1 MiB of bytes and pass. Both bounds are memory guards, so the effect is small. | `agent_command.py:103-107` vs `:150-155` |

No high or medium finding. This round edited no product code, design, Story record, test or UAT case.

## 7. Not verified

- Real Claude Code socket behaviour: no `claude` process was driven. A pipe and a half-object pipe model
  the socket; they are not the socket.
- `celestia` end to end against a live runner: `apps/test_cli_app.py` uses `running_runner()`, a fake.
- `TC-2.1-03` was not run; it is `NOT RUN` in the plan by decision (`spec-9-2-…md:150-153`).
- The User's merge approval is not a technical check and is not given here.

**Addendum at `e06c17f` (test-only commit `test(cli): keep the not-JSON refusal covered`):** gates re-run —
format 1136 files / 0, check All passed / 0, pytest **6027 passed, 0 failed** (386.36 s), node 36 pass / 0
fail; the new `test_should_refuse_a_complete_stream_as_not_json_when_no_flag_is_given` closes F1, the head is
code-identical to `8c695f6`, and the branch is still safe to merge, pending the User's merge approval.
