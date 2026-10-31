---
title: 'Story 1.15: Cost meter and budget guard'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: 'e80612afb92ad8359da61e60f7bdbfaf1075f742'
deferred:
  - summary: >-
      The meter pass keeps per-session cost baselines in `registry/meter.json`, a runner-only file AD-13
      does not name.
    evidence: |-
      `budget.json` has a closed schema (`additionalProperties: false`) and `.factory/` holds the committed
      record class, so the baselines have no vessel in the design. They must survive a runner restart, else a
      crash counts today's spend twice or not at all. A `bmad-correct-course` pass should name the file in
      AD-13 and `01-project-structure/shared-domain.md`, beside Story 1.14's `registry/stop.json`.
    location: >-
      runtime/celestia/shared/files/repositories/json_meter_state_repository.py
    severity: medium
  - summary: >-
      `budget.json` `updated_at` is the time of the last change, not of the last meter pass, and a pass that
      changes nothing writes no file.
    evidence: |-
      `06-data-modeling/budget.jsonc` calls the runner the writer of "every meter pass (tick)"; every
      snapshot version is archived under `.factory/archive/`, so a faithful write per 5 s tick would add about
      17,000 files a day. Nothing reads `updated_at` as a freshness stamp today; the guards read the meter
      files. A `bmad-correct-course` pass should state the write rule, or give `budget.json` a rollover policy.
    location: >-
      runtime/celestia/modules/metering/usecases/sum_meters_usecase.py
    severity: medium
  - summary: >-
      The 5-minute meter rule governs the plan windows only: every reading of today still counts toward the
      spend guard, whatever its age.
    evidence: |-
      AD-13 and `status-line.md` say readings older than 5 minutes "are ignored for the guards". Ignoring a
      dead session's last reading for the *spend* would raise the budget the claims see, which is unsafe; the
      staleness matters for `rate_limits`, which a reset makes meaningless. The spec's decisions record the
      reading. A `bmad-correct-course` pass should say "for the plan windows" in AD-13.
    location: >-
      runtime/celestia/modules/metering/usecases/sum_meters_usecase.py
    severity: low
  - summary: >-
      `budget.json` `guard` cannot say whether the budget or the plan limit stopped the claims.
    evidence: |-
      The enum has one `claims-stopped` value; the numbers beside it (`spent_usd`/`budget_usd`,
      `five_hour`, `seven_day`) are the "why" the Story asks for, and the pure rule answers `CF408` or
      `CF409` exactly. A reader who wants the reason as a field needs a schema change.
    location: >-
      runtime/celestia/shared/domain/enums/budget_guard.py
    severity: low
  - summary: >-
      A rate-limit pause with no known `resets_at` ends only when a fresh reading shows both plan windows
      below 90 %, or when the User resumes.
    evidence: |-
      The hook's `resets_at` is a `[ASSUMPTION]` (DQ-3) and a plan that never reported `rate_limits` has no
      window either, so no rule in the design names the end of that wait. Inventing a duration is worse than
      waiting for the User; the meter pass clears it as soon as the windows read low.
    location: >-
      runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py
    severity: low
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/status-line.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hooks.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/budget.jsonc'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No Agent's cost is measured. Nothing writes a meter reading, the daily budget is a setting
no code reads, and a plan limit reached mid-turn would look like a crash or simply stop the Factory with
no explanation.

**Approach:** The status line app writes one reading per session every 30 s. The runner's `tick` sums
them into `budget.json` in list-price USD per Role and per day, and turns the sum and the plan windows
into a guard. A pure rule answers the refusing code of a new claim (`CF408`, `CF409`), so Story 4.2 only
calls it. At 100 % every Agent is told to finish its step. A `StopFailure` hook with `rate_limit` pauses
the Factory through the Story 1.14 pause path until the earliest `resets_at`, and the meter pass resumes
it through the Story 1.14 resume path.

## Boundaries & Constraints

**Always:** D18 layers; `shared/domain/` standard library only; every file write behind a repository and
every outside call behind a `shared/domain/apis/` interface, faked in unit tests. `budget.json` and
`meter/<session_id>.json` keep the design schemas. The status line prints `—` and writes nothing on bad
input, never raises, and makes no network call. Sums are list-price USD; the day boundary is local
midnight. The pause and resume paths are the Story 1.14 use cases, reached by command.

**Never:** a claim pipeline or Story 4.2's `can_claim` (only its budget and pause part), the per-Story
cost ledger of `runs/<story-id>/cost.jsonl` (`RecordRunCostUseCase`, Story 4.2/4.4), `quiet_baseline_cost_usd`
and active compaction (Story 1.18/D27), `meter/<session_id>.state.json` for the hooks (Story 1.18), the
`celestia status` wording (Story 1.16), a hand-edited `_bmad/`, `epics.md`, `sprint-status.yaml` or design
file.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Status line, good input | status-line JSON on stdin, registered session | one `meter/<session_id>.json`, atomic; line `Albedo · $3.41 · ctx 22 · 5h 37.5` | a failed write still prints the line |
| Status line, not JSON | `not json` | prints `—`, writes nothing | exit 0 |
| Status line, no session | JSON with no `session_id` | prints `—`, writes nothing | exit 0 |
| Status line, unknown session | session id not in the registry | prints the first 8 characters of the id as the name | exit 0 |
| Status line, no window | no `rate_limits` | `5h —`; the meter file holds no `five_hour` | — |
| Meter pass, first reading of a session | no baseline | the cost of the session counts from $0 | — |
| Meter pass, new day | baseline of yesterday | every baseline starts at today's first reading | — |
| Meter pass, reading drops | baseline 9.00, reading 1.00 | new baseline 1.00, one runner log line | — |
| Meter pass, 90 % of the day | `spent_usd` 9.00 of 10.00 | `guard: claims-stopped` | — |
| Meter pass, a window at 90 % | `five_hour.used_pct` 90 | `guard: claims-stopped` | — |
| Meter pass, 100 % of the day | `spent_usd` 10.00 of 10.00 | `guard: steps-stopped`, one `notice` per Agent pointing at `budget.json` | a failed notice never stops the pass |
| Meter pass, stale reading | `written_at` 6 min old, `five_hour` 99 % | the window is ignored; the cost still counts | — |
| Meter pass, window reset passed | stored `resets_at` before now | the window is dropped | — |
| Meter pass, invalid config | `budget_usd_per_day` empty | no `budget.json` this pass, a runner log line | no exception |
| Claim rule | `spent_usd` 90 %, `paused` | `CF410` before `CF408` before `CF409` | — |
| `StopFailure` `rate_limit` | session, no `resets_at` | pause; `rate_limited_until` is the earliest window reset ahead | — |
| `StopFailure` other error | `overloaded` | nothing changes; one runner log line | — |
| Rate-limit reset passed | `now >= rate_limited_until` | the meter pass resumes through `control.resume` | only a pause with the rate-limit reason is resumed |
| Rate limit, no known reset | no window anywhere | the pause holds until a fresh reading reads low, or the User resumes | — |

</frozen-after-approval>

## Code Map

- `shared/domain/constants/limits.py` — new: `CLAIM_STOP_SHARE` 0.90, `STEP_STOP_SHARE` 1.00, `METER_READING_MAX_AGE` 5 min
- `shared/domain/enums/budget_guard.py` — new: `BudgetGuard` (`normal`, `claims-stopped`, `steps-stopped`, `rate-limited`)
- `shared/domain/entities/meter.py` — new: `RateWindow`, `MeterReading`, `MeterBaseline`, `MeterState`, `moment_of`
- `shared/domain/entities/budget.py` — new: `Budget`, its document and `spend_share`
- `shared/domain/rules/budget_guard.py` — new: `claim_refusal`, `spend_guard`, the `CF408`/`CF409`/`CF410` strings
- `shared/domain/rules/status_line.py` — new: `parse`, `reading_of` (status-line JSON → one reading)
- `shared/domain/repositories/meter_repository.py`, `meter_state_repository.py` — new interfaces
- `shared/files/repositories/file_meter_repository.py`, `json_meter_state_repository.py` — new stores
- `shared/domain/types/factory_home.py` — `meter`, `meter_state_file`
- `modules/metering/` — new module: `MeteringController` (tick, `hook.stop-failure`), `metering_module`,
  `WriteMeterReadingUseCase`, `SumMetersUseCase`, `HandleRateLimitUseCase`, `notices.py`,
  `StatusLinePresenter`, requests and `MeterResponse`
- `modules/control/` — `PauseTerms` on `PauseFactoryUseCase`; new `commands/` (`PauseFactoryCommand`,
  `ResumeFactoryCommand`) and their handlers; `StartFactoryUseCase` installs the status-line shim
- `modules/guarding/` — `ReportStopFailureUseCase`, the controller entry and the `stop-failure` report event
- `shared/domain/rules/render_settings.py` — the `statusLine` pin (command and `refreshInterval` 30)
- `runtime/settings/<role>.json` (5 files) — the pinned `statusLine`
- `shared/files/repositories/file_cli_shim_repository.py` — `STATUSLINE_SHIM`
- `apps/statusline_app.py` — new: the status line process
- `apps/hook_app.py` — the `stop-failure` event
- `apps/runner_app.py` — the metering controller, the shared pause/resume, the status-line shim
- Reuse: `JsonSnapshotRepository` (`budget.json`, `control.json`), `JsonlRecordRepository`, `CommandBus`,
  `WakeAgentCommand`, `factory_files.replace_file`

## Tasks & Acceptance

**Execution:**
- [x] `constants/limits.py`, `enums/budget_guard.py`, `entities/meter.py`, `entities/budget.py` + tests — the reading and budget documents, freshness, baselines
- [x] `rules/budget_guard.py`, `rules/status_line.py` + tests — the refusing codes and the status-line mapping
- [x] `repositories/meter_repository.py`, `meter_state_repository.py`, the two file stores + tests — atomic write, bad file skipped, round trip
- [x] `modules/metering/` use cases, controller, module + tests — the reading line, the sum, the rate limit
- [x] `modules/control/commands/` + `PauseTerms` + `StartFactoryUseCase` shim + tests — the shared pause path, the status-line shim
- [x] `modules/guarding/` + `apps/hook_app.py` + tests — the `StopFailure` report
- [x] `shared/domain/rules/render_settings.py`, `runtime/settings/*.json` + tests — the pinned status line
- [x] `apps/statusline_app.py`, `apps/runner_app.py` + tests — the process and the wiring
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md`, `tests/uat/` — the deferred design gaps, the cases, the run

**Acceptance Criteria:**
- Given a session runs, then the status line runs `celestia-statusline` every 30 s, which writes `meter/<session_id>.json` atomically and prints `<display name> · $<cost> · ctx <%> · 5h <%>`; non-JSON input prints `—` and writes nothing.
- Given meter files exist, when each tick sums them, then `budget.json` holds cost per Role and per day in list-price USD with a local-midnight day, a new session id starts at $0, a reading that drops starts a new baseline and is logged, and readings older than 5 minutes do not move a guard.
- Given today's cost reaches 90 % of `budget_usd_per_day`, or a plan window reaches 90 %, then a new claim is refused with `CF408` or `CF409` and `budget.json` records the guard with the numbers behind it.
- Given today's cost reaches 100 %, then every Agent gets one `finish-step` notice and waits for the next day or the User.
- Given a `StopFailure` hook reports `rate_limit`, then the runner pauses all Agents until the earliest `resets_at`, never records a crash, and resumes them through `control.resume` after it.

## Design Notes

**The meter pass.** Each reading is cumulative per session, so the day's spend is `cost_usd - baseline` per
session. A baseline is the reading when the runner first saw the session ($0), when the local day turned
(the first reading of the day, at most 30 s late), or when a reading dropped (logged). Baselines persist in
`registry/meter.json`, because a restart that forgot them would lose today's spend.

**Guards.** The plan windows come from fresh readings (≤ 5 min), and the pass keeps the last window it saw
when a status line reports none — except a window whose `resets_at` has passed, which no longer describes
the current limit. The spend always counts: money spent is spent, even when the session that spent it is
gone. `rate-limited` outranks the spend guards, because it is an active stop rather than a forecast.

**Two facts, one rule.** `spend_guard` and `claim_refusal` share the same thresholds; `claim_refusal` answers
the design's order (paused `CF410`, budget `CF408`, plan `CF409`) and is the only thing Story 4.2 has to
call. It returns the code as a string because `shared/domain/` owns no `ErrorCode` (`utils/` sits outside it).

**Why the pause and resume are commands.** The `metering` module may not import another module's use case
(D18), so it sends `PauseFactoryCommand` and `ResumeFactoryCommand`; the `control` module handles them with
the Story 1.14 use cases, which grew `PauseTerms` (scope, reason, notice) so a plan-limit pause says why in
`control.json` and in the notice, and keeps its request id apart from a User pause in the same minute.

**The status line is its own process.** It builds `WriteMeterReadingUseCase` and two stores only: pulling the
runner's record store in would import `jsonschema` and slow every 30 s refresh. `MeteringController` therefore
holds the runner's two entries (tick, `hook.stop-failure`), and the status line is the module's third entry
through the app, as `modules.md` already says ("the status line app registers `metering` (`statusline` and
`WriteMeterReadingUseCase` only)").

**The settings pin.** `statusLine` was not in any Role template, so no session ever ran a status line: the
templates now carry the command and `refreshInterval: 30`, and `broken_pins` refuses a rendered file without
them, exactly like the hooks. `control.start` writes `bin/celestia-statusline` before the launch, beside
`bin/celestia`.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-1.15-*.md`, run folder `tests/uat/run/2026-11-01-04`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 463 files already formatted
- `uv run --no-project --with ruff ruff check`: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1449 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-04`):**
- TC-1.15-01 PASS: a real status-line JSON printed `Albedo · $3.41 · ctx 22 · 5h 37.5` and wrote one
  `meter/<session_id>.json` with cost, model, context %, both plan windows and the cache tokens, no temp
  file left; `not json` printed `—` and wrote nothing; a second refresh replaced the one file.
- TC-1.15-02 PASS: the tick wrote `10.0 9.0 {'dev': 9.0, 'review-lead': 0.0} claims-stopped`, then
  `10.0 {'dev': 9.0, 'review-lead': 1.0} steps-stopped` with one `budget.json` notice per Agent; after a
  drop the day read `1.0 {'dev': 0.0, 'review-lead': 1.0} normal` with one "the meter reading dropped"
  line in the runner log; a six-minute-old 99 % window moved nothing (`normal 37.5`).
- TC-1.15-03 PASS: the real `celestia-hook stop-failure` exited 0 with no output, `control.json` recorded
  the rate-limit pause with its reason, `budget.json` recorded `rate-limited` with the reset, every Agent
  got one notice, the session stayed registered with no `session.ended`, and the tick after the reset
  cleared the pause and wrote the resume notice.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 11 findings — high 0, medium 1, low 9, maybe-false 1
- findings:
  - `[medium]` `[defer]` The 5-minute rule governs the plan windows only; the spend counts every reading of the day. AD-13 says "ignored for the guards" without that split. Recorded in `deferred-work.md`; the class docstring carries the mechanism.
  - `[low]` `[patch]` `_window` took a `five_hour: bool` flag; it takes a `pick` callable now, so no reader has to decode the flag.
  - `[low]` `[patch]` `StatusLinePresenter.to_data` was built and never called; removed.
  - `[low]` `[patch]` `_save_state` read `registry/meter.json` a second time on every tick; it compares with the state the pass already read.
  - `[low]` `[patch]` The no-reset rate-limit branch asked the claim rule for `CF409`, so a budget also at 90 % hid the window state. It reads the windows, and a wait with no window at all no longer ends on absence of evidence.
  - `[low]` `[patch]` `_command_handlers` returned `list[object]`; it names the five handler types.
  - `[low]` `[patch]` The UAT's verification commands matched `"ref": "budget.json"` with spaces while the store writes compact JSON; the cases now match the records they assert.
  - `[low]` `[reject]` `metering/usecases/notices.py` repeats eight lines of `control/usecases/notices.py` — a module may not import another module's use-case helper (D18), and the two differ in `ref`, the dedup answer and the return.
  - `[low]` `[reject]` `StartFactoryUseCase` takes two shim repositories instead of a list — a list would change the shape for every caller to save one constructor line.
  - `[low]` `[reject]` `budget.json` is not rewritten when nothing changed although the canon calls the runner its writer "every meter pass" — deferred as a design gap: a faithful write per 5 s tick adds about 17,000 archived versions a day, and nothing reads `updated_at` as freshness.
  - `[maybe-false]` `[defer]` The rate-limit words live in `metering` and the pause defaults in `control` — one "reasons" home would couple the two modules; the command carries the words as data, which is what the bus is for.

## Auto Run Result

Status: in-review. The change is uncommitted: `AGENTS.md` and this run's instructions forbid the agent to
commit, so the leader reviews the diff and commits.

Summary: the `metering` module, the status line app and its pinned `statusLine` setting, `budget.json` with
its guard, the claim rule `CF408`/`CF409`/`CF410`, the 100 % finish-step notice, and a `StopFailure`
`rate_limit` that pauses through the Story 1.14 pause path and resumes through its resume path.

Files changed:
- `shared/domain/constants/limits.py` — new: the two shares and the 5-minute reading age.
- `shared/domain/enums/budget_guard.py` — new: the four guard values of `budget.schema.json`.
- `shared/domain/entities/meter.py` — new: reading, window, baseline, state.
- `shared/domain/entities/budget.py` — new: the `budget.json` document.
- `shared/domain/rules/budget_guard.py` — new: `claim_refusal`, `spend_guard`.
- `shared/domain/rules/status_line.py` — new: the status-line mapping.
- `shared/domain/repositories/meter_repository.py`, `meter_state_repository.py` — new interfaces.
- `shared/files/repositories/file_meter_repository.py`, `json_meter_state_repository.py` — new stores.
- `shared/domain/types/factory_home.py` — `meter`, `meter_state_file`.
- `shared/domain/rules/render_settings.py` — the `statusLine` pin.
- `shared/files/repositories/file_cli_shim_repository.py` — `STATUSLINE_SHIM`.
- `modules/metering/` — new: controller, module, three use cases, notices, presenter, requests, response.
- `modules/control/usecases/pause_factory_usecase.py` — `PauseTerms` and the reason/notice it carries.
- `modules/control/usecases/start_factory_usecase.py` — installs the status-line shim.
- `modules/control/commands/` — new: `PauseFactoryCommand`, `ResumeFactoryCommand` and their handlers.
- `modules/guarding/` — `ReportStopFailureUseCase`, the controller entry, the report event.
- `modules/guarding/guarding_module.py`, `apps/hook_app.py` — the `stop-failure` event.
- `runtime/settings/<role>.json` — the `statusLine` block in the five templates.
- `apps/statusline_app.py` — new: the status line process.
- `apps/runner_app.py` — the metering controller, the shared pause/resume use cases, the second shim.
- Tests: `test_meter.py`, `test_budget.py`, `test_budget_guard.py`, `test_status_line.py`,
  `test_file_meter_repository.py`, `test_json_meter_state_repository.py`,
  `test_write_meter_reading_usecase.py`, `test_sum_meters_usecase.py`,
  `test_handle_rate_limit_usecase.py`, `test_metering_controller.py`, `test_statusline_app.py`,
  `test_report_stop_failure_usecase.py`, `test_factory_commands.py`, plus the `FakeMeters`/`FakeBaselines`
  fakes and the updated settings, start and runner tests.
- `.ai-aftifacts/implementation-artifacts/deferred-work.md` — the five deferred design gaps.

Residual risks: the claim path that would answer `CF408`/`CF409` is Story 4.2, so only the rule and
`budget.json`'s guard are built; the per-Story cost ledger (`cost.reading`, `cost.summary`) is Story 4.2/4.4;
`meter/<session_id>.state.json` and `quiet_baseline_cost_usd` are Story 1.18; `budget.json` `updated_at`
moves only when a pass changes something.
