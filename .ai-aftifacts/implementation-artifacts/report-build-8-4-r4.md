# Build report — Story 8.4, fix round 4

Branch `story/8.4-stop-progress`. Base `ac9e197`; one new commit **`a03eca3`**
`fix(control): hold the stop cadence to five seconds on every path`. Nothing merged, nothing pushed,
nothing amended. `epics.md` stayed the leader's uncommitted edit; `control.status`, `_api.json`, every
schema and every design document are untouched.

Triage: `triage-8-4-r3.md`. X1 to X8 are closed; nothing is left open.

## Per id

### X1 (high) — the cadence budgets the worst-case poll

`runtime/celestia/shared/transports/cli/runner_commands.py:305`:

```python
due = printed_at + watch.line_seconds - (watch.poll + STOP_POLL_ANSWER_TIMEOUT.total_seconds())
```

The old line subtracted `cost`, the duration of the call just made. The line prints after the *next* call,
so a cheap poll followed by one at the 2 s bound overshot. The bound is now budgeted whole; the measured
cost and `call_started` are gone. `timings.py:85-93` states the new arithmetic: with the 1 s poll the
printed gap is about 2 s, and a stalled answer cannot push it past 5 s.

New case `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound`
(`test_runner_commands.py:432`): cheap calls, then one costing 2.0 s, then cheap again, and
`assert all(gap <= 5.0 for gap in gaps)`. `ScriptedStopRunner` gained `costs` (`:369`) so a test can give
each call its own duration. The existing cadence case's two pins moved with the change: `len(gaps) == 4`
became `len(gaps) >= 4`, and `4.0 <= gap <= 5.0` became `2.0 <= gap <= 5.0` (`:427-429`).

### X2 (medium) — an unread count is not an empty count

`runner_commands.py:292`: `names: tuple[str, ...] | None = None`. A runner that never answers inside the
bound now prints `Reading the shutdown state. Waited <n> s.` and its limit answer carries
`Still saving: unknown (the stop record did not read).`, never "No Agent is saving now".

Pinned by `test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound`
(`test_runner_commands.py:711`): every `control.status` raises the 2 s timeout, and the case rejects the
no-Agent claim in any line and requires the unknown clause in the answer.

### X3 (medium) — the 2 s answer bound is asserted

`test_cli_app.py:459` now records `(method, answer_timeout)` for every call and runs
`main(["stop"])` as well as `status` and `start`:

```python
assert timeouts == [
    ("control.status", None),
    ("control.start", timedelta(minutes=14, seconds=52)),
    ("control.stop", None),
    ("control.status", timedelta(seconds=2)),
]
```

`control.stop` keeps the runner's 30 s default and the wait's own `control.status` gets
`STOP_POLL_ANSWER_TIMEOUT` (2 s), so reverting `cli_app.py:196` goes red (mutation below).

### X4 (medium) — the gone path clears the stop record

`cli_app.py:197` passes `forget_stop=lambda: _forget_stop(home)`; `stop()` calls it on the unreachable
path only (`runner_commands.py:250-251`). `_forget_stop` (`cli_app.py:234`) clears
`registry/stop.json` through `JsonStopRepository.clear()`; an `OSError` cannot change the decided answer.
A `stopping: true` record therefore no longer refuses the next `start` with `CF602`.

Pinned at both levels: `test_should_poll_twice_before_calling_the_runner_gone_and_forget_the_stop_record`
(`test_runner_commands.py:618`) requires the callable fired, and
`test_should_drop_the_stop_record_when_the_runner_is_gone_before_it_finishes`
(`test_cli_app.py:1188`) writes a `stopping` record, runs the real `main(["stop"])` against a gone runner,
and requires `not HOME.stop_file.exists()`.

### X5 (medium) — two refused polls before "gone"

`runner_commands.py:293-306`: `failures` counts consecutive unhealthy polls, resets on a healthy one, and
`failures >= 2 and not runner.is_running()` is the gone decision. One refused connect inside a launchd
`KeepAlive` restart keeps waiting; the vanished case now scripts three answers
(`WAITING, RUNNER_GONE, RUNNER_GONE`) and still sees `CF601` with the job booted out.

### X6 (medium) — the transport's text stays out of the answer

`runner_commands.py:243-248`: a failed `bootout` on the unreachable path is swallowed, because a job
launchd no longer knows is already gone. The answer is always `_unreachable_message()`.

Pinned by `test_should_answer_its_own_message_when_the_gone_job_is_already_unloaded`
(`test_runner_commands.py:650`): the bootout raises
`Boot-out failed: 3: No such process`, and the answer must contain the stop's own sentence and not
`No such process`.

### X7 (low) — rebinding is inside the guard

`runner_commands.py:192-194`:

```python
    except OSError, ValueError:
        with contextlib.suppress(OSError, ValueError):
            _replace_stream(stream)
```

An `EMFILE` or a `ValueError` from opening `/dev/null` now drops the line and lets the wait, the bootout
and the exit code stand.

### X8 (low) — AC 4's case reaches its Given; the spec matches the committed proof

`test_runner_commands.py:559`: the mapped case is now
`test_should_say_no_agent_is_still_saving_then_the_stopped_summary_when_none_is_left`. It scripts a
`running` answer with `saving() == ()`, then a `stopped` answer, and asserts the exact lines
`(1000.0, HEADLINE)` and `(1002.0, "No Agent is saving now; waiting for the runner to finish. Waited 2 s.")`,
then `Stopped. No Agent runs.` and exit 0. The already-stopped shape stays covered by
`test_cli_app.py:782` (`captured.err == ""`) and by `TC-8.4-03`.

The spec's test map and UAT section now describe the committed cases and the new e2e case: five tmux panes
on `-L celestia`, the stderr fifo with `time.time()` stamps, the split stdout/stderr files, the
`saved` / `drop-inside-180` checks, and the `2>&1 | head -1` / `2>&-` shell shapes. It also gains a
`## Verification` section with the gate counts and the UAT state.

## Mutations — red on revert

Each mutation was applied with the edit tool, the owning test was run, and the file was restored. The tree
is back at the committed content.

| Story | Mutation | Result |
| --- | --- | --- |
| X1 | `runner_commands.py:305` back to the measured cost: `due = printed_at + watch.line_seconds - (watch.poll + cost)` with `cost = now - call_started` | 1 failed, `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound` — `assert all(gap <= 5.0 for gap in gaps)` was False after the 2 s call |
| X3 | `cli_app.py:196` `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)` → `poll_runner=RunnerRpcApi(home.socket)` | 1 failed, `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner` — `('control.status', None) != ('control.status', timedelta(seconds=2))` at index 3 |
| X2 (extra) | `runner_commands.py:292` `names: ... = None` → `= ()` | 1 failed, `test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound` — no line read `Reading the shutdown state` |

## Gates

From the repo root, in `AGENTS.md` order, on the committed tree:

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5862 passed in 361.54s (0:06:01)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

5862 is `5858 + 4`: the worst-case cadence case, the never-answers case, the gone-message case and the CLI
drop-record case. The AC 4 case replaced its predecessor, so it adds nothing.

## New SHA

`a03eca3` on `story/8.4-stop-progress`. Five files: `runtime/celestia/apps/cli_app.py`,
`runtime/celestia/apps/test_cli_app.py`, `runtime/celestia/shared/domain/constants/timings.py`,
`runtime/celestia/shared/transports/cli/runner_commands.py`,
`runtime/celestia/shared/transports/cli/test_runner_commands.py`.

## Not fixed

Nothing from X1 to X8 is open.

| Item | Reason |
| --- | --- |
| `epics.md` | Still shows as modified: the leader's AC 1 rewording, not mine. Read, never edited |
| UAT `TC-8.4-01` and `TC-8.4-03` | NOT RUN in this round; they need the VM and this brief did not ask for a run. The spec's `## Verification` records that state |
| `TC-8.4-02` | Still BLOCKED on a hung runner tick, as `## Deferred` says |
