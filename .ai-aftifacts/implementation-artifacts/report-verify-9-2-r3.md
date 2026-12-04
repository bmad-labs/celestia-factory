# Verify report — Story 9.2, round 3 (final)

Verifier session `verifier-9-2`, independent of the builder.

Object: branch `fix/9-2-stdin-no-wait`, head `a89bd8f`, base `003bdec`. Round-2 fix `a89bd8f`;
`860d444` states the CAP-2 rule in `epics.md`.

Exported copy for mutation work: `/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-2-r3`
(`git worktree add --detach a89bd8f`). The builder's tree was never mutated. The copy is removed at the
end of this round.

**Verdict: PASS.** All rows R1-R7 and R9 are fixed; R8 and R10 are accepted by the triage. AC 1-4 pass,
including AC1's time bound. No high defect. Three low findings, all about test margin or stale wording.

## 1. Gates at `a89bd8f`

| # | Command | Count |
| --- | --- | --- |
| 1 | `ruff format --check` | `1136 files already formatted`, 0 would reformat |
| 2 | `ruff check` | `All checks passed!`, 0 findings |
| 3 | `pytest` | **6019 passed, 0 failed** in 366.13 s |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail**, 0 skipped |

6019/0 confirmed. The six targeted suites the Story record names give 210 passed, as it states.

## 2. Triage rows

| Id | Verdict | Evidence |
| --- | --- | --- |
| R1 | **fixed** | `agent_command.py:110-145` `_drained_text` uses `select.poll` and `os.read` only after a ready poll, so no blocking read on a pipe or socket. Three named, bounded waits: `STDIN_FIRST_BYTE_WAIT = 0.2` (`:27`), `STDIN_QUIET_WAIT = 0.1` (`:30`), `STDIN_TOTAL_WAIT = 5.0` (`:32`). The first poll uses the first-byte wait, every later poll the quiet wait, and `deadline - time.monotonic()` clamps each poll and ends the loop. Late writer: `test_agent_command.py:229-249` sleeps 50 ms then writes; it parses. |
| R2 | **fixed** | The loop reads chunks until EOF, quiet, or the cap; a 100 KiB object spans more than one 64 KiB pipe buffer and parses: `test_agent_command.py:320-332`. |
| R3 | **fixed** | `total > STDIN_LIMIT` raises `InputError(f"The {name} input is larger than the stdin limit of {STDIN_LIMIT} bytes")` (`:139-140`), not "not JSON". Tests: exactly at the cap `:335`, one byte under `:349`, one over `:363` (message asserted in full). |
| R4 | **fixed** | `name_of(value)` at `entities/config.py:97-109` is the one reader for both forms; `TermSet.display_names` at `:118-121` maps id to name string, and `display_name` (`:123`) reads it. Every reader uses it: `display_names.py:35`, `execute_request_usecase.py:1608`, `set_hold_usecase.py:68`, `load_config.py:165`. A nameless entry is refused at load as `CF608` (`load_config.py:166-171`, `ErrorCode.CONFIG_INVALID` = `CF608`), message `term-sets/teyvat.toml: names.po: the display name must be a string`. No `TypeError`/`KeyError`: `name_of` answers `""` and the loader refuses it first. Tests on each reader (`test_config.py`, `test_load_config.py`, `test_set_hold_usecase.py`, `test_execute_request_usecase.py` CF407 shadow case). |
| R5 | **fixed** | `test_agent_command.py:209-226` writes `{"record": "memory", "n": 2}`, calls with flags, then reads the pipe and asserts `remaining == payload`. The bytes survive, so a read-then-discard cannot pass. `FlagStream` (`:41-54`) also fails on any method call, so the flags path never touches stdin. |
| R6 | **fixed** | Folded into R4: `name_of` guards every shape, the loader refuses a malformed entry as `CF608`, and `display_name_index` reads the normalized mapping, so no unhashable key reaches it. |
| R7 | **fixed** | The text decodes with `getattr(source, "encoding", None) or "utf-8"` (`:142`); test `:384-395` decodes a latin-1 pipe. A directory fd is no input: `:398-410` opens the tmp dir and asserts `None`; `os.read` on it raises `OSError`, caught at `:132-133`/`:135-136`. `select.poll` removes the `FD_SETSIZE` limit; recorded at `spec-9-2-…md:80`. |
| R9 | **fixed** | `spec-9-2-…md:52-90` names `_stdin_text` and `_drained_text`, the three waits, `select.poll`, `name_of`, `display_names`, `CF608`; `:52-56` names `6445dd5` and `860d444`; `:98-105` holds 1136 / All checks passed / 6019 passed, 0 failed / 36 pass and the two baseline commits; `:89-95` states the CAP-2 case state and the no-UAT reason. One stale word: `:145` says bytes in a buffer are "invisible to `select`" while the code now uses `poll` (F3). |
| R8 | accepted | Story 9.9 owns `--clear-draft`; recorded in the Story notes. |
| R10 | accepted | No UAT; `TC-2.1-03` is `NOT RUN` and awaits the next scheduled run. Recorded at `spec-9-2-…md:92-95`. |

T8 from round 1 is now closed: `epics.md:883` states the CAP-2 rule ("with any flag, stdin is not read;
with no flag, stdin is read only when input is ready at once, and an open stdin with no data is `{}`").

## 3. Mutations (exported copy)

### Mutation 1 — `STDIN_FIRST_BYTE_WAIT = 0` (`agent_command.py:27`)

```text
FAILED ...::test_should_read_the_object_when_the_pipe_writer_writes_after_the_reader_opens
1 failed, 1 warning in 0.12s
```

**Red.** The 50 ms late writer is missed with a zero first-byte wait, which is the R1 failure. The first
wait is load-bearing and its test catches its removal.

### Mutation 2 — `STDIN_QUIET_WAIT = 0` (`agent_command.py:30`)

Alone, the 100 KiB test passed 3 of 3 runs. In the full-file run:

```text
FAILED ...::test_should_parse_the_object_when_the_pipe_carries_more_than_one_pipe_buffer
FAILED ...::test_should_refuse_a_pipe_input_larger_than_the_stdin_limit
2 failed, 127 passed, 3 warnings in 5.73s
```

**Red, but only under load.** The quiet window is covered, not deterministically: the writer thread
usually refills the pipe within the 0.1 s window, so the test's margin is one scheduler round trip
(F2). The shipped code passed it in the 6019 run.

### Mutation 3 — bypass `display_names` (`config.py:121` → `dict(self.names)`)

```text
FAILED entities/test_config.py::test_should_return_the_name_when_the_term_set_value_is_an_object
FAILED entities/test_config.py::test_should_answer_no_name_when_a_term_set_value_has_no_string_name
FAILED control/usecases/test_set_hold_usecase.py::test_should_resolve_the_name_when_the_term_set_entry_is_an_object
FAILED delivery/usecases/test_execute_request_usecase.py::test_should_refuse_cf407_when_a_name_would_shadow_an_object_form_term_set_name
FAILED rules/test_display_names.py::test_should_read_the_name_when_a_term_set_value_is_an_object
5 failed, 328 passed in 205.48s
```

**Red across four reader suites.** The R4/R6 normalization is proven by each reader, not only by the
entity. `test_load_config.py`'s object-form case stays green because the loader normalizes first — a
second layer, not a gap.

## 4. Acceptance criteria at `a89bd8f`

| AC | Contract | Test | `file:line` | Result |
| --- | --- | --- | --- | --- |
| 9.2-1 flags + open silent stdin answers within the runner answer timeout, never reads | `epics.md:2254-2255` | `test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket`; `test_should_leave_the_pipe_unread_when_the_call_has_flags`; `test_should_answer_within_two_seconds_…`; `test_should_refuse_within_two_seconds_…`; `apps/test_cli_app.py:454` | `test_agent_command.py:166`, `:209`, `:432`, `:451` | PASS |
| 9.2-2 no flags + heredoc object is the input | `epics.md:2257-2258` | `test_should_send_the_stdin_object_when_the_call_has_no_flag`; regular file; closed pipe; 100 KiB; late writer | `test_agent_command.py:185`, `:293`, `:306`, `:320`, `:229` | PASS |
| 9.2-3 no flags + open stdin, no data → `{}` | `epics.md:2260-2261` | `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`; the inbox case | `test_agent_command.py:252`; `apps/test_cli_app.py:454` | PASS |
| 9.2-4 the design Input row states the rule | `epics.md:2263-2264` | read-back | `designs/03-ingress-api/agent-commands.md:12` | PASS |

**AC1's time bound against `timings.py`.** `timings.py:74` sets `RUNNER_ANSWER_TIMEOUT =
timedelta(seconds=30)`. The drain's own ceiling is `STDIN_TOTAL_WAIT = 5.0` s (`agent_command.py:32`), a
6× margin under the runner timeout, and the bounded tests assert the answer within 2 s
(`test_agent_command.py:102`), 15× tighter than the AC allows. The thread bound is the pass condition,
and mutation 1 shows a bounded test can fail.

**AC4 read-back.** `git diff 003bdec a89bd8f -- …/designs/03-ingress-api/agent-commands.md` is empty: the
Input row is byte-identical to the base. The branch's design edit is `6445dd5` (`control.hold`), not this
Story's row.

## 5. Findings

| # | Severity | Finding | Location |
| --- | --- | --- | --- |
| F1 | low | `STDIN_TOTAL_WAIT` has no test. Setting it to 0 would break every pipe read, so a zero is caught, but raising it (removing the total bound) is not caught by any test. The value is a safety net with a 6× margin under `RUNNER_ANSWER_TIMEOUT`; a test would cost 5 s. | `agent_command.py:32` |
| F2 | low | `test_should_parse_the_object_when_the_pipe_carries_more_than_one_pipe_buffer` depends on the writer refilling the pipe within one 0.1 s quiet window. It passed alone 3 of 3 and in the 6019 run, but it failed under full-file load with the window removed, so its margin is one scheduler round trip. A writer that sleeps between chunks would make the test deterministic. | `test_agent_command.py:320-332` |
| F3 | low | The Story record's "Not proven" says buffered bytes are "invisible to `select`"; the code now uses `select.poll`. The claim holds, the helper name is stale. | `spec-9-2-…md:145` |

No high or medium finding. This round edited no product code, design, Story record, test or UAT case.

## 6. Not verified

- Real Claude Code socket behaviour: no `claude` process was driven. A pipe and a half-object pipe model
  the socket; they are not the socket.
- `celestia` end to end against a live runner: `apps/test_cli_app.py` uses `running_runner()`, a fake.
- `TC-2.1-03` was not run; it is `NOT RUN` in the plan by decision.
- A descriptor at or above `FD_SETSIZE`: `select.poll` has no such limit, so no test exercises the old
  boundary.
