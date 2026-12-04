# Verify report — Story 9.2, round 2

Verifier session `verifier-9-2`, independent of the builder.

Object: branch `fix/9-2-stdin-no-wait`, head `1fbab22`, base `003bdec`.
Round-1 fix `216c66d`; `6445dd5` design amendment (T10); `fb10afa` UAT case (T11); `1fbab22` evidence.

Exported copy for mutation work: `/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-2-r2`
(`git worktree add --detach 1fbab22`). The builder's tree was never mutated. The copy is removed at the end.

**Verdict: PASS.** All eight triage rows are fixed. AC 1-4 pass, including AC1's time bound. No high
defect. Two medium findings, both about missing regression protection, not about wrong behaviour: the
1 MiB cap and the regular-file branch have no test.

## 1. Gates at `1fbab22`

| # | Command | Count |
| --- | --- | --- |
| 1 | `ruff format --check` | `1136 files already formatted`, 0 would reformat |
| 2 | `ruff check` | `All checks passed!`, 0 findings |
| 3 | `pytest` | **6000 passed, 0 failed** in 385.57 s |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail**, 0 skipped |

6000/0 confirmed, as the round-1 fix predicted. Targeted suites: `test_agent_command.py` 57,
`apps/test_cli_app.py` 64 (121 together, matched by the mutation runs below).

## 2. Triage rows

| Id | Verdict | Evidence |
| --- | --- | --- |
| T1 | **fixed** | `agent_command.py:76-96` `_stdin_text`: `isatty` → `None`; no descriptor (`AttributeError`, `io.UnsupportedOperation`) → `read()`; `OSError`/`ValueError` → `None`; `S_ISREG` → `read()`; else `_drained_text`. `:99-117` drains with `os.read` only after `select.select([descriptor], [], [], 0)` at `:105-106` returns a ready list, so a pipe or socket never calls `read()`. A half object decodes to text that fails `json.loads`, which raises `InputError("The <name> input is not JSON")` — no wait. |
| T2 | **fixed** | `test_agent_command.py:38-52` `_call_within_two_seconds` starts a `threading.Thread(daemon=True)`, `join(2)`, then `assert not worker.is_alive(), "the call did not answer within 2 seconds"`, and returns the outcome. Both callers assert the outcome: `:245-262` (flags, `{"record": "diary"}`, `read_calls == 0`) and `:265-279` (`isinstance(outcome.get("error"), InputError)`). Not a bare call. |
| T3 | **fixed** | A real temp file: `:199-209` writes `input.json` under `tmp_path` and parses it. A real pipe: `:212-223` writes `{"record": "diary"}`, closes the write end, parses. The `StringIO` cases stay at `:134`, `:146`, `:176`. |
| T4 | **fixed** | `display_names.py:40-42` `_name_of` returns `name["name"]` for a `Mapping`, the value otherwise; `:35` calls it. Test `test_display_names.py:102-112` builds `TermSet(..., {"po": {"name": "Nahida", "pronouns": "she/her"}})` and asserts `{"Nahida": "po"}`. |
| T5 | **fixed** | No `stdin wins` under `skills/`, `installer/`, `runtime/` or `bmad-custom/` (grep exit 1). All seven `skills/factory-*/SKILL.md` now read "any flag means stdin is not read; with no flag, stdin is read only when it is ready". |
| T6 | **fixed** | `spec-9-2-…md:100-105` holds 1136 / All checks passed / **6000 passed, 0 failed** / 36 pass, names `e620bc5` and `e6ad16c` as the baseline repair, and states AC4 as "read back, not edited by this Story". The UAT sentence names the two visible changes. |
| T7 | **fixed** | A closed stream raises `ValueError` from `isatty()`; `agent_command.py:89-90` catches it and returns `None`, so the call answers `{}`, not `CF999`. Test `:187-196` closes a `StringIO` and asserts `None`. |
| T9 | **recorded** | `spec-9-2-…md:66-67` and `:124-126` record `celestia cmd -- <<JSON` as refused and the `TextIOWrapper` buffer as non-existent, both accepted. |
| T11 | **fixed** | `tests/uat/testcases/TC-2.1-03-…md:3-10, 23, 37-39, 51, 61-73` and `tests/uat/test-plan.md:371` state the CAP-2 rule (§5). |

T8 stays open by decision: `epics.md:883` still reads "stdin wins when both are given". That needs the
User's approval through `bmad-correct-course`; the product follows the design.

## 3. Mutations (exported copy)

### Mutation 1 — make the drain block (remove the `select` guard, `agent_command.py:105-106`)

```text
runtime/celestia/shared/transports/cli/test_agent_command.py:51: AssertionError
E       AssertionError: the call did not answer within 2 seconds
E       assert not True
E        +  where True = is_alive()
FAILED ...::test_should_refuse_within_two_seconds_when_an_open_socket_holds_half_an_object
1 failed in 2.03s
```

**Red in 2.03 s.** T1 and T2 hold: a blocking drain on a half-object pipe is caught by the bounded test.

### Mutation 2 — remove the 1 MiB cap (`while total < STDIN_LIMIT` → `while True`)

```text
121 passed in 1.99s
```

**Green.** No test proves the cap. The suite cannot see the cap removed.

### Mutation 3 — remove the regular-file branch (`S_ISREG` → always drain)

```text
57 passed in 19.89s
```

**Green.** The drain reads a regular file correctly, so the `S_ISREG` branch is unproven but harmless.

### Behaviour probe (not a mutation), on the unmodified copy

A daemon writer sends 3,145,742 bytes into a pipe and keeps it open; `object_on_stdin` returns at once:

```text
InputError: The records tail input is not JSON
payload=3145742 bytes elapsed=0.000s
```

The drain is bounded and does not wait, as T1 requires.

## 4. Acceptance criteria at `1fbab22`

| AC | Contract | Test | `file:line` | Result |
| --- | --- | --- | --- | --- |
| 9.2-1 flags + open silent stdin answers within the runner answer timeout, never reads | `epics.md:2254-2255` | `test_should_answer_within_two_seconds_when_a_call_has_flags_and_an_open_silent_socket`; `test_should_answer_with_cf207_when_inbox_gets_an_open_silent_stdin`; `test_should_refuse_within_two_seconds_when_an_open_socket_holds_half_an_object` | `test_agent_command.py:245`, `:265`; `apps/test_cli_app.py:454` | PASS |
| 9.2-2 no flags + heredoc object is the input | `epics.md:2257-2258` | `test_should_send_the_stdin_object_when_the_call_has_no_flag`; `…when_stdin_is_a_regular_file`; `…when_a_pipe_carries_it_and_closes` | `test_agent_command.py:134`, `:199`, `:212` | PASS |
| 9.2-3 no flags + open stdin, no data → `{}` | `epics.md:2260-2261` | `test_should_return_no_object_when_stdin_is_open_and_holds_no_data`; the inbox case | `test_agent_command.py:158`; `apps/test_cli_app.py:454` | PASS |
| 9.2-4 the design Input row states the rule | `epics.md:2263-2264` | read-back | `designs/03-ingress-api/agent-commands.md:12` | PASS |

**AC1's time bound.** `timings.py:74` sets `RUNNER_ANSWER_TIMEOUT = timedelta(seconds=30)`. The test
bounds the call at 2 s, ten times tighter than the AC allows, and the thread bound is the pass condition
(`:51`), not a side effect. Mutation 1 shows the bound can fail.

**AC4 read-back.** `git diff 003bdec 1fbab22 -- …/designs/03-ingress-api/agent-commands.md` is empty: the
Input row is byte-identical to the base, so the Story read it and did not edit it. Row 12 holds the rule.

## 5. T11 re-check

`tests/uat/testcases/TC-2.1-03-input-and-holdout-refusals.md`:
- `:3-7` states "With any flag, stdin is not read; with no flag, stdin is read only when input is ready at
  once", citing `agent-commands.md:12` and CAP-2.
- `:9-10` `Status: NOT RUN since the CAP-2 rule change`, naming the old PASS run and the old rule.
- `:23` title says "a stdin object ignored under flags".
- `:37-39` keeps the pipe and the flags, evidence file `tc-2103-stdin-ignored.json`.
- `:51` asserts `{"status": "ok", "code": "CF000"`, no `CF101`, `exit=0`.
- `:61-73` keeps the 2026-11-01 table labelled as the old rule, with one sentence on the new answer.

`tests/uat/test-plan.md:371`: "Input is refused with `CF101` naming the field, a stdin object is ignored
under flags, and a holdout ref is refused with `CF103` | Critical | NOT RUN". `:696-699` records that the
case now needs a runner carrying `agent.records.tail`.

## 6. Findings

| # | Severity | Finding | Location |
| --- | --- | --- | --- |
| F1 | **medium** | The 1 MiB cap has no test. T1's required fix names the cap, and removing it (`while True`) leaves 121/121 green. The behaviour is correct today — the probe returns at once — so the gap is regression protection: a later change can drop the bound unnoticed. | `agent_command.py:21`, `:103` |
| F2 | low | The regular-file branch is not isolated: removing `S_ISREG` leaves 57/57 green, because the drain reads a regular file correctly. Harmless, but the branch exists only to lift the cap for a file larger than 1 MiB, and nothing proves that. | `agent_command.py:91-95` |
| F3 | low | T7's test closes a `StringIO`, not a `TextIOWrapper`. The same `except OSError, ValueError` covers both, and the code is right; the closed-file object itself is not exercised. | `agent_command.py:89-90`; `test_agent_command.py:187` |
| F4 | low | `display_name_index` was fixed for the `{name, pronouns}` form, but `TermSet.display_name` still returns the mapping itself (`self.names[fixed_id]`), and `TermSet.names` is annotated `Mapping[str, str]`. No shipped term-set uses the object form, so no live failure; the annotation and the sibling function are now inconsistent with the schema the sync accepts. | `entities/config.py:101`, `:108-109` |
| F5 | — | `epics.md:883` still states "stdin wins when both are given". T8 stays open: it needs the User's approval through `bmad-correct-course`. Not a code defect. | `epics.md:883` |

No high finding. This round edited no product code, design, Story record, test or UAT case.

## 7. Not verified

- Real Claude Code open-socket behaviour: no `claude` process was driven. The pipe and the half-object
  pipe model the socket; they are not the socket.
- `celestia` end to end against a live runner: `apps/test_cli_app.py` uses `running_runner()`, a fake.
- TC-2.1-03 was not run; it is `NOT RUN` in the plan by design.
