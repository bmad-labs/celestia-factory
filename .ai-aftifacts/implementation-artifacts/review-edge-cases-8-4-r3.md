# Edge Cases Hunter review — Story 8.4, round 3 (final), `a41289c..ac9e197`

Lens: **Edge Cases Hunter**, round 3. Target: `git diff a41289c..ac9e197` on `story/8.4-stop-progress`,
head `ac9e197`. Scope: only the corners the round-2 fixes created. Source read at `ac9e197`:
`shared/transports/cli/runner_commands.py`, `apps/cli_app.py`, `shared/domain/entities/shutdown.py`,
`shared/domain/constants/timings.py`, `shared/files/repositories/json_stop_repository.py`,
`shared/api/impl/runner_rpc_api.py`, `shared/api/impl/macos_launchd_api.py`,
`modules/control/usecases/stop_factory_usecase.py`, `modules/control/usecases/get_status_usecase.py`,
`tests/e2e/test_factory_lifecycle.py`, the UAT cases, and the new unit cases.

Round-1 (`review-edge-cases-8-4.md`) and round-2 (`review-edge-cases-8-4-r2.md`) findings and the
triage rows (`triage-8-4-r2.md`) are not repeated.

Count: **0 high, 2 medium, 2 low.**

| # | Sev | Location | Quoted code | Corner the fix created | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | medium | `runtime/celestia/shared/transports/cli/runner_commands.py:283` | `names: tuple[str, ...] | None = ()` | The new stall line reads `names`, which starts at `()`. `()` is the record's "read, nothing saving", so a runner that never answers inside the 2 s bound is reported as **no Agent saving**. Measured with a listener that answers every `control.status` at the 2 s bound and three Agents saving: `0 s Stopping.`, then `4 s`, `8 s`, `12 s` all `The runner is taking longer than usual. No Agent is saving now; waiting for the runner to finish.` The same value reaches `_limit_message(watch.limit, names)` (`:245`), so the timeout answer is `The Factory is still stopping after 12 s. The launchd job stays loaded; …` with no `Still saving:` clause — AC 3 (`epics.md:2123`) names them, and the hung runner is the exact case FR-43 exists for. `_saving_phrase`'s own docstring (`:317`) says `None` is "the record did not read", so the initial value contradicts the type it feeds. | `names: tuple[str, ...] | None = None`, so the first line reads `Reading the shutdown state` and the limit says `Still saving: unknown (the stop record did not read).` |
| 2 | medium | `runtime/celestia/shared/transports/cli/runner_commands.py:295-296` | `if not healthy and not runner.is_running():` / `return None, names, True` | One instantaneous refused connect is the whole proof the runner is gone, and `stop` then boots the job out (`:239-243`). A launchd `KeepAlive` restart mid-stop leaves the socket file and refuses for the 1-2 s the new process needs to bind. Measured with a runner that refuses at t=3 s to t=6 s and answers `stopped` at 6 s: `CF601`, `launchd.bootout` at **3.0 s**, message `The runner stopped answering before the stop finished. Its launchd job was unloaded; run celestia start again` — the saves in flight are killed and the record that would have answered `stopped` is discarded. The same shape covers round-2 finding 4: a peer's `celestia stop` unloads the job, and this stop's next status refuses. Round-2's fix note asked for "a few polls apart"; the code has none. | Require two consecutive refused polls (or one refused after 2 s) before answering gone, and read `registry/stop.json` first: `finished_at` set, or `stopping` false, means answer the stopped summary with exit 0. |
| 3 | low | `runtime/celestia/shared/transports/cli/runner_commands.py:239-243` | `try: launchd.bootout(label) except FactoryError as error: return Response.failure(error.error_code, error.message)` | On the unreachable path the bootout failure **is** the answer, and the usual trigger of that path — a socket that refuses because someone already unloaded the job — makes `launchctl bootout` answer `Boot-out failed: 3: No such process`. The new `_unreachable_message()` therefore never reaches the User in its own main case, and the answer names a launchd fault instead of the stop's state. | On this path only, a failed bootout means the job is already gone: answer `ErrorCode.RUNNER_UNAVAILABLE` with `_unreachable_message()`. |
| 4 | low | `runtime/celestia/shared/transports/cli/runner_commands.py:191` | `_replace_stream(stream)` | The call sits inside the guard whose whole job is to keep a broken stream from changing the outcome, and it is not guarded itself: `os.open(os.devnull, …)` / `os.fdopen` raise `OSError` (`EMFILE`) or `ValueError`. That error escapes `write_line`, `_wait_until_stopped` and `stop`, so `launchd.bootout` is skipped and `cli_app.main` answers `CF999` — S1 again, with a trigger that is not the stream. | `with contextlib.suppress(OSError, ValueError): _replace_stream(stream)`, so the line is dropped and the wait goes on. |

## Corners the fixes closed — walked, no finding

- **The writer's rebinding, what else reads the streams.** `write_line` flushes before it rebinds, and the
  only later readers are `main`'s final answer (`cli_app.py:399`) and `traceback.print_exc()` (`:396`);
  both read the module global, so the replacement covers them. Probed as a real process in four shell
  shapes (stderr piped to `head -1`, stderr closed at exec with `2>&-`, stdout piped to `head -1`, stdout
  closed at exec with `>&-`), plus a JSON answer written into a `mkfifo` reader cut after 1 byte: every
  run exited **0** and reached the bootout step. With `--json` the progress goes to stderr, so stdout
  stayed a single JSON object. The cost of the design — a broken stdout drops the answer and exits 0 —
  is the S1 trade the triage asked for, so it is not a finding.
- **The 5 s promise under the 2 s bound.** The look-ahead subtracts the measured cost and the sleep is
  clamped to `due - now` and to `deadline - now`, so an iteration that costs the whole 2 s bound (plus the
  1 s connect) still prints inside 5 s: measured gaps of 4 s at cost 0, 3 s at cost 3 s, and the existing
  `test_should_keep_the_cadence_when_one_poll_takes_three_seconds` pins it. Slow polls cost lines, not
  the promise.
- **`is_running()` on a socket that exists but refuses.** `ConnectionRefusedError` is a real "nothing
  listens": the socket file of a dead runner is exactly that, and reading it as gone is correct. The only
  non-refused connect failure is a full accept backlog, which needs more than 100 unanswered polls — the
  wedged runner, where unloading is the wanted end state. Finding 2 is the part that is wrong: the check
  is a single sample.
- **Two stops racing on `stop.json`.** `replace_file` renames, so the CLI's read is the old or the new
  record, never half of one; `_mode`/`_session`/`_moment` answer `None` for a damaged record and `_saving`
  turns that into `None` (round-2 T6 and its test); `StopFactoryUseCase` keeps the first record's
  `started_at` and any step past `NOTICE`, so the first wait's clock and steps survive the second
  `control.stop`. A `session` or `restart` record cannot be mistaken for the stop: `StartFactoryUseCase`
  clears only a finished record, and `_state` ignores the other modes. The peer's bootout is findings 2
  and 3, not the record.
- **Deletion check.** `wait`/`poll`/`monotonic`/`sleep` moved into `StopWatch` with the same defaults, and
  `saving` became a required callable at both production call sites; `print` is now `write_line` in `main`
  and in `_report_progress`. No orphan left behind.

## Verification

- `uv run --no-project --with pytest==9.2.0 … pytest runtime/celestia/shared/transports/cli/test_runner_commands.py runtime/celestia/apps/test_cli_app.py -q` → **83 passed in 1.79 s** at `ac9e197`.
- Findings 1, 2 and 3 were measured, not inferred: three scratch drivers in the session temp folder with a
  scripted clock and runner (`probe_r3.py`, `probe_r3b.py`, `probe_r3c.py`), and the writer probes
  (`stream_probe.py`, `stream_probe2.py`) against real pipes and a `mkfifo` reader.
- No product code edited, no VM started (`tart-box status` → `factory-lab … stopped`), nothing left
  running; the scratch drivers are deleted.
- Full suite not re-run in this round: the two modules that carry this Story are green, and the other
  reviewers own the full gate.
