# Build report — Story 8.4, reduction round 5

Branch `story/8.4-stop-progress`. Base `a03eca3`; one new commit **`cc5d7d6`**
`refactor(control): let a stop wait out its limit instead of guessing the runner is gone`. Nothing merged,
nothing pushed, nothing amended. `decision-8-4-withdraw-gone-path.md` steps 1-7 are done.

## What was removed

| Decision step | Removed |
| --- | --- |
| 1, the early "gone" declaration | `runner_commands.py` `_wait_until_stopped` no longer calls `runner.is_running()`; it returns `(Response | None, names)` and a failed poll is only a poll that did not answer |
| 1 | a failed poll now prints the existing stall line and the loop goes on to `deadline`; `CF601`, the retry sentence and both exit codes are unchanged |
| 2, the mid-wait bootout | the `if stopped is None and unreachable:` branch in `stop()`; `launchd.bootout` runs only after a `stopped` answer, as before round 3 |
| 3, never delete `stop.json` | `forget_stop` from `stop()`'s signature, `forget_stop=lambda: …` from `cli_app.py:_runner_command`, and `cli_app.py:_forget_stop` |
| 3 | `_unreachable_message()` and the `"The runner stopped answering before the stop finished…"` answer |
| 4, the counter | `failures`, `failures = 0` and `failures += 1` |
| 5, the tests | `test_should_poll_twice_before_calling_the_runner_gone_and_forget_the_stop_record`; `test_should_answer_its_own_message_when_the_gone_job_is_already_unloaded`; `test_should_drop_the_stop_record_when_the_runner_is_gone_before_it_finishes` |
| 5, the gaps | `ScriptedStopRunner.alive` and its `is_running` branch, which only the deleted cases used; `forget_stop=` in `test_cli_app._stop_with_fake_clock` |

`_status`'s docstring and `stop()`'s docstring no longer describe a gone runner. `failures = 0` went with
the counter. The guarded `_replace_stream` is the X7 writer guard, not the removed branch's code, and step
6 keeps it.

## What stayed

- X1: `due = printed_at + watch.line_seconds - (watch.poll + STOP_POLL_ANSWER_TIMEOUT.total_seconds())` in
  `_wait_until_stopped`, and `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound`.
- X3: `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)` and the recorded
  `answer_timeout` assertion in `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner`.
- X2: `names: tuple[str, ...] | None = None`, `_saving_phrase`'s "Reading the shutdown state", and
  `_limit_message`'s "Still saving: unknown (the stop record did not read)."
- The guarded writer (`write_line`, the `None` stream, `_replace_stream` inside
  `contextlib.suppress`), the stall wording (`The runner is taking longer than usual. …`), the
  `--json`/stderr split, and the three UAT cases and their test-plan rows.

## Two revert checks, re-run on the deletion

| Story | Mutation | Result |
| --- | --- | --- |
| X1 | `_wait_until_stopped` back to the measured cost (`cost = now - call_started`; `… - (watch.poll + cost)`) | 1 failed, `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound` — `assert all(gap <= 5.0 for gap in gaps)` False |
| X3 | `cli_app.py` `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)` → `poll_runner=RunnerRpcApi(home.socket)` | 1 failed, `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner` — `('control.status', None) != ('control.status', timedelta(seconds=2))` |

Each mutation was applied with the edit tool, the owning test was run, and the file was restored. The tree
is back at the committed content.

## Gates

On the committed tree, in `AGENTS.md` order:

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5859 passed in 366.31s (0:06:06)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

5859 is `5862 - 3`: the three deleted cases. No test was added.

## New SHA

`cc5d7d6` on `story/8.4-stop-progress`. Four files: `runtime/celestia/apps/cli_app.py`,
`runtime/celestia/apps/test_cli_app.py`, `runtime/celestia/shared/transports/cli/runner_commands.py`,
`runtime/celestia/shared/transports/cli/test_runner_commands.py`.

## AC 3

**Still fully honoured, not weaker.** Past the limit the answer is unchanged:
`The Factory is still stopping after <n> s. Still saving: <ids>. The launchd job stays loaded; run
`celestia status` and `celestia stop` again`, `CF601`, exit 1
(`test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit`,
`test_cli_app.py::test_should_keep_the_job_loaded_and_answer_cf601_when_the_stop_never_finishes`). The
deleted path returned a *different* message instead of the limit message; no AC and no design clause ever
asked for it. Removing it makes the message true on every path, because the job is no longer booted out
mid-wait.

## Not fixed

Nothing is open from the decision.

| Item | Reason |
| --- | --- |
| `epics.md` | Still shows as modified: the leader's AC 1 rewording, not mine. Read, never edited |
| `TC-8.4-01` and `TC-8.4-03` | NOT RUN; they need the VM, which this round did not start. The spec's `## Verification` says so |
| `TC-8.4-02` | Still BLOCKED on a hung runner tick, as `## Deferred` says |
| Spec | `## Verification` now says 5859 and that a non-answering runner waits to the limit; the removed-path test row is replaced by the never-answers case |
