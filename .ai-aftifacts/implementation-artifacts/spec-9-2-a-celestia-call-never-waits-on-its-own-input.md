---
id: '9.2'
title: 'A `celestia` call never waits on its own input'
status: 'in-progress'
epic: '9'
review_loop_iteration: 3
baseline_commit: '003bdec'
deferred:
  - summary: '`control.hold --clear-draft` is design-only on this branch; the CLI flag, request field and use case come with Story 9.9.'
    owner: '9.9'
  - summary: 'The `CF608` refusal for a nameless Term Set entry in `load_config.py` is a second guard: `term-set.schema.json` already requires a string `name`, so the real validator refuses such a document before the loop runs.'
    owner: '9.10'
  - summary: 'Two Term Set entries may share a display name; `display_names.py:35` keeps the last fixed id and `set_hold_usecase.py:92` resolves the first, so the schema should refuse a duplicate as `CF608`.'
    owner: '9.10'
  - summary: 'The UTF-8 decode fallback in `_drained_text` has no test, and a stream whose encoding is ASCII refuses a valid non-ASCII object as "not JSON".'
    owner: '9.2 follow-up'
  - summary: 'The 1 MiB stdin limit and the bounded read are absent from `celestia <command> --help`.'
    owner: '9.2 follow-up'
---

# 9.2 A `celestia` call never waits on its own input

Source: `epics.md:2246-2264`. Requirement: FR-34. Capability: CAP-2
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:44-51`).

As the User,
I want every `celestia` call to end whatever stdin the shell gives it,
So that one call never freezes a Role and hides its inbox (FR-34).

## Story

A command that holds a `<` character anywhere, a heredoc or a quoted `<title>` alike, gets an open
stdin socket from Claude Code that never closes. `agent_command.py:49` read stdin before it looked at
the flags, so a `celestia` call in that command waited for an end that never came. The rule the design
already states (`03-ingress-api/agent-commands.md:12`):

> With any flag, stdin is not read. With no flag, stdin is read only when input is ready at once; an
> open stdin with no data is `{}`.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a `celestia` call with flags and an open stdin socket that sends nothing | the call answers within the runner answer timeout and never reads stdin | `epics.md:2254-2255` |
| 2 | a call with no flags and a heredoc | the heredoc object is the input, as today | `epics.md:2257-2258` |
| 3 | a call with no flags and an open stdin with no data ready | the call runs with `{}` as its input | `epics.md:2260-2261` |
| 4 | `03-ingress-api/agent-commands.md` | its Input row states the rule above | `epics.md:2263-2264` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/transports/cli/test_agent_command.py` — `test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket`; `FlagStream` raises on any touch, and `test_should_leave_the_pipe_unread_when_the_call_has_flags` reads the pipe's object back after the call |
| 2 | `test_should_send_the_stdin_object_when_the_call_has_no_flag` (the old both-given case, split) |
| 3 | `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`; `apps/test_cli_app.py` — `test_should_answer_with_cf207_when_inbox_gets_an_open_silent_stdin` |
| 4 | read-back: `03-ingress-api/agent-commands.md:12` already holds the sentence; the design is not edited |

## Implementation Notes

- Design status: `03-ingress-api/agent-commands.md:12` already states the rule at `003bdec`; 9.2 itself
  edits no design row for AC 4. The branch also carries `6445dd5` (the approved correct-course clause,
  `control.hold --clear-draft`) and `860d444` (the CAP-2 sentence in `epics.md`); the first is design
  only here and its code is Story 9.9, the second is the Story's own rule in the build plan.
- `params_from` reads the words after the command first. Any word means `_flag_params`; stdin is never
  touched. With no word, `object_on_stdin(...) or {}` keeps the old `{}` answer when stdin is empty.
- `object_on_stdin` gates in order: `isatty()` is True gives `None`; then `_stdin_text`; empty gives
  `None`; only a non-empty text is parsed. The JSON messages stay verbatim, except that a text the drain
  cut (silence or the total bound) says the input ended before the object was complete.
- `_stdin_text(source, name)` never makes a blocking call on a non-regular stream. A terminal, a closed
  or unreadable stream, and a refused descriptor give no input. A stream with no descriptor
  (`io.StringIO`, which raises `io.UnsupportedOperation`) uses `read()`, because it returns at once. A
  regular file (`stat.S_ISREG`) reads at most `STDIN_LIMIT + 1`, so it obeys the same size refusal. A
  pipe or a socket goes to `_drained_text`.
- `_drained_text(descriptor, source, name)` uses `select.poll`, which has no `FD_SETSIZE` limit. It waits
  `STDIN_FIRST_BYTE_WAIT` (0.2 s) for the first byte, because a shell pipe writer may not have run yet;
  measured, a 20 KiB object written 50 ms after the reader opened was missed on 1 of 5 zero-timeout runs.
  After data, a `STDIN_QUIET_WAIT` (0.5 s) of silence means the writer is done, because a pipe holds
  about 64 KiB and a larger object arrives in chunks; measured, a writer that paused 150 ms mid-object
  was refused at 0.1 s. `STDIN_TOTAL_WAIT` (5 s) bounds the whole drain. An object over `STDIN_LIMIT`
  (1 MiB), on a pipe or on a regular file, is `InputError` saying it is larger than the stdin limit, not
  "not JSON". Text cut by the silence or the total bound is `InputError` saying the input ended before
  the object was complete. The text decodes with the stream's encoding, defaulting to UTF-8.
- The help text line "Stdin wins when you give both." became false with the reversal. It now states
  the design rule. No test asserted the old sentence.
- The seven Role skills said the same false sentence; each now states the design rule.
- The existing `apps/test_cli_app.py` case that asserted stdin wins was rewritten to assert flags win:
  `test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given`. The plan names only the
  new inbox case for that file, but the old case encodes the reversed rule and cannot stay green.
- The Term Set entry has two accepted forms, a bare string and the `{name, pronouns}` object the synced
  schema allows. `name_of(value)` in `shared/domain/entities/config.py` is the one reader.
  `TermSet.display_names` maps every fixed id to its name string, and `display_name` uses it. The name
  reservation in `execute_request_usecase.py` and the hold resolver in `set_hold_usecase.py` read
  `display_names`, so the object form never reaches a Lab name, a tmux name or a hold summary.
  `load_config.py` refuses an entry with no string `name` as `CF608`, naming the file and key.
  Pronouns stay with Story 9.10.
- `SilentStream` in the test module wraps a pipe file object, forwards `isatty()` and `fileno()`, and
  its `read()` increments `read_calls` and raises instead of blocking. `FlagStream` raises on every
  method, so a flags call that touches stdin fails at contact. A test that reaches a real read
  fails fast, never hangs.
- Accepted, recorded not fixed: `celestia cmd -- <<JSON` is refused because `--` is not a documented
  input form. Bytes already in a `TextIOWrapper` buffer are invisible to `select.poll`; the CLI reads
  stdin once per process, so no buffer exists when it reads.
- UAT: none for this Story. The rule has no separate screen or file a person sees; the two visible
  effects are flags beating stdin and the `--help` line, both unit-proved. The UAT case that covers the
  contract, `TC-2.1-03`, was updated by `fb10afa` to the CAP-2 rule and is `NOT RUN` in
  `tests/uat/test-plan.md:371`; it runs at the next scheduled UAT, not here. The decision and that case
  state are recorded in `report-build-9-2.md`.

## Verification

Branch `fix/9-2-stdin-no-wait`, from `main` at `003bdec`.

**Red before the fix.** The first test ran against the unchanged `agent_command.py` and failed instead of
blocking (`SilentStream.read` counts and raises):

```text
runtime/celestia/shared/transports/cli/agent_command.py:59: in object_on_stdin
    text = source.read().strip()
...
E       AssertionError: a call with flags must not read stdin
FAILED ...::test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket
1 failed in 0.03s
```

**Commands (head of `fix/9-2-stdin-no-wait`, after fix round 3):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1136 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6026 passed, 0 failed** |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Targeted suites: `test_agent_command.py` 69 passed, `apps/test_cli_app.py` 64 passed,
`test_display_names.py` 6 passed, `entities/test_config.py` 31 passed, `test_load_config.py` 38 passed,
`test_set_hold_usecase.py` 8 passed — 216 together.

The baseline repair is in `e620bc5` (`docs(design): apply the approved Epic 9 contract clauses`) and
`e6ad16c` (`fix: sync shipped schemas and error codes to the design`). Gate 3 was red at `003bdec`
before them; it is green after them.

**AC result:**

| AC | Result |
| --- | --- |
| 9.2-1 | PASS — flags never read stdin; a daemon thread with `join(2)` proves the call answers; an open socket holding half an object is refused, not waited on |
| 9.2-2 | PASS — no-flag heredoc object is the input, from `StringIO`, a regular file, and a closed pipe |
| 9.2-3 | PASS — open silent stdin gives `None`, so the caller sends `{}`; `celestia inbox` answers `CF207` |
| 9.2-4 | PASS — `03-ingress-api/agent-commands.md:12` states the rule; read back, not edited by this Story |

**UAT:** none for this Story. The rule has no separate screen or file a person sees; the unit tests
prove flags beat stdin and the `--help` line states the rule. `TC-2.1-03` was updated to the CAP-2 rule
by `fb10afa` and is `NOT RUN` in `tests/uat/test-plan.md:371`, awaiting the next scheduled UAT run.

**Not proven:** real Claude Code socket behaviour; the pipe and the half-object pipe model it, they
are not the socket. Bytes already in a `TextIOWrapper` buffer are invisible to `select.poll`; the CLI
reads stdin once per process (T9, accepted). `celestia cmd -- <<JSON` stays refused; `--` is not a
documented input form (T9, accepted).


## Review Triage Log

| Finding | Verdict | Evidence |
| --- | --- | --- |
