# Fix report — TC-9.3-01, the `story-end` stop recorded `window-closed`

Run `tests/uat/run/2026-12-04-01/`, case `TC-9.3-01`, on `factory-lab`.

## Symptom

The Dev session `story-end` was recorded `window-closed` with `final_save: false`:

```
tc-9301-dev-sessions.jsonl 16:09:10.402Z
"end_reason":"window-closed","final_save":false,
request_id "runner:session:e1758a85-…:end:n-0b0c845dc4fe5d84"
```

The same session did the final save. Its transcript shows the shutdown notice at 16:08:53.418Z and
`celestia final-save` returning `Done` at 16:09:04.239Z. The loop wrote the `in-review` result at
16:08:52.943Z, so the stop was recorded before the tick that wrote the end.

## Root cause

Two tick entries run in this order (`sessions_module.py:35-37`): `advance_stop`, then `refresh_status`.
Both write `session.ended` under the same request id (`session_end.py:16-22`).

1. The loop writes the result and executes `StopSessionCommand(agent_id, "story-end")`
   (`read_build_result_usecase.py:178`). `StopSessionUseCase.execute` records a `session`-mode stop
   with a `NOTICE` step whose `end_reason` is `story-end` (`stop_session_usecase.py:56-62`), then rings
   the notice.
2. The Dev answers and calls `final-save`. `ConfirmFinalSaveUseCase.execute` sees the stop, so it only
   sets `final_save_at` on the step (`confirm_final_save_usecase.py:59-64`). It does not write the end
   record, because the stop owns it.
3. On a later tick, `AdvanceStopUseCase` sends SIGTERM and sets phase `TERM`
   (`advance_stop_usecase.py:120-131`). It then waits `SHUTDOWN_GRACE` 10 s before it records the end
   (`advance_stop_usecase.py:132-134`).
4. In that grace window, the refresh entry of the same or the next tick sees the closed window. It
   wrote the end first with `window-closed` and `final_save=False`
   (`refresh_session_status_usecase.py:194`). The stop's later `_record_end` found the existing record
   by request id and returned (`advance_stop_usecase.py:145-166`). The first record stands, so the
   stop's `story-end` and its `final_save: true` were lost.

The refresh guard `_holds_the_tick` keeps the whole tick off only for a `stop` or `restart` record
(`refresh_session_status_usecase.py:326-328`). It deliberately excludes `session` mode, so one stop's
noticed session stayed visible to the refresh.

Cause in one sentence: during a `session`-mode stop, `RefreshSessionStatusUseCase` did not defer to
the stop step that already held the session's end reason, so the tick wrote `window-closed` first and
the stop's idempotent write kept that wrong record.

## Failing test and the red run

New test: `test_should_keep_the_story_end_and_its_save_when_the_window_closed_tick_falls_in_the_stop_grace`
in `runtime/celestia/modules/sessions/usecases/test_refresh_session_status_usecase.py`.

It runs the observed order with the same use cases: `StopSessionUseCase` for `story-end`, the Dev's
`ConfirmFinalSaveUseCase`, `AdvanceStopUseCase` to SIGTERM, one refresh tick at +6 s inside the 10 s
grace, then `AdvanceStopUseCase` at +12 s.

Red before the fix:

```
>       assert (record.fields["end_reason"], record.fields["final_save"]) == ("story-end", True)
E       AssertionError: assert ('window-closed', False) == ('story-end', True)
E         At index 0 diff: 'window-closed' != 'story-end'
1 failed, 32 deselected
```

That failure is the evidence artifact's exact pair.

## Fix

`refresh_session_status_usecase.py:117-121`: a running stop's step owns its session. The refresh skips
that registry entry:

```python
step = shutdown.session(entry.agent_id) if shutdown is not None else None
if shutdown is not None and shutdown.stopping and step is not None:
    continue
```

No other writer changes. `AdvanceStopUseCase` records the end from the step: `story-end`, and
`final_save` from `step.final_save` (`advance_stop_usecase.py:156`).

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| Red test | `pytest … -k stop_grace` before the fix | 1 failed: `('window-closed', False)` |
| Format | `ruff format --check` | 1137 files already formatted |
| Lint | `ruff check` | all checks passed |
| Python | `pytest` | 6108 passed |
| Sessions + delivery | `pytest runtime/celestia/modules/sessions runtime/celestia/modules/delivery` on the branch base `37d4320` | 847 passed |
| Installer | `node --test "installer/**/test_*.mjs"` | 36 passed, 0 failed |

Branch `fix/9-3-story-end-reason` from `37d4320`. Commit `8316d74`; two files, no `Co-Authored-By`.

## What remains unverified

- No live court run after the fix. TC-9.3-01 must run on `factory-lab` to observe the `session.ended`
  record in a real stop.
- A window that closes while a `session` stop is still in `NOTICE` now waits for the step: the end is
  recorded after `final-save` or after `FINAL_SAVE_TIMEOUT` 180 s. The unit test covers the grace path
  only.
- The other TC-9.3-01 failure (the Delivery Manager summary omits the head) is out of this fix.
