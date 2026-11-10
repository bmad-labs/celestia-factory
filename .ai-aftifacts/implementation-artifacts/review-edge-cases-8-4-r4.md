# Review — Edge Cases Hunter, Story 8.4, round 4

Scope: `git diff ac9e197..a03eca3` on `story/8.4-stop-progress` (the X1–X8 fixes in
`triage-8-4-r3.md`). Full Story diff `a41289c..a03eca3` read for context. No edits made.

Four defects are real today. E1 is the highest: `celestia stop` reports a launchd unload that did
not happen, and then deletes the stop record.

## Findings

| # | Location | Corner | Consequence now | Fix |
| --- | --- | --- | --- | --- |
| E1 | `runtime/celestia/shared/transports/cli/runner_commands.py:244-252` | The gone path swallows **every** `bootout` failure, not only "job not loaded" | Answer says "Its launchd job was unloaded" while launchd still holds it; `KeepAlive` restarts the runner; `forget_stop()` still clears the record | Keep the transport text out, but answer a failure when the job is still loaded |
| E2 | `runner_commands.py:302-306` | Two refusals 1 s apart against a launchd restart window of 1–2 s; `failures` also counts a 2 s answer timeout, so one refusal plus one timeout declares the runner gone | Stop boots the job out and clears the record while the runner is coming back; exit 1 instead of `stopped` | Count **refused connections** only, and require the two to span a restart window |
| E3 | `runner_commands.py:235-237` | X4 clears the record only when the wait sees the gone runner | `control.stop` failing on an already-dead runner leaves `stopping: true`; `start` answers `CF602` naming a stop no process runs | Clear the record here too when the socket refuses a connection |
| E4 | `.ai-aftifacts/implementation-artifacts/spec-8-4-stop-names-the-agent-it-waits-for.md:299` | X8 left a line reference to code the Story moved | The exit-code claim cites `runner_commands.py:169-173`, which is now `StopWatch.__post_init__`; the limit answer is `:253-254` | Repoint the reference |

### E1

`runner_commands.py:244-252`:

```python
        try:
            launchd.bootout(label)
        except FactoryError:
            # A job launchd no longer knows is already gone: the answer is the stop's own state, not a
            # launchd fault the User cannot act on.
            pass
        if forget_stop is not None:
            forget_stop()
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _unreachable_message())
```

`MacosLaunchdApi.bootout` raises the same code and a different message for three cases
(`macos_launchd_api.py:76-84`): `launchctl bootout` refused, and `_wait_until_unloaded` past
`UNLOAD_WAIT_SECONDS = 5`. All three are now ignored, and `_unreachable_message()` still says "Its
launchd job was unloaded". X6 asked one thing: keep the transport's detail out of the message. It did
not ask to accept the failure.

```python
        except FactoryError as error:
            if not _job_already_gone(error):
                return Response.failure(error.error_code, error.message)
```

### E2

`runner_commands.py:283` promises "the socket must also refuse a connection on two polls in a row".
`runner_commands.py:302-306` counts something else:

```python
        else:
            failures += 1
        ...
        if failures >= 2 and not runner.is_running():
            return None, names, True
```

`failures` counts failed **answers**, and `is_running()` is checked once. So a 2 s `control.status`
timeout followed by one refused connect is two failures and passes the check with one refusal. The
span between the two polls is `min(poll, due - now)` = 1 s, narrower than the window the new test's
own comment names (`test_runner_commands.py:621`: "the 1-2 s a launchd KeepAlive restart owns"), so
two genuine refusals both fit inside a restart that takes longer than 1 s. A false "gone" then boots
the job out and unlinks a record the restarted runner owns.

```python
        refused = refused + 1 if not runner.is_running() else 0
        if refused >= 2 and now - first_refused_at >= RUNNER_TICK_INTERVAL.total_seconds():
            return None, names, True
```

### E3

`runner_commands.py:235-237`:

```python
    started = call_runner(runner, "control.stop", {})
    if started.status is not Status.OK:
        return started
```

The record X4 names is most often orphaned when the runner is already dead, which is exactly the
branch that returns here. A runner that a later `celestia start` brings up heals the record on its
next tick (`advance_stop_usecase.py`, `sessions.stop-sessions`), so the residue is short, not
permanent: one `start` round-trip answers `CF602` and blames a stop nothing is running.

```python
    if started.status is not Status.OK:
        if forget_stop is not None and not runner.is_running():
            forget_stop()
        return started
```

### E4

Spec line 299, the exit-code row: "(`runner_commands.py:169-173`)". At `a03eca3` those lines are
`StopWatch.__post_init__` and its `ValueError`. The other refs the spec uses (`:51`, `:128`,
`test_runner_commands.py:73`) still name what they claim.

## Corners checked, no defect

| Corner | Finding |
| --- | --- |
| A stop record cleared while a second `celestia stop` reads it | None. `JsonStopRepository.read` maps `FileNotFoundError` to `None` (`json_stop_repository.py:17-25`), so the second stop says "Reading the shutdown state"; no false all-clear, no crash. The lost-record harm of E2 is in the bootout, not the read |
| `names` `None` at the limit and at the stopped summary | None. `_limit_message` has the `None` branch (`:355-356`), `_saving_phrase` has it for both line kinds (`:333-334`), and the stopped path returns the runner's own answer before `names` is read |
| 2 s bound, runner answering at 1.9 s every time | None. `due` is `printed_at + 2`, the sleep is capped at `due - now`, so the steady gap is 2.9 s and the worst gap is `2 + 2 = 4 s` against the 5 s promise |
| Cadence with a cheap poll then one at the full bound (X1) | None. Traced on `FakeClock`: the old budget gives 5.02 s at the stalled poll and the new one stays inside 5 s, so the new case does fail when X1 is reverted |
| X8 case against the spec (AC 4) | None. The case now starts at `WAITING` with `saving() == ()`, the spec's table row at `:220` says so, and the seam text at `:228-232` names `costs` and the `(clock.now, line)` pairs the tests use. AC 4's Then ("prints `Stopped. No Agent runs.` and exits 0") still holds |
| Deletion pass | None beyond E1. The removed `cost` measurement is retired on purpose and documented in `timings.py:84-90` |

## Evidence

- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
  at `a03eca3`: `5862 passed in 556.60s`, matching the spec's `## Verification` count.
- Read, not run: the stop path, `RunnerRpcApi`, `JsonStopRepository`, `MacosLaunchdApi.bootout`,
  `StartFactoryUseCase.execute`, `AdvanceStopUseCase`.
- No file edited, no process left running, no VM started.
