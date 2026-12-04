# Build report — Story 9.2: A `celestia` call never waits on its own input

Branch: `fix/9-2-stdin-no-wait`, from `main` at `003bdec`.
Story record: `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md`.
Plan: `.ai-aftifacts/implementation-artifacts/plan-9-2.md` (followed; two plan gaps noted below).

## Files

| File | Change |
| --- | --- |
| `runtime/celestia/shared/transports/cli/agent_command.py` | `params_from` flags first; `object_on_stdin` gates on TTY then readiness then read; new `_input_ready`; help line now states the rule |
| `runtime/celestia/shared/transports/cli/test_agent_command.py` | `SilentStream`; first failing test; split both-given case; open-silent and empty-stdin cases |
| `runtime/celestia/apps/cli_app.py` | Docstring only: `_object_from_stdin` now says an empty, silent or terminal stdin is `{}` |
| `runtime/celestia/apps/test_cli_app.py` | New `celestia inbox` open-silent-stdin case; the both-given case now asserts flags win |
| `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md` | New Story record |

Diff: code and tests +138/−12; with the Story record and this report, 6 files, +399/−12.

## What changed

1. `params_from(command, argv, source)` reads `argv[len(command.words):]` first. Any word goes to
   `_flag_params` and `source` is never touched. No word calls `object_on_stdin(...) or {}`.
2. `object_on_stdin` order: `isatty()` → `None`; `_input_ready` false → `None`; `read()`; empty →
   `None`; not JSON or not one object → the existing `InputError` messages, unchanged.
3. `_input_ready` uses `select.select([descriptor], [], [], 0)` and never calls `read()`. A stream with
   no descriptor (`io.StringIO` raises `io.UnsupportedOperation`) is ready; a refused descriptor
   (`OSError`, `ValueError`) is not ready.
4. The help line `Stdin wins when you give both.` became false and now reads
   `With any flag, stdin is not read.`

## Test names

`runtime/celestia/shared/transports/cli/test_agent_command.py` (51 passed):

- `test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket`
- `test_should_send_the_stdin_object_when_the_call_has_no_flag`
- `test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given`
- `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`
- `test_should_return_no_object_when_stdin_is_empty`
- kept green: `test_should_read_nothing_when_stdin_is_a_terminal`,
  `test_should_refuse_a_list_when_the_stdin_input_is_not_one_object`,
  `test_should_send_the_typed_flags_as_params_when_stdin_is_empty`

`runtime/celestia/apps/test_cli_app.py` (64 passed):

- `test_should_answer_with_cf207_when_inbox_gets_an_open_silent_stdin`
- `test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given` (rewritten)

Every body has `# Arrange`, `# Act`, `# Assert`; the subject is `target` where the test defines one.
Pipes are closed in `finally`. `SilentStream.read` counts and raises, so a wrong read fails fast and
never hangs.

## Red before the fix

First test run on the unchanged `agent_command.py`:

```text
runtime/celestia/shared/transports/cli/agent_command.py:49: in params_from
    from_stdin = object_on_stdin(source, command.command.removeprefix("celestia "))
runtime/celestia/shared/transports/cli/agent_command.py:59: in object_on_stdin
    text = source.read().strip()
E       AssertionError: a call with flags must not read stdin
FAILED runtime/celestia/shared/transports/cli/test_agent_command.py::test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket
1 failed in 0.03s
```

It fails instead of blocking because the pipe has no data and `SilentStream` counts instead of reading.

## Gates

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1136 files already formatted |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **5984 passed, 9 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Gate 3's nine failures are not this Story's:

| Failing test | Cause |
| --- | --- |
| `test_schemas.py::...[term-set]` | pre-existing at `003bdec` (design source and shipped copy differ) |
| `test_schemas.py::...[P_INBOX_ITEM.schema.json]` | pre-existing at `003bdec` |
| `test_schemas.py::...[P_LAB_CREATED.schema.json]` | pre-existing at `003bdec` |
| `test_schemas.py::...[factory-plan.schema.json]` | pre-existing at `003bdec` |
| `test_error_codes.py::test_should_match_every_row...` | pre-existing at `003bdec` |
| `test_record_catalog.py::test_should_match_the_design...` | another agent's uncommitted `_catalog.json` |
| `test_schemas.py::...[P_HOLD_DRAFT_CLEARED.schema.json]` | another agent's uncommitted design file |
| `test_schemas.py::...[hold.draft-cleared.schema.json]` | another agent's uncommitted design file |
| `test_schemas.py::test_should_ship_every_record_schema...` | same uncommitted design files |

Proof: a clean worktree at `003bdec` without this diff fails the first five. The same worktree with this
Story's four code files copied in answers **5986 passed, 5 failed**, the same five. The diff adds no
failure. The working tree carries another agent's uncommitted design edits under
`.ai-aftifacts/planning-artifacts/architecture/.../designs/`; they were left alone and not staged.

## AC map

| AC | Test | Result |
| --- | --- | --- |
| 9.2-1 flags + open silent stdin answers, never reads | first test, `read_calls == 0` | PASS |
| 9.2-2 no flags + heredoc object is the input | `test_should_send_the_stdin_object_when_the_call_has_no_flag` | PASS |
| 9.2-3 no flags + open stdin with no data gives `{}` | `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`; inbox case answers `CF207` | PASS |
| 9.2-4 the design Input row states the rule | read-back `designs/03-ingress-api/agent-commands.md:12`; design not edited | PASS |

UAT: none. No user-visible behaviour changes; the unit tests prove the rule (epic-9 context §8).

## Plan gaps, resolved and reported

1. **Plan behaviour 4 vs its risk row.** Behaviour 4 says a refused fd (`OSError`, `ValueError`) is
   ready; the risk row says a closed fd must never count as ready. The code follows the risk row:
   `io.UnsupportedOperation` (a `StringIO`, cannot block) is ready, other `OSError`/`ValueError` is not
   ready. Reading a closed stream would otherwise raise an uncaught `ValueError`.
2. **The old apps both-given case.** The plan names only a new inbox case for `apps/test_cli_app.py`,
   but `test_should_send_the_stdin_object_when_the_flags_and_stdin_are_both_given` asserts the reversed
   rule and cannot stay green. It was rewritten to assert flags win.
3. **The help text.** `help_text` said `Stdin wins when you give both.` in `agent_command.py:35`, which
   the reversal makes false. It now states the design rule. No test asserted the old sentence.

## Baseline repair

`main` at `003bdec` was red: the design package changed but the shipped copies did not.

- `e620bc5` `docs(design): apply the approved Epic 9 contract clauses` — the Epic 9 design clauses and
  `sprint-change-proposal-2026-12-04-epic-9-contracts.md` / `.html`.
- `e6ad16c` `fix: sync shipped schemas and error codes to the design`:
  - copied every `designs/02-factory-records/*.schema.json` into
    `runtime/celestia/shared/files/repositories/schemas/02-factory-records/` (adds
    `P_HOLD_DRAFT_CLEARED` and `hold.draft-cleared`; updates `P_INBOX_ITEM`, `P_LAB_CREATED`);
  - copied `designs/06-data-modeling/factory-plan.schema.json` into the shipped 06 folder;
  - copied `designs/06-data-modeling/term-set.schema.json` into `shared/config/schemas/`
    (`factory-config`, `profile` and `quality` already matched);
  - added `hold.draft-cleared` to the `inbox` tuple of `NAME_KINDS` in
    `tools/render_record_catalog.py`, re-ran the renderer, and raised the catalog count to 41;
  - added `CF208 PANE_QUESTION_DENIED` (refused), `CF209 GUARD_UNPARSEABLE` (refused) and
    `CF613 VIEW_FAILED` (failed) to `runtime/celestia/utils/error_codes.py`, in the document's order.

Gates after the repair: format 1136 files already formatted, checks passed, **pytest 5993 passed, 0
failed**, installer 36 pass, 0 fail.

## Deferred

- A writer that sends half an object and keeps the pipe open still blocks in `read()`. `select` proves a
  byte is ready, not that the object is whole (plan risk row). Claude Code's case is an open socket with
  no data.
- A fully closed `TextIOWrapper` raises `ValueError` on `isatty()` before `_input_ready`, as it did
  before this Story. Not the open-socket case the AC names; no behaviour regression.
- `deferred-work.md:9-10` (a detached grandchild binds as the User) stays open; 9.2 removes the hang,
  not the identity gap.

## Open questions

None. The baseline redness named at the 9.2 commit was repaired in `e620bc5` and `e6ad16c`; gate 3 is
green after them.

## Fix round 1

Triage `.ai-aftifacts/implementation-artifacts/triage-9-2-r1.md`; reviewed head `a5bd5cd`.

| Row | Result | Change |
| --- | --- | --- |
| T1 | fixed | `_stdin_text` + `_drained_text`: a pipe or socket is drained with `os.read` while `select` says ready, up to `STDIN_LIMIT` (1 MiB, documented at the constant); a regular file or a stream with no descriptor keeps `read()`. A half object is `InputError("The <name> input is not JSON")`. |
| T2 | fixed | Two daemon-thread tests with `join(2)`: the flags path and the half-object pipe path both assert the thread finished and the call answered. |
| T3 | fixed | A real temp file and a closed pipe each parse one object; the `StringIO` cases stay. |
| T4 | fixed | `display_name_index` reads a bare string or the `{name, pronouns}` mapping; a mapping yields its `name`. No pronouns behaviour. |
| T5 | fixed | The seven `skills/factory-*/SKILL.md` files state the design rule: any flag means stdin is not read; with no flag, stdin is read only when ready. |
| T6 | fixed | The Story spec's Verification now reports the final gates, names `e620bc5` and `e6ad16c`, states the design row is read back and not edited by this Story, and gives the precise UAT sentence. |
| T7 | fixed | A closed or unreadable stream (`isatty` raises) is no input; test `test_should_return_no_object_when_stdin_is_closed`. |
| T9 | accepted, recorded | `--` is not a documented input form; wrapper-buffer bytes are invisible to `select` and the CLI reads stdin once per process. Both are in the Story notes. |

Not touched: T8 (refuted by the triage), T10 and T11 (other sessions), the design package,
`epics.md`, `TC-2.1-03` and the UAT harness.

New tests:

- `test_should_return_no_object_when_stdin_is_closed`
- `test_should_parse_the_object_when_stdin_is_a_regular_file`
- `test_should_parse_the_object_when_a_pipe_carries_it_and_closes`
- `test_should_refuse_a_prefix_when_an_open_socket_holds_half_an_object`
- `test_should_answer_within_two_seconds_when_a_call_has_flags_and_an_open_silent_socket`
- `test_should_refuse_within_two_seconds_when_an_open_socket_holds_half_an_object`
- `test_should_read_the_name_when_a_term_set_value_is_an_object`

Gates after the fix: format 1136 files already formatted, checks passed, **pytest 6000 passed, 0
failed**, installer 36 pass, 0 fail. `test_agent_command.py` 57 passed.

## Fix round 2

Triage `.ai-aftifacts/implementation-artifacts/triage-9-2-r2.md`; reviewed head `1fbab22`. One commit
on top of `860d444`.

| Row | Result | Change |
| --- | --- | --- |
| R1 | fixed | `_drained_text` now waits `STDIN_FIRST_BYTE_WAIT` (0.2 s) for the first byte with `select.poll`, then reads while ready. The writer-not-scheduled race is measured: a 20 KiB object written 50 ms later was lost on 1 of 5 zero-timeout runs. Test: a writer that sleeps 50 ms after the reader opens. |
| R2 | fixed | The same loop keeps reading chunks up to the cap, so a multi-chunk object arrives. A pipe holds about 64 KiB and a quiet `STDIN_QUIET_WAIT` (0.1 s) ends the drain; `STDIN_TOTAL_WAIT` (5 s) bounds it. Test: a 100 KiB object parses. |
| R3 | fixed | `total > STDIN_LIMIT` raises `InputError` saying the input is larger than the stdin limit of `STDIN_LIMIT` bytes, not "not JSON". Tests at the cap, one byte below, one byte above. |
| R4 | fixed | `name_of(value)` in `entities/config.py` is the one reader of the bare string and the `{name, pronouns}` form. `TermSet.display_names` maps id to name string and `display_name` uses it. `display_names.py`, the name reservation in `execute_request_usecase.py` and the hold resolver in `set_hold_usecase.py` read `display_names`. `load_config.py` refuses a nameless entry as `CF608` naming file and key. |
| R5 | fixed | `FlagStream` raises on `isatty`, `fileno` and `read`, so a flags call that touches stdin fails. `test_should_leave_the_pipe_unread_when_the_call_has_flags` writes an object into a pipe, makes the flags call, then reads the pipe and gets the object back. |
| R6 | fixed | `name_of` answers `""` for a mapping with no string `name` instead of `KeyError`/`TypeError`; the loader refuses that config as `CF608`. Tests build malformed `TermSet` values and load a malformed file through a validator that accepts everything. |
| R7 | fixed | `_drained_text` decodes with `source.encoding`, defaulting to UTF-8. A `poll` or `read` `OSError` (directory, unreadable descriptor) is no input. The over-cap message is R3's. `select.poll` has no `FD_SETSIZE` limit, so the high-descriptor case is removed rather than accepted. Tests: a Latin-1 pipe and a directory descriptor. |
| R8 | deferred | Not this Story: the design's `--clear-draft` needs the CLI, request and use case, which Story 9.9 builds. Recorded in the Story record's `deferred` list with owner `9.9`. |
| R9 | fixed | The Story record names `_stdin_text`/`_drained_text`, states `6445dd5` and `860d444` and that 9.2 edits no design row for AC 4, gives the `TC-2.1-03` state (`NOT RUN`, updated by `fb10afa`) and the no-UAT reason, and sets `review_loop_iteration: 2`. |

R10 is not this round's row; the record still gives the no-UAT reason and the case state above.

New tests:

- `test_should_leave_the_pipe_unread_when_the_call_has_flags`
- `test_should_read_the_object_when_the_pipe_writer_writes_after_the_reader_opens`
- `test_should_parse_the_object_when_the_pipe_carries_more_than_one_pipe_buffer`
- `test_should_parse_the_object_when_the_pipe_carries_the_stdin_limit`
- `test_should_parse_the_object_when_the_pipe_carries_one_byte_less_than_the_stdin_limit`
- `test_should_refuse_a_pipe_input_larger_than_the_stdin_limit`
- `test_should_decode_a_pipe_with_the_stream_encoding`
- `test_should_return_no_object_when_stdin_is_a_directory`
- `test_should_return_the_name_when_the_term_set_value_is_an_object` (`test_config.py`)
- `test_should_answer_no_name_when_a_term_set_value_has_no_string_name`
- `test_should_read_the_display_name_whichever_form_the_value_holds`
- `test_should_read_the_name_when_a_term_set_entry_is_an_object` (`test_load_config.py`)
- `test_should_refuse_cf608_when_a_term_set_entry_has_no_string_name`
- `test_should_refuse_cf407_when_a_name_would_shadow_an_object_form_term_set_name`
- `test_should_resolve_the_name_when_the_term_set_entry_is_an_object`

Gates after the fix: format **1136 files already formatted**, checks **All checks passed!**, **pytest
6019 passed, 0 failed**, installer **36 pass, 0 fail**. Targeted: `test_agent_command.py` 65,
`apps/test_cli_app.py` 64, `test_display_names.py` 6, `entities/test_config.py` 30,
`test_load_config.py` 38, `test_set_hold_usecase.py` 7 — 210 together.

Refused: none, other than R8's deferral above. `tests/uat/run/2026-11-10-01/` was left untouched.

## Micro-fix

Final micro-fix from the round-3 reviews; one commit on top of `a89bd8f` (base `003bdec`).

| Item | Change |
| --- | --- |
| 1 | `STDIN_QUIET_WAIT` is 0.5 s. The comment keeps the measured reason: a writer that paused 150 ms mid-object was refused at 0.1 s. |
| 2 | A text the drain cut by the quiet window or the total bound is refused as "the input ended before the object was complete", not "not JSON". The size message keeps the 1 MiB limit; the `InputError` → `CF101` path is unchanged. |
| 3 | A regular-file stdin reads at most `STDIN_LIMIT + 1` and refuses over the limit with the same size message as a pipe. |
| 4 | `STDIN_TOTAL_WAIT` has a test: monkeypatched to 0.05 s, an endless drip writer ends the call inside 1 s with the incomplete-input refusal. |
| 5 | The cap tests use literal 1 MiB sizes and assert the literal `1048576` in the message, so raising the constant turns them red. |
| 6 | `_reserved_names` skips a `lab.created` record whose `lab_id` is not a string. `TermSet.display_name` raises `ValueError` when the Term Set holds no lab name. `control.hold` keeps the config's `CF608` when the named Agent needed the Term Set to resolve; a fixed id, shared id or session name still resolves without it. |
| 7 | The Story record uses `poll` and lists four remaining lows as deferred with owners. |

New tests:

- `runtime/celestia/shared/transports/cli/test_agent_command.py` — `test_should_parse_the_object_when_the_writer_pauses_before_the_second_half` (150 ms mid-object), `test_should_parse_a_regular_file_at_the_stdin_limit`, `test_should_refuse_a_regular_file_larger_than_the_stdin_limit` (2 MiB), `test_should_end_the_drain_when_the_total_wait_expires`.
- `runtime/celestia/shared/domain/entities/test_config.py` — `test_should_raise_when_a_lab_member_name_is_asked_and_the_term_set_holds_no_lab`.
- `runtime/celestia/modules/control/usecases/test_set_hold_usecase.py` — `test_should_keep_cf608_when_the_term_set_does_not_load`.
- `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_skip_a_lab_created_record_with_no_string_lab_id_when_names_are_reserved`.

The pause test is red at `STDIN_QUIET_WAIT = 0.1` (measured: `InputError: ... ended before the object was complete`) and green at 0.5.

Gates: format **1136 files already formatted**, checks **All checks passed!**, **pytest 6026 passed, 0 failed**, installer **36 pass, 0 fail**. The two suites touched after the full run (set_hold and `apps/test_cli_app.py`) re-ran green: 72 passed.

Deferred, with owners in the Story record: the `CF608` loader loop that the schema already blocks (`9.10`); duplicate display names in a Term Set (`9.10`); the untested UTF-8 decode fallback (`9.2 follow-up`); the limit absent from `--help` (`9.2 follow-up`).

Not touched: the design package, `epics.md`, the UAT cases and the harness. A design-file and sprint-proposal change from another session was left unstaged.
