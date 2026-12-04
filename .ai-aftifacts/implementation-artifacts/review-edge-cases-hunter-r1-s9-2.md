# Review — Story 9.2, lens Edge Cases Hunter (r1)

Object: branch `fix/9-2-stdin-no-wait`, head `a5bd5cd`, base `003bdec`.
AC: `epics.md:2246-2264`; contract `SPEC.md` CAP-2; design `designs/03-ingress-api/agent-commands.md:12`.
Read-only. No code, test, design or Story file changed.

Method: read the diff, then traced each stdin shape (`tty`, `/dev/null`, regular file, empty file, pipe
with data, pipe silent, pipe half object, socket data then close, socket half object, closed wrapper,
closed fd 0, buffered `TextIOWrapper`, `io.StringIO`). Reproduced each result with a scratch script
against `runtime/`; ran the two subject suites (115 passed). Also walked every `celestia` entry point
that touches stdin.

Result: **1 high, 3 medium, 4 low**. Highest: a writer that sends half an object and keeps the pipe
open still blocks in `read()`, which is the freeze FR-34 and CAP-2 exist to prevent.

| # | Severity | Real? | Where | Quoted line | Failing scenario | Smallest fix |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | high | real, narrow trigger | `runtime/celestia/shared/transports/cli/agent_command.py:61-63` | `if not _input_ready(source):` / `text = source.read().strip()` | A pipe or socket that sends `{"n"` and stays open. `select` says readable; `read()` then waits for EOF. Reproduced with `os.pipe()` and `socket.socketpair()`: a no-flag `celestia records tail` freezes. CAP-2 says a no-flag call reads stdin "only when input is ready at once"; the object is not ready, but the code reads. The build report defers this. | After the readiness check set the descriptor non-blocking (`os.set_blocking(fd, False)`) and treat `BlockingIOError` as no input, or read under a short deadline. Add the partial-object case to the tests. |
| 2 | medium | real, false-passing test | `runtime/celestia/shared/transports/cli/test_agent_command.py:116-126` (also `:128-138`) | `stdin = io.StringIO('{"record": "memory", "n": 2}')` | AC-2's heredoc test and the both-given test use `io.StringIO`. `StringIO.fileno()` raises `io.UnsupportedOperation`, so `_input_ready` returns True without `select`. No test sends a real descriptor that holds data. A defect that makes `_input_ready` return False for every real fd passes the suite while every heredoc silently becomes `{}`. | Add a case with `os.pipe()`, write the JSON, close the write end, and assert the object. Add a `/dev/null` case. Keep `StringIO` for the no-descriptor branch. |
| 3 | medium | real, plan defect | `.ai-aftifacts/planning-artifacts/epics.md:883` | `stdin wins when both are given` | Story 2.1's AC still states the reversed rule. The design (`agent-commands.md:12`, `designs/README.md:133`) and this code say flags win. A later reader of Story 2.1 would restore the hang. The Story record says "no design change, no `bmad-correct-course`"; true for the design, but the plan AC stays stale. | Correct Story 2.1's AC to the new rule with `bmad-correct-course`. `epics.md` is editable by BMAD skills. |
| 4 | medium | real, latent | `runtime/celestia/shared/config/schemas/term-set.schema.json:68` and `runtime/celestia/shared/config/load_config.py:161` and `runtime/celestia/shared/domain/rules/display_names.py:35` | `names = {name: fixed_id for fixed_id, name in term_set.names.items() if _is_agent(fixed_id)}` | The baseline sync copies the CAP-10 `nameEntry` (`oneOf` a string or `{name, pronouns}`). `load_config` keeps the raw value (`names=MappingProxyType(dict(term_set["names"]))`). A role entry in the object form makes `name` a dict key: `TypeError: unhashable type: 'dict'`. Reproduced with `po = {name = "Paimon", pronouns = "she/her"}`. Reachable when a User writes the documented CAP-10 form before Story 9.10 lands. The shipped Term Sets use strings, so it is dormant now. | Normalise in `_load_term_set` (`v["name"] if isinstance(v, dict) else v`) and carry pronouns when 9.10 lands, or ship the string-only schema until then. |
| 5 | low | real, unusual | `runtime/celestia/shared/transports/cli/agent_command.py:59` | `if source.isatty():` | Closed stdin. fd 0 closed at exec makes `sys.stdin` `None` (`AttributeError`); a closed wrapper raises `ValueError`. Both are outside `_input_ready`'s guard. Reproduced with `0<&-`: `celestia records tail` prints a traceback and answers `CF999`, exit 1, instead of running with `{}`. It ends (no hang). Pre-existing; the build report defers it. | Wrap `isatty()` in the same `except (AttributeError, OSError, ValueError): return None` guard. |
| 6 | low | real, narrow | `runtime/celestia/shared/transports/cli/agent_command.py:52-53` | `if arguments:` / `return _flag_params(command, arguments)` | `celestia records tail -- <<'JSON'` now raises `InputError: -- is not a field`; before, stdin won and `--` was ignored. Same for a bare `""` argument. Reproduced. No skill or design example uses `--`. | Remove a leading `--` from `arguments` before the empty test and before `_flag_params`. |
| 7 | low | theoretical today | `runtime/celestia/shared/transports/cli/agent_command.py:84` | `return bool(select.select([descriptor], [], [], 0)[0])` | Bytes already in the `TextIOWrapper`/`BufferedReader` buffer are invisible to `select`. If any caller reads stdin before `object_on_stdin`, a ready object is dropped or parsed short: reproduced `InputError: The x input is not JSON` after a one-char read. The CLI reads stdin once per process, so no current path reaches it. | No change for the current call graph. Keep the rule that only this function reads stdin. |
| 8 | low | verification gap | `runtime/celestia/shared/transports/cli/test_agent_command.py:97-114`, `:140-156`; `spec-9-2-…md:70` | `read_fd, write_fd = os.pipe()  # the write end stays open: no data, no EOF, the shell's socket` | The test shapes are pipes, not sockets, and the Story runs no UAT. CAP-2 names "an open, silent socket". I checked a socketpair: silent → not ready; data then close → read; half object → blocks, same as the pipe. No product difference found, so this is evidence, not a defect. | Optional: make the silent case a `socket.socketpair()` so the test shape matches CAP-2. |

## Checked, no finding

- `/dev/null`, regular file with an object, empty file, a terminal, a pipe with data then closed, and a
  socket closed after data all answer correctly (traced).
- `select` on macOS behaves as the code assumes for each shape above. A regular file is always ready.
- Hooks (`hook_io.py:29`) and `statusline_app.py:59` read stdin outside `params_from` and
  `object_on_stdin`, but neither is a `celestia` call and Claude Code writes then closes hook stdin.
  Every `celestia` stdin path is `_agent_call`, `_inbox`, or `_final_save`; all three use the new rule.
- The baseline copy is mechanical: `test_schemas.py:36-47` compares the shipped bytes with the design
  folder, so the copy can not drift. That test can not detect a *design* error (it derives the expected
  set from the design folder) — pre-existing. The one real consequence of the copy is finding 4.
- `hold.draft-cleared` in the inbox kinds does not leak into `celestia inbox`: `unacked()` filters
  `record.kind == "inbox.item"` (`runtime/celestia/shared/domain/rules/inbox.py:44`).
- New codes `CF208`, `CF209`, `CF613` are unique and match the design table; the targeted suites pass
  (115 tests).

## Deletion check

Findings 3 and 6 are the removal-shaped risks: the "stdin wins" contract is retired in `epics.md` but
not re-established there, and a lone `--` loses its old meaning. No other removed behaviour is orphaned.

## Claims check

The build report's claims hold except two: "the diff adds no failure" is true for the tested suites,
and "a refused descriptor ... is not ready" is true, but the report does not mention that `isatty()`
runs before the guard (finding 5). The deferral of the half-object read is accurate, and it is finding 1.
