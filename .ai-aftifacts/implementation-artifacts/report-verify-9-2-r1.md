# Verify report — Story 9.2: A `celestia` call never waits on its own input

Round r1. Verifier session `verifier-9-2`, independent of the builder.

Object: branch `fix/9-2-stdin-no-wait`, head `a5bd5cd`, base `003bdec`.
Exported copy for mutation work: `/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-2-copy`
(`git worktree add --detach a5bd5cd`). The builder's tree was never mutated. The copy is removed at the end of
this round.

**Verdict: PASS with findings.** No high defect. Two medium findings (stale gate-3 row in the Story record;
the `select`-true branch has no test). AC 1-4 all pass.

## 1. Gates (counts, from the repo root, head `a5bd5cd`)

| # | Command | Count |
| --- | --- | --- |
| 1 | `ruff format --check` | `1136 files already formatted`, 0 would reformat |
| 2 | `ruff check` | `All checks passed!`, 0 findings |
| 3 | `pytest` | **5993 passed, 0 failed** in 368.33 s |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail**, 0 skipped |

Gate 3 is green at head. The builder's `5984 passed, 9 failed` was the state before the baseline repair
(`e6ad16c`); see §4.

## 2. Falsification

Three mutations, each applied to the exported copy, each followed by `git checkout --` restore.

### Mutation A — remove the `params_from` flags-first branch (the requested one)

`agent_command.py:51-54` replaced with the pre-fix stdin-first order:

```python
    from_stdin = object_on_stdin(source, command.command.removeprefix("celestia "))
    if from_stdin is not None:
        return from_stdin
    return _flag_params(command, arguments)
```

Result: **the named AC1 test stays GREEN.**

```text
1 failed, 50 passed in 0.05s
FAILED ...::test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given
runtime/celestia/shared/transports/cli/test_agent_command.py:137: AssertionError
E         {'record': 'memory'} != {'record': 'diary'}
```

Why: `object_on_stdin` still gates on `_input_ready`, and `select` says the silent pipe is not ready, so the
stdin-first order also returns `None` and never calls `read`. The AC1 test proves the AC's *behaviour*
(no read), not the flags-first *branch*. The branch is covered only by the both-given test. See D3.

### Mutation B — restore the whole pre-fix `agent_command.py` (`003bdec`)

Result: **the named AC1 test goes RED**, at the exact line the Story record claims:

```text
E       AssertionError: a call with flags must not read stdin
runtime/celestia/shared/transports/cli/test_agent_command.py:34: AssertionError
FAILED ...::test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket
FAILED ...::test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given
FAILED ...::test_should_return_no_object_when_stdin_is_open_and_holds_no_data
3 failed, 48 passed in 0.06s
```

The regression is caught. The Story record's "Red before the fix" block (`spec-9-2-…md:76-86`) is true.

### Mutation C — invert the `select` result (`agent_command.py:84` → `not bool(...)`)

Result: caught. 2 failed, 113 passed — the two silent-pipe tests.

### Mutation D — `_input_ready` always returns `False` (real fd never ready)

Result: **not caught.** 115 passed, 0 failed across `test_agent_command.py` and `apps/test_cli_app.py`.
A change that makes every real pipe, heredoc and redirected file yield `{}` is invisible to the suite.
See D2.

## 3. AC map

| AC | Contract | Test | `file:line` | Result |
| --- | --- | --- | --- | --- |
| 9.2-1 flags + open silent stdin answers, never reads | `epics.md:2254-2255` | `test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket`; `test_should_answer_with_cf207_when_inbox_gets_an_open_silent_stdin` | `runtime/celestia/shared/transports/cli/test_agent_command.py:97`; `runtime/celestia/apps/test_cli_app.py:454` | PASS |
| 9.2-2 no flags + heredoc object is the input | `epics.md:2257-2258` | `test_should_send_the_stdin_object_when_the_call_has_no_flag` | `runtime/celestia/shared/transports/cli/test_agent_command.py:116` | PASS (with D2) |
| 9.2-3 no flags + open stdin, no data → `{}` | `epics.md:2260-2261` | `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`; the inbox case | `runtime/celestia/shared/transports/cli/test_agent_command.py:140`; `runtime/celestia/apps/test_cli_app.py:454` | PASS |
| 9.2-4 the design Input row states the rule | `epics.md:2263-2264` | read-back, no test | `designs/03-ingress-api/agent-commands.md:12` | PASS |

All four named tests exist and are named as the Story record's AC-to-test table says.

**Spot-check of AC1 (`test_agent_command.py:97-113`).** The body opens a real `os.pipe()`, keeps the write end
open, wraps the read end in `SilentStream`, and calls `params_from(RECORDS_TAIL, ["records","tail","--record","diary"], source)`.
`SilentStream.read` (`:32-34`) counts and raises instead of blocking, so a read fails fast, never hangs:

```python
    def read(self, *arguments):
        self.read_calls += 1
        raise AssertionError("a call with flags must not read stdin")
```

The two assertions are `params == {"record": "diary"}` and `source.read_calls == 0`. It cannot pass falsely on
the "never reads" claim: any read raises, and the counter catches a read that is caught and swallowed. It does
not prove the flags-first branch (D3).

**Spot-check of AC3 (`apps/test_cli_app.py:454-480`).** `SilentStdin(io.StringIO)` overrides `fileno()` to a real
pipe read fd and `read()` to raise. `main(["inbox"], …, source=SilentStdin())` must answer exit `3` with
`CF207`. The `read` override makes a false pass impossible; the exit code and the code string are both asserted.

## 4. Baseline repair (independent check)

The five parity tests that were red at `003bdec` are green at head, each run by node id:

| Test | Result |
| --- | --- |
| `shared/config/test_schemas.py::…[term-set]` | PASSED |
| `shared/files/repositories/test_schemas.py::…[02-factory-records/P_INBOX_ITEM.schema.json]` | PASSED |
| `shared/files/repositories/test_schemas.py::…[02-factory-records/P_LAB_CREATED.schema.json]` | PASSED |
| `shared/files/repositories/test_schemas.py::…[06-data-modeling/factory-plan.schema.json]` | PASSED |
| `utils/test_error_codes.py::test_should_match_every_row_of_the_design_when_codes_are_listed` | PASSED |

`shared/domain/rules/test_record_catalog.py` — 1 passed. Whole-file runs: record schemas 86 passed, config
schemas 8 passed.

Byte equality, `diff -r` of each shipped folder against its design folder:

- `runtime/celestia/shared/files/repositories/schemas/02-factory-records` vs `designs/02-factory-records`:
  **0 `Files … differ` lines.** Every `Only in` entry is a design-only `.md`, `.examples.json` or `_catalog.json`.
- `runtime/celestia/shared/files/repositories/schemas/06-data-modeling` vs `designs/06-data-modeling`:
  0 differ lines.
- `runtime/celestia/shared/config/schemas/term-set.schema.json` vs `designs/06-data-modeling/term-set.schema.json`:
  `term-set identical`.

Error codes, `designs/01-project-structure/error-codes.md` vs `runtime/celestia/utils/error_codes.py`:

| Code | Design | Runtime | Match |
| --- | --- | --- | --- |
| `CF208` | `error-codes.md:25`, `refused`, `PANE_QUESTION_DENIED` | `error_codes.py:71-78` | exact |
| `CF209` | `error-codes.md:26`, `refused`, `GUARD_UNPARSEABLE` | `error_codes.py:79-86` | exact |
| `CF613` | `error-codes.md:60`, `failed`, `VIEW_FAILED` | `error_codes.py:247-254` | exact |

The message strings are split across two literals in Python; concatenated they equal the design cell character
for character.

The design edits that forced the repair are covered by an approved correct-course artifact:
`.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-12-04-epic-9-contracts.md:5` —
`Status: **approved by the User on 2026-12-04** ("Approve all five")`. The Policy rule on design edits holds.

## 5. UAT verdict

`epic-9-context.md:446` decides it: "A Story with no user-visible behaviour (9.2's stdin rule, proved by a unit
test) needs no UAT; say so in its record." The Story record says so (`spec-9-2-…md:70`, `:118`). **No UAT is
correct per that decision.**

The Story does change behaviour a person can see, so the record's reason ("No user-visible behaviour changes")
is imprecise:

1. A `celestia` call with flags no longer waits on an open silent stdin. At a shell:
   `(sleep 5) | celestia records tail --record diary` used to wait 5 s; it now answers at once.
2. A call that gives both flags and a stdin object now sends the flags. Before, it sent the stdin object
   (`test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given`, `test_agent_command.py:129`).
3. `celestia <command> --help` prints `With any flag, stdin is not read.` instead of `Stdin wins when you give
   both.` (`agent_command.py:37`).

Point 1 is the AC and is a fix to a hang, so it is the one a case would target. The leader decision stands; a
cheap CLI-level case would be possible but is not required.

## 6. Defects

| # | Severity | Finding | Location |
| --- | --- | --- | --- |
| D1 | **medium** | The Story record's gate-3 row reports `**5984 passed, 9 failed**` and explains nine failures. That was the state before `e6ad16c`; the branch head is 5993 passed, 0 failed. The record never mentions the baseline repair, so a reader concludes the branch ships red. Artifacts must hold latest state. | `spec-9-2-a-celestia-call-never-waits-on-its-own-input.md:94` (also `:99-107`) |
| D2 | **medium** | The `select`-true branch of `_input_ready` has no test. Every real stdin case in the suite is either a silent pipe (expects "not ready") or `io.StringIO` (returns `True` before `select`). Mutation D (`return False` instead of the `select` call) passes 115/115, so a regression that discards every real heredoc and redirected file is invisible. AC2's PASS rests on the `StringIO` shortcut, which bypasses the new gate. | `runtime/celestia/shared/transports/cli/agent_command.py:84`; tests at `test_agent_command.py:116` and `:97` |
| D3 | low | The named AC1 test does not isolate the flags-first branch: removing that branch (Mutation A) leaves it green, because `_input_ready` alone satisfies it. The branch is covered only by the both-given test. No AC is unmet; the record's Implementation Note "Any word means `_flag_params`" is not what that test proves. | `runtime/celestia/shared/transports/cli/agent_command.py:51-54`; `test_agent_command.py:97` |
| D4 | low | "No user-visible behaviour changes" is imprecise. Three behaviours a person sees change (§5). The no-UAT decision itself is correct. | `spec-9-2-…md:70`, `:118`; `report-build-9-2.md:106` |
| D5 | low | The build report's Gates table still shows `5984 passed, 9 failed` with no pointer, and says the design edits "were left alone and not staged" — they are now committed in `e620bc5`. The later Baseline repair section contradicts it. | `report-build-9-2.md:75`, `:92-95` vs `:120-139` |
| D6 | low | The AC-to-test table gives test paths without the `runtime/celestia/` prefix. Correct once resolved; costs a lookup. | `spec-9-2-…md:43-45` |

No high finding. No product code, design, Story record or test was edited by this round.

## 7. Not verified

- Real Claude Code open-socket behaviour: no `claude` process was driven. The claim rests on the pipe model.
- The `read()` half-object block, which the Story record already lists as not proven
  (`spec-9-2-…md:120-122`), stays unproven.
- `celestia` end to end against a live runner: `apps/test_cli_app.py` uses `running_runner()`, a fake.
