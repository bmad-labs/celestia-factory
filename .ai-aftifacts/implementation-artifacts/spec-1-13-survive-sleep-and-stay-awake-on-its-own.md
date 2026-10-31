---
title: 'Story 1.13: Survive sleep and stay awake on its own'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '7f3c849dcc980ba9bdb10919f99ca212eb2ab14f'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/macos-host.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/runner.sleep.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing keeps the Mac awake while the Factory works, nothing tells the User when the Mac runs on battery, and a sleep gap is invisible: the wall clock moves, the monotonic clock does not, and every session may be dead when the lid opens. Timeouts then fire for work that never had its minutes.

**Approach:** A `PowerApi` holds `caffeinate -i -m -s -w <runner pid>`, releases it when paused, and reads `pmset -g batt` for one warning per battery period. `ClockApi` and the `AwakeDuration` value object measure awake time with logged sleep skipped. The `tick` compares the two clocks, writes one `runner.sleep` record per gap, and the refresh entry that follows resumes every session that died.

## Boundaries & Constraints

**Always:** D18 layers. `shared/domain/` stays standard-library only. Every `caffeinate` and `pmset` call sits behind `PowerApi`, faked in unit tests. A failed power call never stops the runner or the tick. `runner.sleep` is one record per gap, written before the recovery pass. The battery warning is one open health problem per battery period, the surface `celestia status` already prints.

**Never:** pause, resume, hold or stop commands (Story 1.14), a wake ledger, a new `CF` code, a macOS notification call, a change to `RefreshSessionStatusUseCase`'s resume rules, or a resume of a live session.

**Decisions (2026-11-01):**
- `PowerApi` also gets `release_awake()`. The design names only `hold_awake(pid)` and `on_battery()`; the pause clause of AC1 needs the release, and `-w <runner pid>` covers the stop clause because `caffeinate` exits with the runner.
- Pause has no use case yet (Story 1.14). A `control` loop entry `control.watch-power` reconciles instead: `paused` in `control.json` releases, otherwise it holds (idempotent, so it also restores a `caffeinate` that died). `StartFactoryUseCase` still holds at start, as `modules.md` says.
- The battery warning is health problem `battery`. It is added once when the Mac is on battery and removed on AC power, so the next battery period warns again. An unclear or failed `pmset` is logged and warns nothing: no false warning.
- Sleep is detected on timer `tick`, where `modules.md` puts `RecoverAfterSleepUseCase`; a tick is more often than AD-12's "each loop", so the rule holds.
- The recovery pass is the `sessions.refresh-status` entry that runs right after it on the same tick: it re-reads `claude agents --json` and the tmux windows, matches by pid, and resumes every session whose window is gone or whose pane is dead. A live session is never resumed (its own flock refuses, AD-1; Story 1.12 decision).
- `runner.sleep` `request_id` is `runner:sleep:<from to the minute>`, as the design example reads; `seconds` is the wall interval rounded up, because the schema refuses anything below 61.
- `AwakeDuration` and `ClockApi.awake_since` ship now although no clock measures a sleep-sensitive timeout yet: the help step and the Escalation deadline are Epic 2. They are the seam those clocks use, and the record is what makes it possible.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start holds | `control.start` passes | `caffeinate -i -m -s -w <pid>` spawned with the runner pid | spawn fails: warning, start still ok |
| Already held | loop runs, holder alive | one holder only, no second spawn | N/A |
| Paused | `control.json` `paused: true` | the holder is terminated | N/A |
| Not paused | no `control.json`, or `paused: false` | a holder runs | N/A |
| Holder died | loop runs, caffeinate exited | a new holder is spawned | spawn fails: logged |
| Stopped | runner exits | `caffeinate` exits by `-w` | N/A |
| On battery | `pmset` says `Battery Power` | health problem `battery`, once | repeated loops keep one problem |
| Back on AC | `pmset` says `AC Power` | the `battery` problem is closed | N/A |
| Battery unknown | `pmset` fails or prints neither word | nothing recorded | logged |
| No gap | wall and monotonic move together | no record | N/A |
| First tick | no earlier reading | no record | N/A |
| Gap | wall ahead of monotonic by over 60 s | one `runner.sleep` with `from`, `to`, `seconds` | N/A |
| Clock went back | wall behind the earlier reading | no record | N/A |
| Gap, session died | window gone or pane dead | `session.ended` and a resume, on the same tick | as Story 1.11 |
| Awake time | logged sleeps overlap the span | the overlap is skipped | unreadable log: no sleep skipped, logged |

</frozen-after-approval>

## Code Map

- `shared/domain/apis/power_api.py` — new `PowerApi`: `hold_awake(pid)`, `release_awake()`, `on_battery() -> bool`
- `shared/api/impl/macos_power_api.py` — new `MacosPowerApi(run=subprocess.run, spawn=subprocess.Popen)`: `caffeinate -i -m -s -w <pid>` kept as one child, `pmset -g batt` read for `AC Power` / `Battery Power`
- `shared/domain/apis/clock_api.py` — new `ClockApi`: `now()`, `monotonic()`, `awake_since(moment) -> AwakeDuration`
- `shared/api/impl/system_clock_api.py` — new `SystemClockApi(records)`: `time.time`, `time.monotonic`, `AwakeDuration.between` over the logged intervals
- `shared/domain/types/awake_duration.py` — new value object; `between(start, end, sleeps)` clips each logged interval to the span
- `shared/domain/rules/sleep_gap.py` — new: `SLEEP_LOG`, `slept_seconds(...)`, `intervals(records)`
- `shared/domain/constants/timings.py` — `PMSET_TIMEOUT`; `SLEEP_GAP` already exists
- `modules/control/usecases/watch_power_usecase.py` + `models/requests/watch_power_request.py` — new `WatchPowerUseCase`
- `modules/control/usecases/start_factory_usecase.py` — new `power` argument; `hold_awake(os.getpid())` after the launches
- `modules/control/control_controller.py`, `modules/control/control_module.py` — `watch_power` entry and `timer_entries`
- `modules/sessions/usecases/recover_after_sleep_usecase.py` + `models/requests/recover_after_sleep_request.py` — new `RecoverAfterSleepUseCase(clock, records)`; keeps the last `(wall, monotonic)` pair in memory
- `modules/sessions/models/responses/tick_response.py` — `sleep_seconds`
- `modules/sessions/sessions_controller.py`, `modules/sessions/sessions_module.py` — `recover_after_sleep` entry, registered before `sessions.refresh-status`
- `apps/runner_app.py` — `OutsideCalls.power`, `MacosPowerApi`, `SystemClockApi(records)`, both new use cases in the entries
- Reuse: `ControlState.from_document`, `HealthProblemRepository`, `JsonSnapshotRepository` (`control.json`), `JsonlRecordRepository`, `CommandBus`, `Timer`

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/apis/power_api.py`, `shared/api/impl/macos_power_api.py`, `timings.py` + test — argv of each call, one holder, a dead holder replaced, a failed `pmset`
- [x] `shared/domain/rules/sleep_gap.py`, `shared/domain/types/awake_duration.py`, `shared/domain/apis/clock_api.py`, `shared/api/impl/system_clock_api.py` + test — gap arithmetic, interval parse, clipping, a logged sleep skipped
- [x] `modules/sessions/` use case, request, response, controller, module + test — no gap, one gap, a backward clock, one record per gap, entry order
- [x] `modules/control/` use case, request, controller, module + test — hold, pause release, dead holder, battery once per period, back on AC
- [x] `modules/control/usecases/start_factory_usecase.py` + test — holds with the runner pid; a failing hold keeps the start ok
- [x] `apps/runner_app.py` + test — power in `OutsideCalls`, both entries, a gap on a tick writes the record and resumes a dead session
- [x] `.ai-aftifacts/implementation-artifacts/spec-1-13-survive-sleep-and-stay-awake-on-its-own.md`, `tests/uat/` — this spec, the cases, the run

**Acceptance Criteria:**
- Given a start that passed, then one `caffeinate` child of the runner runs with `-i -m -s -w <runner pid>`.
- Given the Factory runs and `control.json` holds `paused: true`, when the loop entry runs, then that child is gone; with `paused: false` it runs again.
- Given the Mac drew from `Battery Power`, when the loop entry runs once more, then `health.json` holds one `battery` problem, not two; on `AC Power` it holds none.
- Given a wall clock 3 600 s ahead of the monotonic clock over one tick, then `runner/sleeps.jsonl` gains one `runner.sleep` with that interval, and a session whose window died is recorded and resumed on the same tick.
- Given two logged sleep intervals, when `awake_since` covers them, then the answer leaves both out.

## Design Notes

The two clocks are compared, not the wall clock alone: `slept_seconds` is the wall delta minus the monotonic delta, so a normal tick answers about zero and a suspend answers the suspended time. The record is written before the refresh entry runs, so the interval is durable before any session is resumed.

`seconds` is the wall interval rounded up with `math.ceil`. The schema refuses anything below 61, and a gap over `SLEEP_GAP` 60 s has a wall interval just over 60 s; rounding up keeps a 60.4 s interval from being refused as 60.

The battery warning is one open health problem, so it survives a runner restart inside the same battery period and appears in the summary `celestia status` already prints. AC power removes it, which is what starts the next period.

`MacosPowerApi.release_awake` terminates the child and waits for it: `caffeinate` ends at once on SIGTERM, and the wait keeps a pause from leaving an unreaped child for the runner's life.

`PowerApi` is the only door to `caffeinate` and `pmset`; `ClockApi` is the only door to the two clocks. A unit test fakes each one, and the runner test drives a whole tick with a fake clock, so no test sleeps or spawns a real `caffeinate`. UAT TC-1.13-01 is the one case that runs the real `caffeinate`, and it releases it.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 384 files already formatted
- `uv run --no-project --with ruff ruff check`: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1247 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-01`):**
- TC-1.13-01 PASS: one loop spawned `caffeinate -i -m -s -w 15141` as a child of the real runner pid 15141; `paused: true` ended it within one loop; `paused: false` brought it back with the same pid; killing the runner ended it by `-w`. `runner.log` holds no "not held awake" line.
- TC-1.13-02 BLOCKED: this Mac drew from `AC Power` for the run; the agent cannot unplug it. The once-per-period rule is pinned by `test_watch_power_usecase.py`.
- TC-1.13-03 BLOCKED: the agent cannot suspend the Mac; `pmset sleepnow` needs administrator rights and stops the session under test. The record, its interval and the recovery pass are pinned by `test_recover_after_sleep_usecase.py` and the runner tick test.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 8 findings — high 0, medium 0, low 4, false 3, maybe-false 1
- findings:
  - `[low]` `[defer]` `ClockApi.awake_since` has no production caller, so "every Factory clock uses `AwakeDuration`" is a seam, not a call site — the only clock that measures elapsed time today is the sleep detector, which compares the raw clocks by design (AD-12); the first sleep-sensitive clocks (`AdvanceHelpClocksUseCase`, `ApplyEscalationDeadlinesUseCase`) are Epic 2. `test_awake_duration.py` and `test_system_clock_api.py` pin the skipping.
  - `[low]` `[defer]` A pause releases `caffeinate` on the next `loop`, up to 60 s later — `PauseFactoryUseCase` is Story 1.14; its handler should call `PowerApi.release_awake()` so the release is immediate. The loop still covers a pause written by hand.
  - `[low]` `[reject]` `TickResponse.sleep_seconds` is read only by tests — the timer discards every entry's return; the field names what the entry did, as `checked` and `resumed` do for the refresh. Adding a consumer would be a transport change no AC asks for.
  - `[low]` `[reject]` `CONTROL = "control.json"` and `RUNNER = "runner"` now appear in two modules each — two single-word literals; a shared home for a store file name and a writer id would put a store detail in a third file for two uses.
  - `[false]` `[reject]` The battery warning is only visible through `celestia status`, so the User may never see it — the design names no notification call (macOS notifications are absent from `04-egress-api/macos-host.md`), and the health list is the surface every other warning uses; the case records that the User asks for status.
  - `[false]` `[reject]` A runner restart loses the sleep baseline, so a sleep across a restart is not logged — a launchd restart is not a sleep, and the restart already runs `sessions.refresh-status`, which resumes the dead sessions; the record only exists to let clocks skip the interval, and a restart starts the clocks fresh.
  - `[false]` `[reject]` `caffeinate -s` does nothing on battery, so the Factory sleeps anyway — that is the design's fixed command (`04-egress-api/macos-host.md` pins `-i -m -s -w`), and the battery warning is the answer to it (R17).
  - `[maybe-false]` `[defer]` A clock set forward by hand while the Mac stays awake is logged as sleep and skipped by every clock — AD-12 defines a sleep as a wall gap over 60 s with no way to tell the two apart; settling it needs a signal the design does not have. If true, its grade would be medium.

## Auto Run Result

Status: in-review. The change is uncommitted: `AGENTS.md` and this run's instructions forbid the agent to commit, so the leader reviews the diff and commits.

Summary: the runner holds one `caffeinate -i -m -s -w <runner pid>` child while it runs, releases it on pause and on stop, warns the User once per battery period through health problem `battery`, writes one `runner.sleep` per wall-clock gap, and lets the same tick's refresh entry resume the sessions that died.

Files changed:
- `runtime/celestia/shared/domain/apis/power_api.py` — new `PowerApi`: hold, release, battery.
- `runtime/celestia/shared/api/impl/macos_power_api.py` — new `MacosPowerApi`: the design's `caffeinate` argv and `pmset -g batt`.
- `runtime/celestia/shared/domain/apis/clock_api.py` — new `ClockApi`: wall, monotonic, awake.
- `runtime/celestia/shared/api/impl/system_clock_api.py` — new `SystemClockApi`: awake time over the logged sleeps.
- `runtime/celestia/shared/domain/types/awake_duration.py` — new `AwakeDuration`: clips each logged sleep to the span.
- `runtime/celestia/shared/domain/rules/sleep_gap.py` — new: the gap arithmetic, the interval parse, `SLEEP_LOG`.
- `runtime/celestia/shared/domain/constants/timings.py` — `PMSET_TIMEOUT`, `CAFFEINATE_STOP_TIMEOUT`.
- `runtime/celestia/modules/control/usecases/watch_power_usecase.py` — new `WatchPowerUseCase`: the loop's hold, release and battery warning.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py` — holds `caffeinate` with the runner pid after the launches.
- `runtime/celestia/modules/control/control_controller.py`, `control_module.py` — the `control.watch-power` entry.
- `runtime/celestia/modules/sessions/usecases/recover_after_sleep_usecase.py` — new `RecoverAfterSleepUseCase`.
- `runtime/celestia/modules/sessions/models/responses/tick_response.py` — `sleep_seconds`.
- `runtime/celestia/modules/sessions/sessions_controller.py`, `sessions_module.py` — the `sessions.recover-after-sleep` entry, before the refresh.
- `runtime/celestia/apps/runner_app.py` — `OutsideCalls.power` and `.clock`, both new use cases in the entries.

Review findings: no review subagent was available in this harness, so the pass above is a self-review over the staged diff. Patches applied: one (the `release_awake` wait that reaps the child, plus the format/lint fixes). Deferred: two, both above. Rejected: three `false` and two `low`. Follow-up review recommended: false; no patched `high` or `medium`.

Residual risks: `awake_since` waits for its first real caller (Epic 2); a pause releases `caffeinate` up to one loop late until Story 1.14 calls the release itself; the battery warning and the sleep recovery are confirmed on this Mac only by unit and runner tests (TC-1.13-02 and TC-1.13-03 are BLOCKED for the User).
