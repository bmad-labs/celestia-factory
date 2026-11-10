# Blind Hunter review — Story 8.4, round 3 (`a41289c..ac9e197`)

Lens: Blind Hunter. Read the code at `ac9e197` on `story/8.4-stop-progress`. No edit was made. No VM
run. The lens is **not clean**.

What I ran on the host:

- `uv run --no-project --with ruff==0.17.3 ruff format --check` → `1 file already formatted`
- `uv run --no-project --with ruff==0.17.3 ruff check` → `All checks passed!`
- `pytest runtime/celestia/shared/transports/cli/test_runner_commands.py
  runtime/celestia/apps/test_cli_app.py runtime/celestia/shared/domain/entities/test_shutdown.py` →
  `105 passed`
- `pytest tests/e2e/test_factory_lifecycle.py -k stop` → `2 passed in 85.67s`. These are real CLI
  processes in both closed-stream shapes, so S1 is proved at the process level, not from a returned
  object.
- Probe of the real `_wait_until_stopped` with a scripted clock, one 2 s call among cheap ones (table
  under finding 1).

Count: **1 high, 3 medium, 0 low.**

## What the structural fixes got right — not repeated

- **S1, the guarded writer.** `celestia stop --json 2>&1 | head -1` and `celestia stop --json 2>&-`
  both exit 0, end every session and boot the job out (`tests/e2e/test_factory_lifecycle.py:130-158`).
  With fd 2 closed Python sets `sys.stderr` to `None`, so `write_line(None, …)` returns; the pipe
  shape rebinds both globals before interpreter shutdown. Verified here, not read from a report.
- **S2, the poll bound.** `cli_app.py:192` gives the wait its own 2 s client; `control.status` is a
  read-only method (`control_module.py:33`), so it does not queue behind a timer entry.
- **S3, unknown is not empty.** `_saving` returns `None` for a missing or unreadable record
  (`cli_app.py:223-232`), `_saving_phrase` says "Reading the shutdown state", and `_limit_message`
  says "Still saving: unknown". Probed with `[]`, `null`, `{"sessions": "x"}` and a bad entry: all
  return `None`, none raise.

## Findings

| # | Sev | Location | Quoted code | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `runtime/celestia/shared/transports/cli/runner_commands.py:294` | `due = printed_at + watch.line_seconds - (watch.poll + cost)` | The print happens after the **next** call, so the gap is `line_seconds - poll - cost_of_this_call + cost_of_the_next`. When a cheap poll is followed by one that costs the 2 s bound — the slow-runner case this Story exists for — the gap is 5.998 s, past AC 1's "at least every 5 s". Probe on the real function with `StopWatch(limit=120 s, poll=1.0)`: 2 ms every call → gaps `[4.0 × 8]`; one 2 s call at status call 5 → `5.998`; at calls 9 and 14 → `5.006`; 2 s every call → `2.0`. `test_runner_commands.py:428` gives **every** call 3 s, so `cost_this == cost_next` and the case cannot fail (false pass), and the `timings.py:85-88` comment ("stays under 5 s even when an answer takes a second or two") states a guarantee the arithmetic does not hold. Budget the bound, not the measured cost: `due = printed_at + line_seconds - poll - STOP_POLL_ANSWER_TIMEOUT.total_seconds()`; add one case with a single 2 s call among cheap ones; move `test_runner_commands.py:422-423` (`len(gaps) == 4`, `4.0 <= gap`) with it. |
| 2 | medium | `runtime/celestia/shared/transports/cli/runner_commands.py:236-243`, `:351` | `return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _unreachable_message())` | The gone path boots the job out and tells the User "Its launchd job was unloaded; run `celestia start` again", but `registry/stop.json` still holds `stopping: true`, and `StartFactoryUseCase` refuses `CF602` ("A stop or restart is still running…") for exactly that (`start_factory_usecase.py:114-120`, no clear on that branch). The only writer that clears a stop is `advance_stop_usecase.py:182`, which needs the runner that is gone, so the User is stuck until they delete the file by hand. Clear the record on this bootout (the CLI has just decided no save is left), or let `start` clear a `stopping` record whose socket refuses a connection. |
| 3 | medium | `runtime/celestia/shared/transports/cli/runner_commands.py:295` | `if not healthy and not runner.is_running():` | One refused connection is enough to declare the runner gone, but the job is written with `KeepAlive: True` (`macos_launchd_api.py:44`), so a crashed runner is restarted within a second or two and its socket refuses during that gap. A poll that lands in the gap boots out the job launchd was restarting, which also removes the only process that could finish the stale stop (finding 2). `is_running` also reports gone for a **connect timeout** (`runner_rpc_api.py:32-35` catches `OSError`, `TimeoutError` included), which is not a refusal. Require two consecutive connection failures at least one restart window apart (or a successful `launchctl print` before deciding), and treat only a refused or missing socket as gone. |
| 4 | medium | `runtime/celestia/shared/transports/cli/runner_commands.py:230` | `started = call_runner(runner, "control.stop", {})` | Nothing is printed between the command and the headline, and the headline waits for `control.stop` (`:298`), which is not a read-only method (`control_module.py:33`), so it queues on the runner's one worker thread behind a `tick` or `loop` entry (`runner_app.py:420`, `rpc_server.py:143-145`; a git or GitHub call can hold it for tens of seconds). NFR-7 says no command leaves the User without a progress line for more than 5 s while it waits; here the User sees an empty screen before the first line. Print the stop headline from the domain constant before `control.stop`, and let the returned summary carry only the health clause. |

## Not counted

- `.ai-aftifacts/planning-artifacts/epics.md` shows ` M` again; that is the leader's AC rewording and
  lands with the merge (round-2 finding 12, triage row BH12).
- `_replace_stream` opens `/dev/null` and does not close it, and does nothing when the failing stream
  is not a module global. One descriptor per broken stream per process, no visible effect; not worth a
  change today.
- The extra zero-length `sleep` after every printed line (`:313`, `due - now` is already past) costs one
  more `control.status` and one more `stop.json` read per line. Finding 1's fix removes it; not its own
  defect.
