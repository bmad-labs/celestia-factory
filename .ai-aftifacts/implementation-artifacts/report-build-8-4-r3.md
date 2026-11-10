# Build report — Story 8.4, fix round 2

Branch `story/8.4-stop-progress`. Base `d536777`; one new commit `ac9e197`
`fix(control): keep a stop's progress safe from a closed stream and a slow poll`. Nothing merged, nothing
pushed, nothing amended. `epics.md` stays the leader's uncommitted edit (BH12: not mine to commit).

Triage: `.ai-aftifacts/implementation-artifacts/triage-8-4-r2.md`. S1 to S3 and T1 to T7 are done; the
four cheap lows are done. Nothing left open except the two rows the triage exempts.

## S1 — the progress line never changes the outcome or the exit code

One writer for every line, in `runtime/celestia/shared/transports/cli/runner_commands.py:178-201`:

```python
def write_line(stream: TextIO | None, line: str) -> None:
    if stream is None:
        return
    try:
        stream.write(f"{line}\n")
        stream.flush()
    except (OSError, ValueError):
        _replace_stream(stream)
```

- `None` is the stream a `2>&-` exec leaves behind, so nothing leaks to stdout (EC1).
- `(OSError, ValueError)` covers EPIPE and a stream object already closed (EC2).
- `_replace_stream` (`:194-201`) rebinds `sys.stdout`/`sys.stderr` to `/dev/null` on error, so CPython's
  shutdown flush has a working fd. That is the exit-120 fix (BH1).
- `_report_progress` (`:203`) and the CLI's final answer (`runtime/celestia/apps/cli_app.py:399`) both go
  through it, so `celestia stop 2>&1 | head -1` keeps the response's exit code (EC5).

## S2 — the 5 s promise survives a slow poll

- `runtime/celestia/shared/domain/constants/timings.py:93` adds `STOP_POLL_ANSWER_TIMEOUT =
  HOOK_ANSWER_TIMEOUT` (2 s), and `cli_app.py:196` gives the wait its own client:
  `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)`. `control.stop` keeps
  the default client.
- `runner_commands.py:294`: `due = printed_at + line_seconds - (watch.poll + cost)`, where `cost` is the
  measured duration of the last `control.status` plus its record read. The look-ahead now covers the next
  sleep *and* the next call, so a 3 s iteration prints at 3 s and then every 4 s instead of 7 s.
- The sleep is clamped by the due time and the deadline (`:314`), so a large `poll` cannot oversleep
  either (EC6).

## S3 — "the runner is gone" needs connection evidence

`runner_commands.py:261-314`:

- `_status` (`:253`) answers `Response | None`; an exception is a failed call, not a verdict.
- A failed call consults `runner.is_running()`. Only a socket that refuses a connection returns
  `(None, names, True)` — the gone path, which still boots the job out.
- A timeout or a non-OK answer while the socket listens keeps waiting and prints
  `The runner is taking longer than usual. …` from `_stall_line` (`:336`), and `names` is not re-read, so
  the last known count stands (EC3, EC4).

## Cheap lows

| id | Fix |
| --- | --- |
| BH7 | `_saving_phrase` (`:316`) prints `No Agent is saving now; waiting for the runner to finish`, so a saved-but-unfinished step no longer reads as "nothing is saving" |
| BH8 | `_limit_message` (`:341`) prints `Still saving: unknown (the stop record did not read).` when `names is None` |
| BH9 | The `STOP_PROGRESS_SECONDS` comment (`timings.py:85-89`) now states the look-ahead and why the printed gap is about 4 s |
| EC7 | `StopWatch.__post_init__` (`:165`) refuses `not 0 < poll < line_seconds` and `poll >= limit`; the sleep is also clamped to the deadline |

## Test rows

| id | Fix |
| --- | --- |
| T1 | `tests/e2e/test_factory_lifecycle.py:130` runs the real CLI in a shell, twice: `stop --json 2>&1 \| head -1` and `stop --json 2>&-`, with `pipefail`. Each must exit 0, end every session and boot the job out; the closed-descriptor shape must still print one JSON object. `tests/e2e/factory_scratch.py:321` `cli_in_shell` runs the shell line with the CLI's own environment |
| T2 | `TC-8.4-01` now reads `tc-8401-stop-record-saved.json`, requires `final_save_at` on `po` and `architect`, and requires the drop line to land under 180 s from the headline (`drop-inside-180`); the drop can no longer be the 180 s kill |
| T3 | `TC-8.4-03` compares `grep -c` output with an expected `0:0`, keeps the `grep=1` status, and prints `PROGRESS-PROBE-ERROR` when an evidence file is missing, so a missing file cannot read as a pass |
| T4 | The cadence case asserts the window `4.0 <= gap <= 5.0` on fractional stamps and the exact number of gaps; `stamps[0] < 1.0` and `len(lines) >= 4` are gone |
| T5 | `test_cli_app.py:1124` asserts `--json` prints exactly one line and no `Waited` on stdout; `:1085` asserts the plain answer is exactly `Stopped.\n` with no `Waited` |
| T6 | `test_cli_app.py:1147` writes `{not a stop` into `registry/stop.json`, runs the real `main(["stop"])`, and requires `Reading the shutdown state` with no `No Agent is saving now` claim |
| T7 | `FakeClock` and `StopClock` start at `1000.0`; the exact-lines case asserts `(1000.0, headline)` and `(1002.0, "… Waited 2 s.")`, so `int(now)` cannot pass |

## Mutations — each new test fails when its behaviour is removed

Each mutation was applied to the repo with the edit tool, the owning test was run, and the file was
restored. The tree is back at `ac9e197`.

| New test | Mutation | Result |
| --- | --- | --- |
| `test_should_keep_the_cadence_when_one_poll_takes_three_seconds` (S2) | `runner_commands.py:294`: `printed_at + line_seconds - (watch.poll + cost)` → `… - watch.poll` | 1 failed — `assert all(gap <= 5.0 …)` False |
| `test_should_keep_waiting_and_say_the_runner_is_slow_when_one_status_times_out` (S3) | `:300-301`: a failed call returns gone (`return None, names, True`) whatever `is_running` says | 2 failed — `CF601` and exit 1 instead of `Stopped.` |
| `test_should_keep_the_last_count_when_the_runner_answers_an_error` (S3) | `:300`: `if not healthy: names = ()` before the stall line | 1 failed — the stall line read `No Agent is saving now` |
| `test_should_finish_the_stop_and_exit_zero_when_the_progress_stream_is_closed` (S1, T1) | `_replace_stream` → `return None` (the write stays suppressed) | 1 failed — `returncode 120`, stdout held the headline |
| same (S1, second half) | `write_line` body → `print(line, file=sys.stderr)` on the `sys.stderr is None` path | 1 failed — the closed-stderr shape lost its JSON answer and the next `start` was refused |
| `test_should_read_the_shutdown_state_without_claiming_no_agent_saves…` (T6) | `cli_app.py:219`: `else None` → `else ()` | 1 failed |
| `test_should_print_only_the_response_object_when_a_stop_progresses_with_json` (T5) | `_report_progress` → `write_line(sys.stdout, line)` | 1 failed — stdout was not JSON |
| `test_should_name_no_agent_when_the_stop_record_is_unknown_at_the_limit` (BH8) | `_limit_message`: drop the `names is None` branch | 1 failed — the message lost the unknown clause |
| `test_should_refuse_a_poll_that_cannot_keep_the_cadence…` (EC7) | `StopWatch.__post_init__` body → `return None` | 3 failed (one per parametrized case) |
| `test_should_count_one_agent_fewer_when_a_final_save_arrives` (T7) | `:306`: `int(now - started)` → `int(now)` | 1 failed — printed `Waited 1002 s.` |

## Gates

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5858 passed in 370.05s (0:06:10)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

5858 is `5848 + 10`: the 3 s cadence case, the timeout case, the non-OK count case, the unknown-limit
case, three `StopWatch` validation cases, the e2e closed-stream case, the `--json` case and the unreadable
record case. The e2e stop case also gained a second stderr assertion earlier and is unchanged here.

## Not fixed

| id | Reason |
| --- | --- |
| BH12 | `epics.md` shows as modified because it is the leader's AC 1 rewording; it lands with the Story's merge commit, not in this diff. The file was read, never edited |
| L3, L4 | Accepted in round 1 and exempted by this triage: the TERM-after-timeout count and `time.monotonic` across sleep are unchanged |
