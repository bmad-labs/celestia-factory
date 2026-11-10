# Blind Hunter review — Story 8.4, round 4 (`a41289c..a03eca3`)

Lens: Blind Hunter. Read the code at `a03eca3` on `story/8.4-stop-progress`, with the fix batch
`ac9e197..a03eca3` (X1–X8 of `triage-8-4-r3.md`) as the focus. No edit was made. No VM run. The lens
is **not clean**.

What I ran on the host:

- `ruff format --check` → `1124 files already formatted`; `ruff check` → `All checks passed!`
- `pytest` → `5862 passed in 563.69s`. The spec's own count matches.
- Probe of the real `_wait_until_stopped` with a scripted clock: a runner that refuses from 0 s and
  answers `stopped` from 3.5 s, and four cost profiles (defaults, a 2 s call, a 3 s call, `line=4`,
  `line=3`).
- Mutation A on a copy of the tree: X1 reverted to `printed_at + line - (poll + cost)` → 3 failures,
  the new cadence case among them. **X1 is proved.**
- Mutation B on the same copy: `cli_app.py:196` reverted to `RunnerRpcApi(home.socket)` → 1 failure,
  `('control.status', None) != ('control.status', timedelta(seconds=2))` at index 3. **X3 pins the
  real call.**

Count: **0 high, 3 medium, 3 low.**

## Findings

| # | Sev | Location | Defect today | Fix |
| --- | --- | --- | --- | --- |
| 1 | medium | `runner_commands.py:306` `if failures >= 2 and not runner.is_running():` | The two failures are one poll apart, so the new gate still lands inside the launchd restart window X5 exists for. Probe: runner refuses 0–3.5 s then answers `stopped` → `unreachable=True` at **1.0 s**; calls `status@0`, `status@1`, `is_running@1`. The plist sets no `ThrottleInterval` (`macos_launchd_api.py:44`), and launchd's default is 10 s, so the socket stays gone longer than two 1 s polls. The test comment (`test_runner_commands.py:619`) says "the 1-2 s a launchd KeepAlive restart owns", which understates the window. The job is booted out and the record cleared while the runner was about to answer `stopped` at 6 s. | Require the first-to-second failure to span one restart window: keep `first_failure_at` and test `now - first_failure_at >= THROTTLE`, or read the job state with `launchctl print` before the decision. |
| 2 | medium | `runner_commands.py:246-251` `except FactoryError:` / `if forget_stop is not None: forget_stop()` | Every `bootout` failure is treated as "already unloaded". `MacosLaunchdApi.bootout` raises the same `RUNNER_UNAVAILABLE` for `launchd did not unload the old Factory runner within {UNLOAD_WAIT_SECONDS} s` (`macos_launchd_api.py:70-75`), for a `launchctl` that timed out, and for any nonzero exit. In all of those the job is **still loaded**, `KeepAlive` restarts the runner, `_unreachable_message()` claims "Its launchd job was unloaded", and `forget_stop` deletes the `stopping` record the restarted runner would have finished. This is the one path where the clear can land on a live runner's record. No test covers it: `test_should_answer_its_own_message_when_the_gone_job_is_already_unloaded` pins only `No such process`. | Catch only "not loaded / no such process" (the launchd detail stays out of the message, as X6 asked). On any other error, return a failure that says the job may still run and **do not** call `forget_stop`. |
| 3 | medium | `runner_commands.py:235-237` `started = call_runner(runner, "control.stop", {})` / `if started.status is not Status.OK: return started` | X4 is fixed only on the in-wait path. When the runner is already gone at the start of the stop, `control.stop` answers CF601/CF602 and this branch returns before `forget_stop`, so a `stopping: true` record stays. `start_factory_usecase.py:113-121` then refuses `CF602` on every later `start`; grep shows only two writers of the file — `advance_stop_usecase.py` (needs the runner) and `cli_app._forget_stop` — so nothing clears it. | Clear the record on this branch too, but only after `not runner.is_running()`: a refused socket is the same proof the wait uses, and a live runner keeps its record. |
| 4 | low | `runner_commands.py:305` `due = printed_at + line_seconds - (watch.poll + STOP_POLL_ANSWER_TIMEOUT.total_seconds())` | The budget counts the answer bound only. `RunnerRpcApi.call` can also spend `RUNNER_CONNECT_TIMEOUT` (1 s, `timings.py:73`) in `_connect` before the 2 s answer bound, so one poll can cost 3 s. Probe: a 3 s call placed two calls after a print gives gaps `[5.0]` — at AC 1's 5 s line with zero margin, and real-clock overshoot breaks it. `timings.py:85-88` says a stalled poll "cannot push it past 5 s", which is not true for that shape. | Subtract `RUNNER_CONNECT_TIMEOUT` as well (budget 4 s → worst gap 4 s), and correct the comment. |
| 5 | low | `runner_commands.py:167-174` `if not 0 < self.poll < self.line_seconds:` | The guard claims to "refuse a cadence the loop cannot keep", but it does not know the new precondition `line_seconds > poll + bound`. With `line_seconds=3.0`, `due` sits in the past every iteration, `sleep(...)` is 0, and the loop polls with no pause. Probe at `line=3.0`: 40 lines and 40 zero sleeps in 2.4 s (about 17 `control.status` per second, each reading `stop.json`). The defaults (5 s) are safe, so nothing ships broken today. | Add the precondition to `__post_init__` (or clamp the sleep to a small floor). `line=4.0` was measured too: gaps 1.0–2.0 s, within AC 1. |
| 6 | low | `runtime/celestia/apps/cli_app.py:234-240` `JsonStopRepository(home.stop_file).clear()` | The CLI is now a second writer of a runner-only record. `designs/06-data-modeling/README.md:34` gives `stop.json` the writer `runner`, and `designs/01-project-structure/README.md:124` lists `registry/` as "runner only"; AD-1 gives the tick the stop's progress. The triage asked for the clear, so the missing step is the design correction, not the code. | Propose the row change (writer `runner; the CLI clears only when the socket refuses`) with `bmad-correct-course`, or move the clear behind a runner call. |

## Checked and sound — do not reopen

- **X1, the cadence from the first progress line.** The headline sets `printed_at = now` (`:310`), so
  the budget starts at the first line, not at the command start. Probe at defaults: lines at
  `0.01, 2.02, 4.03, …`, every gap `2.01`; one 2 s call among cheap ones → worst gap `3.0`; 2 s on
  every call → `2.0`. The old 5.998 s shape is gone. The revert fails the new case (mutation A).
- **X1, the poll at the bound.** `poll + answer bound = 3 s` is smaller than the 5 s line, so `due` is
  always ahead of the print and the sleep is never the whole line. `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound` puts the 2 s call where it can overshoot.
- **X2.** `names` starts `None` (`:292`), so a runner that never answers prints `Reading the shutdown
  state` and the limit says `Still saving: unknown (the stop record did not read).` The first healthy
  answer sets a real count; `()` means read-and-empty only.
- **X3.** The extended case calls the real `main(["stop"])` and records the object the wait uses, in
  order, so a revert is caught at the exact tuple (mutation B). `control.stop` keeping the 30 s default
  is asserted on purpose.
- **X7.** `_replace_stream` is inside `contextlib.suppress` (`:193-194`); a rebind failure no longer
  escapes the guarded writer.
- **X8.** `test_should_say_no_agent_is_still_saving_then_the_stopped_summary_when_none_is_left` now
  starts from a `running` answer, so it reaches its Given. The spec's test table and `## Verification`
  match the tests at this head, and `5862 passed` is the suite's own count.

## Not counted

- The 30 s `control.stop` before the headline (`:235`) is unchanged from round 3 finding 4 and is not in
  X1–X8. It still leaves the screen empty for up to `RUNNER_ANSWER_TIMEOUT` in the one case AC 1 names.
- `_forget_stop` swallows `OSError` (`cli_app.py:236-240`): a record that cannot be deleted is reported
  as gone and the next `start` still refuses. Same branch as finding 3, no separate fix.
- The UAT case `TC-8.4-03` asserts "no headline and no progress line" for a court with no session
  registered, while the unit case now expects both lines when the runner still runs. Both follow
  `stop_factory_usecase.py` (`stopping: false` when no session runs), so the pair is consistent.
