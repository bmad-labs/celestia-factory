# Plan — Story 9.2: A `celestia` call never waits on its own input

Plan phase only. The builder writes the Story record and the code.

## Goal and success criteria

**Goal.** A `celestia` call always ends, whatever stdin the shell gives it, so one call can never freeze a
Role and hide its inbox (FR-34, CAP-2, `epics.md:2246-2264`).

**Definition of done.** The four acceptance criteria below each have a test that fails before the change
and passes after it; the four gate commands pass; no design file changes.

## Design status

No design change is needed: `03-ingress-api/agent-commands.md` Input row already states the rule
(`003bdec`) — with any flag stdin is not read; with no flag it is read only when ready at once; an open
stdin with no data is `{}` (`SPEC.md:44-51`).

## Files

| File | Change |
| --- | --- |
| `runtime/celestia/shared/transports/cli/agent_command.py` | `params_from` (`:47-52`): flags first, stdin only when no flag. `object_on_stdin` (`:55-68`): TTY check, then the readiness check, then `read()`. New private `_input_ready(source)` beside it. |
| `runtime/celestia/shared/transports/cli/test_agent_command.py` | New cases below; rewrite the one existing case that encodes the old rule. |
| `runtime/celestia/apps/cli_app.py` | No code change. `_object_from_stdin` (`:381-383`) and `_agent_call` (`:372-378`) inherit the fix. Check the docstrings still read true. |
| `runtime/celestia/apps/test_cli_app.py` | One case that `celestia inbox` with an open silent stdin answers, through `_object_from_stdin`. |

No other file. No new dependency.

## Behaviour to build

1. `params_from(command, argv, source)`: if `argv[len(command.words):]` holds at least one word, return
   `_flag_params(...)` and never touch `source`. This reverses today's "stdin wins when both are given".
2. With no word after the command, call `object_on_stdin`.
3. `object_on_stdin(source, name)`:
   - `source.isatty()` is True → `None` (a terminal is no input).
   - `_input_ready(source)` is False → `None`.
   - otherwise `source.read().strip()`; empty → `None`; not JSON → `InputError`; not one object →
     `InputError`. The existing messages stay verbatim.
4. `_input_ready(source)`: when `source` has a `fileno()`, return
   `bool(select.select([source], [], [], 0)[0])`. When it has none (`io.StringIO` in tests) or the fd is
   refused (`OSError`, `ValueError`), return True: an in-memory stream cannot block. Never call `read()`
   to decide readiness.

## First failing test

`runtime/celestia/shared/transports/cli/test_agent_command.py`:

`test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket`

```python
# Arrange
read_fd, write_fd = os.pipe()          # write end stays open: no data, no EOF, exactly the shell's socket
source = SilentStream(os.fdopen(read_fd, "r"))
argv = ["records", "tail", "--record", "diary"]
# Act
params = params_from(RECORDS_TAIL, argv, source)
# Assert
assert params == {"record": "diary"}
assert source.read_calls == 0
```

`SilentStream` wraps the file object, forwards `isatty()`/`fileno()`, and its `read()` increments
`read_calls`. Close both fds in a `finally`. It fails today because `params_from:49` reads first (`:59`).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 9.2-1 flags + open silent stdin answers within the runner answer timeout, never reads stdin | first test above; `read_calls == 0` is the "never reads" proof |
| 9.2-2 no flags + heredoc → the heredoc object is the input | existing `test_should_send_the_stdin_object_and_ignore_the_flags_when_both_are_given` splits in two: `test_should_send_the_stdin_object_when_the_call_has_no_flag` (keep) and `test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given` (new, flags win) |
| 9.2-3 no flags + open stdin with no data → `{}` | `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`; and `_object_from_stdin` answers `{}` in `apps/test_cli_app.py` |
| 9.2-4 the design Input row states the rule | read-back: `03-ingress-api/agent-commands.md` already holds the sentence; no test, cite it in the Story verification |

## Stdin cases the tests must cover

| Case | Stream | Expected |
| --- | --- | --- |
| heredoc / piped file | `io.StringIO('{"record": "diary"}')` or a real file | object read, parsed |
| open silent socket | `os.pipe()` with the write end open, nothing written | no read; flags used, or `None` |
| open stdin, no data ready, no flags | same pipe | `None` → caller uses `{}` |
| TTY | `SilentStream` whose `isatty()` is True | `None`; no read, no `fileno` call needed |
| closed empty stdin | `io.StringIO("")` | `None` |
| ready but not one JSON object | `io.StringIO("not json")`, `io.StringIO("[1]")` | `InputError`, message unchanged |

## Work order

1. Add `SilentStream` and the first test. Verify: red today, and it fails instead of blocking, because the
   stream counts instead of reading.
2. Add `_input_ready` and the `object_on_stdin` gate. Verify: first test green, the JSON and TTY tests stay
   green.
3. Reorder `params_from` to flags-first. Verify: the rewritten both-given test is green.
4. Add the `apps/test_cli_app.py` inbox case. Verify: green, and no `celestia inbox` path still reads a
   silent socket.

## Gate commands

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"` — no installer or `VERSION` change, so it stays green untouched.

## Risks

- **A socket test can hang CI.** The test must never reach a blocking `read()`. Two guards: `SilentStream`
  raises (or counts) instead of reading, and every fd is closed in `finally`. Do not run the call in a
  subprocess with an inherited pipe, and do not pass `sys.stdin` itself. A hanging test is worse than a
  red one.
- **Readiness is not completeness.** `select` says a byte is ready, not that the object is whole. Heredocs
  and redirected files close, so `read()` returns; a writer that sends half a line and keeps the pipe open
  would still block. Accepted: Claude Code's case is an open socket with **no** data; say so in the Story.
- **Buffered `TextIOWrapper`, or a closed fd.** `select` reads the fd, not the wrapper's buffer, so a
  stream whose buffer already holds bytes may answer "not ready" and drop input; `fileno()` on a closed
  stream raises `ValueError` and must count as "not ready", never as ready. The CLI reads stdin once per
  process, so no buffer exists yet — keep it that way.

## Out of scope

The runner answer timeout, `RUNNER_ANSWER_TIMEOUT`, the Role skills' heredocs, and the
`agent-commands.md` text. No UAT: no user-visible behaviour changes, and the unit test proves the rule.
