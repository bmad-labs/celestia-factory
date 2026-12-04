# Review — Story 9.2, round 3, lens Verification Gap Finder

Session `review-verification-gap-finder-r3-s9-2`. Base `003bdec`, reviewed head `a89bd8f`.
Round-2 rows: `.ai-aftifacts/implementation-artifacts/triage-9-2-r2.md`. No file edited.

Method: read every changed test and the shipped helper; ran the full suite and the four gates at
`a89bd8f`; mutated `STDIN_FIRST_BYTE_WAIT`, `STDIN_QUIET_WAIT`, `STDIN_TOTAL_WAIT` and `STDIN_LIMIT`
in a detached worktree or by patching the imported constant, then re-ran the covering tests. Timing
probes used the shipped module from `runtime/` with only one constant changed.

## Gate and record check

| Item | Claim in `spec-9-2-…md:113-124` | Measured at `a89bd8f` | Result |
| --- | --- | --- | --- |
| `pytest` | 6019 passed, 0 failed | `6019 passed, 6 warnings in 413.32s` | matches |
| `ruff format --check` | 1136 files already formatted | `1136 files already formatted` | matches |
| `ruff check` | All checks passed | `All checks passed!` | matches |
| `node --test` | 36 pass, 0 fail | 36 pass, 0 fail, 0 skipped | matches |
| Targeted suites | 65 + 64 + 6 + 30 + 38 + 7 = 210 | 65 + 64 + 6 + 30 + 38 + 7 = 210 | matches |

## Answers to the eight checks

| # | Check | Answer |
| --- | --- | --- |
| 1 | Late-writer test with `STDIN_FIRST_BYTE_WAIT = 0` | **Fails, deterministically.** 50/50 runs returned `{}` (`other:{}`) with the first-byte wait set to 0; the writer sleeps 50 ms, so a fast scheduler cannot supply a byte before the single zero-timeout poll. No gap. |
| 2 | Multi-chunk test with the quiet window removed | **Does not fail reliably.** `STDIN_QUIET_WAIT = 0.0`: 47/50 green at 100 KiB and 7/30 green at 500 KiB. See F1. |
| 3 | Cap tests with the cap removed or at 2 MiB | **Removal is caught** (measured: 1 failed, `test_should_refuse_a_pipe_input_larger_than_the_stdin_limit`). **2 MiB is not caught** (measured: 3 passed), because every payload derives from the constant. See F3. |
| 4 | Flags no-touch test with an `os.read`-and-discard | **Caught.** `FlagStream` raises on `isatty`, `fileno` and `read` (`test_agent_command.py:41-54`), so a drain cannot get a descriptor; `test_should_leave_the_pipe_unread_when_the_call_has_flags:209-227` reads the object back and sees it still in the pipe. No gap. |
| 5 | `display_names` readers that bypass `TermSet.display_names` | **Caught for each reader.** Object-form test per reader: `config.py:118-137` / `test_config.py:101`; `display_names.py:35` / `test_display_names.py:102`; `set_hold_usecase.py:68` / `test_set_hold_usecase.py:66`; `execute_request_usecase.py:1608` / `test_execute_request_usecase.py:2470`. A raw-dict bypass either fails the hold assertion or breaks `lab_name_key` (`lab_slot.py:56,64`) so CF407 never fires. No gap. |
| 6 | `CF608` test proves the load refusal | **Yes.** `test_load_config.py:443-457` uses `AcceptingValidator` (schema bypassed) and asserts the exact message `term-sets/teyvat.toml:names.po: the display name must be a string` and `ErrorCode.CONFIG_INVALID`; a generic failure fails `pytest.raises(ConfigError)`. The literal `CF608` is pinned by `test_error_codes.py:24-35` against `error-codes.md`. No gap. |
| 7 | Record `## Verification` matches `a89bd8f` | **Yes.** Counts, gates and targeted totals above all match. No stale count, no unsupported gate claim. |
| 8 | R8 recorded with an owner | **Yes.** `spec-9-2-…md:8-10` `deferred: owner: '9.9'`; `report-build-9-2.md:201`; the owning AC is `epics.md:2441-2442` (Story 9.9, queued draft clears). No gap. |

## Findings

### F1 — The multi-chunk test stays green when the quiet window is removed (medium)

- **Changed surface:** `runtime/celestia/shared/transports/cli/agent_command.py:141`
  `        wait = STDIN_QUIET_WAIT` — the quiet window that lets a chunked writer refill the pipe.
- **Impacted site:** `runtime/celestia/shared/transports/cli/test_agent_command.py:320-332`
  `test_should_parse_the_object_when_the_pipe_carries_more_than_one_pipe_buffer`, whose only chunk
  boundary is the pipe buffer itself (`payload = json.dumps({"record": "diary", "agent_id": "x" * (100 * 1024)})`,
  `:322`).
- **Existing test evidence:** the test writes 100 KiB through a pipe whose reader drains 64 KiB per
  read. Between two reads the writer must be rescheduled by the kernel; the test does nothing to force
  a gap, so a fast scheduler fills the pipe before the next poll.
- **Missing verification:** a read that returns before the writer has a next chunk ready, i.e. the
  branch the quiet window exists for. No test writes a chunk, pauses, then writes the rest.
- **Demonstration:** with `agent_command.STDIN_QUIET_WAIT = 0.0` the shipped test passes **47/50**
  (3 red), so removal of the R2 fix ships green most runs. 500 KiB: 23/30 red, still not reliable.
  With a forced 30 ms pause between halves: **20/20 red**. Shipped value: 20/20 green.
- **Consequence:** a drain that truncates at the first empty poll (the R2 defect) is not pinned; a CI
  run can show green while the fix is gone, and a production reader truncates every object larger
  than one pipe buffer.
- **Smallest closing test:** in the same test, write `payload[:len(payload) // 2]`, `flush`, sleep
  0.03 s, write the rest; keep the two assertions at `:331-332`. Measured 20/20 red with the quiet
  window at 0 and 20/20 green as shipped.

### F2 — `STDIN_TOTAL_WAIT` has no test; the only bound on a slow writer is unproven (medium)

- **Changed surface:** `runtime/celestia/shared/transports/cli/agent_command.py:119`
  `    deadline = time.monotonic() + STDIN_TOTAL_WAIT`, with the constant at `:32`
  `STDIN_TOTAL_WAIT = 5.0`.
- **Impacted site:** every no-flag call whose stdin writer never stops and never goes quiet:
  `object_on_stdin` → `_drained_text` (`agent_command.py:107,110-147`). This is AC 9.2-1's contract
  (answer inside `RUNNER_ANSWER_TIMEOUT`, `timings.py:74`).
- **Existing test evidence:** `git grep STDIN_TOTAL_WAIT -- runtime` finds the module only; none of the
  31 tests in `test_agent_command.py` (read in full) writes a slow stream. The half-object tests stop on
  the quiet window (`:413-429`, `:451-465`), the chunk tests stop on EOF (`:320-360`), so nothing reaches
  the deadline branch.
- **Missing verification:** an assertion that a writer which keeps bytes arriving under the quiet
  window still ends the drain at the total bound.
- **Demonstration:** an endless writer sending 1 byte every 20 ms (under the 0.1 s quiet window):
  shipped code returns `InputError: … not JSON` in **5.01 s**; with `STDIN_TOTAL_WAIT = 3600.0` the call
  is **still running after 2.5 s** and would never end. Removing or raising the bound over 30 s —
  a plausible retune — leaves the suite green.
- **Consequence:** the guard that keeps a slow or stuck writer under the runner answer timeout can be
  lost without a red test, reintroducing the freeze this Story fixes.
- **Smallest closing test:** a daemon writer that writes one byte every 20 ms and never closes;
  `monkeypatch.setattr(agent_command, "STDIN_TOTAL_WAIT", 0.3)` and reuse
  `test_agent_command.py:89-103` `_call_within_two_seconds`, asserting the `InputError`. Cost well
  under 1 s. Optionally assert `STDIN_TOTAL_WAIT < RUNNER_ANSWER_TIMEOUT.total_seconds()` to pin the
  shipped value against the contract.

### F3 — No test pins the 1 MiB cap value (low)

- **Changed surface:** `runtime/celestia/shared/transports/cli/agent_command.py:22`
  `STDIN_LIMIT = 1024 * 1024`, refused at `:142-143`
  `    if total > STDIN_LIMIT: / raise InputError(f"The {name} input is larger than the stdin limit of {STDIN_LIMIT} bytes")`.
- **Impacted site:** the three cap tests, `test_agent_command.py:335-381`; all payloads come from
  `_padded_object(STDIN_LIMIT ± 1)` with the imported constant.
- **Existing test evidence:** I ran the three tests in a detached worktree at `a89bd8f` with
  `STDIN_LIMIT = 2 * 1024 * 1024`: **3 passed**. Deleting the refusal block: **1 failed** (the `+1`
  test). So "a cap exists" is verified; the value is not.
- **Missing verification:** one payload of a literal size that is over 1 MiB and under 2 MiB, asserting
  the refusal names `1048576`.
- **Demonstration:** raising the cap to 2 MiB keeps all three cap tests green, while
  `spec-9-2-…md:69` and `:119` and the commit message state 1 MiB. A silent change of the documented
  limit ships unverified.
- **Consequence:** the Story record and the code can disagree on the cap and no test notices.
- **Smallest closing test:** `payload = _padded_object(2 * 1024 * 1024 - 1)` fed through a pipe;
  expect `InputError` with `… larger than the stdin limit of 1048576 bytes`. This fails at 2 MiB (it
  parses) and at 512 KiB (wrong number in the message).

## Other findings

- `spec-9-2-a-celestia-call-never-waits-on-its-own-input.md:149-152` still holds the
  `## Review Triage Log` header and an empty table after three review rounds; the round-2 row results
  live only in `report-build-9-2.md:187-201`. R9 asked for the record to be updated, and the log was
  not.
