# Review 9.2 r1 — Verification Gap Finder

Object: `003bdec..a5bd5cd` on `fix/9-2-stdin-no-wait`. Read-only. Lens: criteria with no proof,
tests that pass while the product is wrong, record claims without evidence.

Verified at head: full suite `5993 passed` in 411 s; targeted `test_agent_command.py` + `test_cli_app.py`
`115 passed`; `pyproject.toml` has no pytest timeout plugin or `timeout` option.

## Findings

### 1. AC1's "answers within the runner answer timeout" has no observation, only "does not read"

- **Severity:** high.
- **Locations:** `.ai-aftifacts/planning-artifacts/epics.md:2255`;
  `runtime/celestia/shared/transports/cli/test_agent_command.py:113`;
  `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md:112`.
- **Quoted criterion:** "**Then** the call answers within the runner answer timeout and never reads
  stdin" (`epics.md:2255`).
- **Quoted record claim:** "| 9.2-1 | PASS — flags path never calls `read`; `source.read_calls == 0` |".
- **Gap:** the proof is `assert source.read_calls == 0` plus `assert params == {"record": "diary"}`. No
  test bounds wall-clock time, and `pyproject.toml` sets no pytest timeout, so a blocking call stalls
  the suite instead of failing it. `SPEC.md:47-48` asks for more than the record claims: "A test runs
  `celestia inbox` with an open, silent socket as stdin and gets an answer within the runner answer
  timeout."
- **Demonstration:** change `agent_command.py:83` from `select.select([descriptor], [], [], 0)` to a
  blocking `select.select([descriptor], [], [])`. `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`
  (`test_agent_command.py:140`) then waits forever on the empty pipe: the product is wrong (a call
  hangs), and the run reports nothing instead of a failure. The same change leaves the inbox case
  (`test_cli_app.py:454`) passing only because `SilentStdin` is never read.
- **Smallest closing test:** wrap the `celestia inbox` silent-socket case in a wall-clock bound —
  `pytest.mark.timeout(RUNNER_ANSWER_TIMEOUT.total_seconds())` with `pytest-timeout`, or run the call
  in a subprocess with `timeout=`. Add the same bound to the no-flag silent unit case.

### 2. AC2's heredoc is proven only on the `StringIO` branch that production never takes

- **Severity:** high.
- **Locations:** `runtime/celestia/shared/transports/cli/agent_command.py:75-86`;
  `runtime/celestia/shared/transports/cli/test_agent_command.py:116-127`.
- **Quoted code:** `return bool(select.select([descriptor], [], [], 0)[0])`
  (`agent_command.py:83`).
- **Quoted test:** `stdin = io.StringIO('{"record": "memory", "n": 2}')` (`test_agent_command.py:119`).
- **Gap:** `io.StringIO.fileno()` raises `io.UnsupportedOperation`, which the code catches and answers
  `True` (`agent_command.py:80`) before any `select` runs. The only no-flag heredoc test therefore
  covers the in-memory shortcut. A real heredoc or `<file` trips `TextIOWrapper.fileno()` and the
  `select` branch — the branch that decides whether the object is read — and no test in the repo
  exercises it: `grep` for `params_from`/`object_on_stdin` in tests shows every call passes
  `io.StringIO(...)` or the open pipe (never a descriptor with data), and `tests/` has no heredoc or
  CLI-level stdin case.
- **Demonstration:** put the descriptor in the wrong list, `bool(select.select([], [descriptor], [], 0)[1])`,
  or return `False` from the `select` failure path. Every no-flag heredoc then sends `{}` in production
  while all 5993 tests pass: the silent-pipe test expects `None` (still `None`), the `StringIO` test
  still takes the caught-exception branch, and the inbox case never reaches this code path with data.
- **Smallest closing test:** write `{"record": "diary"}` into one end of an `os.pipe()`, close the
  write end, call `params_from(RECORDS_TAIL, ["records", "tail"], os.fdopen(read_fd))`, and assert
  `{"record": "diary"}`. This is the AC2 case as the shell delivers it.

### 3. AC3's "runs with `{}` as its input" is asserted only as "the inner helper returns None"

- **Severity:** medium.
- **Locations:** `runtime/celestia/shared/transports/cli/agent_command.py:54`;
  `runtime/celestia/shared/transports/cli/test_agent_command.py:140-155`;
  `runtime/celestia/apps/test_cli_app.py:454-480`.
- **Quoted code:** `return object_on_stdin(source, command.command.removeprefix("celestia ")) or {}`
  (`agent_command.py:54`).
- **Gap:** the unit test calls `object_on_stdin` and asserts `None`; the apps case asserts exit 3 and
  `CF207`. No test asserts the params a silent, no-flag call actually sends. `CF207` is the
  not-inside-a-session refusal, which the runner answers from the socket peer before it reads any
  params, so both tests pass whether the CLI sends `{}` or nothing.
- **Demonstration:** delete ` or {}` on `agent_command.py:54` and on `cli_app.py:383`. `params_from`
  then returns `None` for a no-flag silent stdin. Both tests stay green (`object_on_stdin` still returns
  `None`; `inbox` still answers `CF207`), while the AC's `{}` is not what the runner receives.
- **Smallest closing test:** `assert params_from(RECORDS_TAIL, ["records", "tail"], silent_pipe) == {}`,
  or record the `RecordingRunner.calls` params for `celestia inbox` with a silent `source` and assert
  `("agent.inbox", {})`.

### 4. AC1 is not exercised at the CLI boundary with flags and a silent socket

- **Severity:** medium.
- **Locations:** `runtime/celestia/apps/cli_app.py:372-378`;
  `runtime/celestia/apps/test_cli_app.py:972-990`.
- **Quoted code:** `params = params_from(command, argv, source)` (`cli_app.py:377`).
- **Gap:** the only apps-level silent-stdin case is `celestia inbox`, which goes through
  `_object_from_stdin` (`cli_app.py:271`), not `_agent_call`. The apps-level flags case
  (`test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given`) passes
  `io.StringIO('{"record": "memory", "n": 2}')`, which returns at once. AC1 names "a `celestia` call
  with flags", so the boundary that Agents call is unproven for the hang case.
- **Demonstration:** add `_object_from_stdin(source, command.command)` before `params_from` in
  `_agent_call` (say, to log what the Agent sent). A command holding `<` with flags then blocks in
  production; both apps cases still pass (the `StringIO` returns, and flags still win the assertion).
- **Smallest closing test:** `main(["records", "tail", "--record", "diary"], source=silent_pipe)` with
  `RecordingRunner`, asserting exit 0 and `fake.calls == [("agent.records.tail", {"record": "diary"})]`.

### 5. The record's stated closed-descriptor rule has no test

- **Severity:** medium.
- **Locations:** `runtime/celestia/shared/transports/cli/agent_command.py:80-85`;
  `spec-9-2-...:60-64`.
- **Quoted record claim:** "A descriptor that is refused (`OSError`, `ValueError`, such as a closed
  stream) is **not** ready".
- **Gap:** no test drives either `except` clause: every test stream is an `io.StringIO`, an open pipe,
  or a class overriding `isatty`. The plan's risk row calls the closed-fd case out by name
  (`plan-9-2.md` "Buffered `TextIOWrapper`, or a closed fd"), and the report presents the resolution as
  a decision, so it is a claim with no evidence.
- **Demonstration:** flip `agent_command.py:81` to `return True`. A wrapper whose `isatty()` works and
  whose `fileno()` raises `ValueError` then reaches `read()` and raises an uncaught `ValueError`; all
  tests pass.
- **Smallest closing test:** a `SilentStream`-like object whose `isatty()` returns `False` and whose
  `fileno()` raises `ValueError`; assert `object_on_stdin` returns `None` and `read` was not called.

### 6. The Story record's `## Verification` is the pre-repair state and contradicts the branch content

- **Severity:** medium.
- **Locations:** `spec-9-2-...:94`, `:104`, `:46`; `report-build-9-2.md:92-96`;
  `.ai-aftifacts/planning-artifacts/.../designs/` in `e620bc5`.
- **Quoted record line:** "| 3 | `pytest` | **5984 passed, 9 failed**; none of the 9 touches this
  Story's files (see below) |" (`spec-9-2-...:94`).
- **Quoted record line:** "| 4 | read-back: `03-ingress-api/agent-commands.md:12` already holds the
  sentence; the design is not edited |" (`:46`).
- **Gap:** at head the suite answers `5993 passed`, 0 failed (measured, this review). The record still
  reports the branch as red and attributes four failures to "another agent's uncommitted design edits"
  (`:104`), while the branch itself commits those design files in `e620bc5` and the shipped copies in
  `e6ad16c`; `report-build-9-2.md:96` repeats "they were left alone and not staged". The design folder
  is edited on this branch (`01-project-structure/error-codes.md`, `02-factory-records/*`,
  `03-ingress-api/_api.json`, `05-claude-code-integration/hooks.md`, READMEs), so "the design is not
  edited" holds for `agent-commands.md` only. No run folder, log path or command transcript is named;
  the numbers reproduce, so the gap is accuracy, not invention.
- **Smallest closing step:** re-run gate 3 at head, write `5993 passed, 0 failed` with the command and
  date, and scope the AC4 sentence to "`agent-commands.md` is not edited".

### 7. "No UAT" rests on a claim the Story's own premise contradicts

- **Severity:** medium.
- **Locations:** `spec-9-2-...:70`, `:118`; `report-build-9-2.md:106`; `epics.md:2249-2250`.
- **Quoted record line:** "**UAT:** none. No user-visible behaviour changes; the unit tests prove the
  rule (epic-9 context §8)."
- **Gap:** the Story's premise is "one call never freezes a Role and hides its inbox" (`epics.md:2250`).
  A call that used to hang and now answers is a change the User and the Roles observe, and the rule it
  reverses is one Agents relied on ("Stdin wins when you give both" before `agent_command.py:37`). The
  skip rule allows a skip when a Story has no user-visible behaviour; this Story's fix is exactly that
  behaviour, on a VM harness that can run `celestia inbox` with an open socket.
- **Smallest closing step:** add one `tests/uat/testcases/TC-9-2-01-...md` case (or mark it BLOCKED with
  the missing harness) and its plan row; the case runs `celestia` with a silent socket in the guest and
  asserts an answer before the runner timeout.

### 8. The changed help sentence has no test

- **Severity:** low.
- **Locations:** `runtime/celestia/shared/transports/cli/agent_command.py:37`;
  `test_agent_command.py:44-49`.
- **Quoted line:** `"Input: one JSON object on stdin, or these flags. With any flag, stdin is not read.",`
- **Gap:** the help test asserts the description, the schema field and an error code; it never asserts
  the Input line. A revert to "Stdin wins when you give both." leaves every test green, and the report's
  own gap note says "No test asserted the old sentence" — true, and none asserts the new one.
- **Smallest closing test:** `assert "With any flag, stdin is not read." in text` in the help test.

### 9. The repair's "in the document's order" is not checked

- **Severity:** low.
- **Locations:** `report-build-9-2.md:139-141`; `runtime/celestia/utils/test_error_codes.py:25-32`.
- **Quoted report line:** "added `CF208 ...`, `CF209 ...` and `CF613 ...` to
  `runtime/celestia/utils/error_codes.py`, in the document's order."
- **Gap:** the parity test compares sets, so member order is unverified. Everything else in the
  baseline-repair paragraph is backed: shipped schemas are byte-compared for `02-factory-records`,
  `06-data-modeling` and `shared/config/schemas`; error codes and statuses are exact set equality
  against `error-codes.md`; the catalog count `41` is pinned and `render --check` re-derives the file
  from `_catalog.json`.
- **Smallest closing step:** either drop "in the document's order" or assert the `ErrorCode` member
  order equals the document row order.

## Check answers

1. **AC map.** AC1: half proven (`read_calls == 0`), timeout clause unproven (finding 1), CLI-flags
   case absent (finding 4). AC2: proven only on the `StringIO` branch (finding 2). AC3: proven on the
   inner helper, not on `{}` at the call (finding 3). AC4: read-back only.
2. **False passes named:** blocking `select` (finding 1), wrong `select` list (finding 2), dropped
   `or {}` (finding 3), an extra stdin read in `_agent_call` (finding 4), `return True` on a refused
   fd (finding 5).
3. **AC1 timeout:** no observation. The tests prove "does not read", not "answers within
   `RUNNER_ANSWER_TIMEOUT`" (`timings.py:74`); a hang stalls the suite.
4. **AC4:** read-back is acceptable here — the deliverable is a design sentence, and `agent_command.py`
   does not read the design at run time (D19); `agent-commands.md:12` states the rule verbatim. The
   record's wider "the design is not edited" is not supported (finding 6).
5. **Record Verification:** real counts for the pre-repair working tree, no run reference; stale against
   head and contradicted by the committed design files (finding 6).
6. **Baseline repair:** does not claim more than its tests prove, except "in the document's order"
   (finding 9). `5993 passed` measured.
7. **"No UAT":** not supported by the user-visible surface (finding 7).

## Other findings

- The branch commits Epic 9 contract clauses for unbuilt Stories — `control.hold.clear_draft` and
  `CF302` in `_api.json`/`control.hold.md`, `hold.draft-cleared` in the inbox kinds, `CF208`, `CF209`,
  `CF613`. Parity tests pin the design copies, and no test pins a runtime producer for these: no
  `clear_draft` handling exists in `runtime/` (`grep clear_draft` finds none), and no code raises
  `CF208`/`CF209`/`CF613`. That is Story 9.9/9.11/9.14 work on a 9.2 branch; the repair is honest about
  scope, but the diff widens the branch's contract surface beyond the Story.
