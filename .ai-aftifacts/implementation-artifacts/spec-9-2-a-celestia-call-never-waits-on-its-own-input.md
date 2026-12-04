---
id: '9.2'
title: 'A `celestia` call never waits on its own input'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: '003bdec'
deferred: []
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
| 1 | `shared/transports/cli/test_agent_command.py` — `test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket`; `read_calls == 0` is the "never reads" proof |
| 2 | `test_should_send_the_stdin_object_when_the_call_has_no_flag` (the old both-given case, split) |
| 3 | `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`; `apps/test_cli_app.py` — `test_should_answer_with_cf207_when_inbox_gets_an_open_silent_stdin` |
| 4 | read-back: `03-ingress-api/agent-commands.md:12` already holds the sentence; the design is not edited |

## Implementation Notes

- Design status: `03-ingress-api/agent-commands.md:12` already states the rule (`003bdec`). No design
  change, no `bmad-correct-course`.
- `params_from` reads the words after the command first. Any word means `_flag_params`; stdin is never
  touched. With no word, `object_on_stdin(...) or {}` keeps the old `{}` answer when stdin is empty.
- `object_on_stdin` gates in order: `isatty()` is True gives `None`; `_input_ready` is False gives
  `None`; only then `read()`. The JSON messages stay verbatim.
- `_input_ready(source)` asks `select.select([source], [], [], 0)` and never calls `read()`. A stream
  with no file descriptor (`io.StringIO`, which raises `io.UnsupportedOperation`) cannot block, so it
  is ready. A descriptor that is refused (`OSError`, `ValueError`, such as a closed stream) is **not**
  ready: the plan's risk row says a closed fd must never count as ready, and reading it would raise
  an uncaught `ValueError`. This is the one place the plan's behaviour list and its risk list differ;
  the risk list wins. A plan note, not a blocker.
- The help text line "Stdin wins when you give both." became false with the reversal. It now states
  the design rule. No test asserted the old sentence.
- The existing `apps/test_cli_app.py` case that asserted stdin wins was rewritten to assert flags win:
  `test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given`. The plan names only the
  new inbox case for that file, but the old case encodes the reversed rule and cannot stay green.
- `SilentStream` in the test module wraps a pipe file object, forwards `isatty()` and `fileno()`, and
  its `read()` increments `read_calls` and raises instead of blocking. A test that reaches a real read
  fails fast, never hangs.
- No UAT. No user-visible behaviour changes; the unit tests prove the rule (epic-9 context §8).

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

**Commands:**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1136 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **5984 passed, 9 failed**; none of the 9 touches this Story's files (see below) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

The targeted suites are green: `test_agent_command.py` 51 passed, `apps/test_cli_app.py` 64 passed.

The nine gate-3 failures are environment state, not a regression:

- Five fail on a clean `003bdec` worktree without this diff: `term-set` schema copy, `P_INBOX_ITEM`,
  `P_LAB_CREATED`, `factory-plan` schema copy, and `test_error_codes`. The design sources and the
  shipped copies already disagreed at the baseline commit.
- Four come from another agent's uncommitted design edits in the working tree
  (`P_HOLD_DRAFT_CLEARED`, `hold.draft-cleared`, the record catalog, the shipped-schema list).
- A clean `003bdec` worktree with only this Story's four code files answers **5986 passed, 5 failed**,
  the same five pre-existing failures. The diff adds no failure.

**AC result:**

| AC | Result |
| --- | --- |
| 9.2-1 | PASS — flags path never calls `read`; `source.read_calls == 0` |
| 9.2-2 | PASS — no-flag heredoc object is the input |
| 9.2-3 | PASS — open silent stdin gives `None`, so the caller sends `{}`; `celestia inbox` answers `CF207` |
| 9.2-4 | PASS — `03-ingress-api/agent-commands.md:12` states the rule; the design was not edited |

**UAT:** none. No user-visible behaviour changes; the unit tests prove the rule (epic-9 context §8).

**Not proven:** a writer that sends half an object and keeps the pipe open still blocks in `read()`.
`select` proves a byte is ready, not that the object is whole. Claude Code's case is an open socket with
no data (plan risk row); heredocs and redirected files close.


## Review Triage Log

| Finding | Verdict | Evidence |
| --- | --- | --- |
