---
title: 'Story 1.14: Pause, resume, hold and stop'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '56122fa36501e80d7bd50bde4f168dc6cdbfb355'
deferred:
  - summary: >-
      The stop's progress lives in `registry/stop.json`, a runner-only file AD-1 does not name.
    evidence: |-
      `control.json` cannot hold it (06-data-modeling `control.schema.json` has `additionalProperties: false`) and `.factory/` holds the committed record class. A `bmad-correct-course` pass should name the file in AD-1 and `shared-domain.md`, or extend the control schema.
    location: >- # optional — file:line or component
      runtime/celestia/shared/files/repositories/json_stop_repository.py
    severity: medium
  - summary: >-
      A second `celestia stop` restarts the 180 s final-save clock and re-sends idempotent notices.
    evidence: |-
      The design names no rule for a stop during a stop; the notices carry one request id per session, so only the wait restarts.
    location: >- # optional — file:line or component
      runtime/celestia/modules/control/usecases/stop_factory_usecase.py
    severity: low
  - summary: >-
      `agent.final-save` mints a `request_id` in the CLI when stdin carries none, while the design gives that id to the Agent.
    evidence: |-
      The socket contract still requires the field. If the field must never be minted, the fix is one branch in `_final_save`.
    location: >- # optional — file:line or component
      runtime/celestia/apps/cli_app.py
    severity: low (unverified)
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/user-control.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/macos-host.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The User cannot pause, resume, hold or stop the Factory. A pause changes nothing, `hold` is read but never written, and a stop has no sequence: a session would die with no final save, and the launchd job would come back.

**Approach:** `control.pause`, `resume`, `hold` and `stop` over the socket, plus `celestia` commands and the User's `factory` skill. Pause and resume write `control.json`, release or take `caffeinate` at once, and send a `notice` item to every registered Agent. Stop starts a per-session shutdown recorded in runner state and advanced by the `tick`, so the one worker thread never waits; the CLI polls `control.status` and then boots the launchd job out.

## Boundaries & Constraints

**Always:** D18 layers. `shared/domain/` stays standard-library only. Every `kill`, `launchctl` and tmux call sits behind a `shared/domain/apis/` interface, faked in unit tests. `control.json` keeps the design schema. A pause is the gate `CF410` reads. The stop answers at once; the tick sends `shutdown` → SIGTERM after `celestia final-save` or `FINAL_SAVE_TIMEOUT` 180 s → SIGKILL after `SHUTDOWN_GRACE` 10 s → kill leftover children → remove the registry entry → `session.ended` (`stop`) → `control.status` answers `stopped` → the CLI boots the job out.

**Never:** A claim pipeline or `can_claim` (Story 4.2), a wake step 4 resume (Story 1.12 deferral), the full final save, `status` wording (Story 1.16), a macOS notification, a change to the wake ladder, a hand-edited `_bmad/`, `epics.md` or design file.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Pause | `control.pause`, two Agents registered | `control.json` `paused: true`, `paused_at`, `pause_reason`; one `notice` each; `caffeinate` released in the same call; answer `state: paused` | power failure: logged, pause still ok |
| Resume | `control.resume` | `paused: false`, no `paused_at`; one `notice` each; `hold_awake(runner pid)`; answer `state: running` | power failure: logged |
| Hold on | `control.hold` `{agent_id: review-lead, hold: true}` | `holds: ["review-lead"]`; answer names its display name | unknown Agent: `CF102` |
| Hold by display name | `agent_id: Neuvillette` | the same hold on `review-lead` | no Term Set/session: `CF102` |
| Hold off | `--off` → `hold: false` | the id leaves `holds` | N/A |
| Stop, fast save | two sessions, one calls `agent.final-save` | that session gets SIGTERM on the next tick, the other at 180 s | N/A |
| Stop, no save | no `agent.final-save` | SIGTERM after 180 s, a missed-save line in the runner log, `final_save: false` | N/A |
| Stop, dead child | SIGKILL leaves children | each leftover child gets SIGKILL | a gone pid: ignored |
| Stop ends | every session done | `session.ended` (`stop`), registry entry removed, `control.status` `state: stopped` | N/A |
| Stop, runner restart | record exists, runner restarts | the next tick continues from the record | N/A |
| Stop, refresh | session killed, window dead | the refresh resumes nothing | N/A |
| No session | `control.pause`/`stop`, empty registry | the state is written, no notice sent | N/A |

</frozen-after-approval>

## Code Map

- `shared/domain/entities/control.py` — add `paused_at`, `pause_reason`, `to_document(now)`; `is_held` stays
- `shared/domain/entities/shutdown.py` — new `ShutdownPhase` (`notice`, `term`, `done`), `SessionShutdown`, `Shutdown`; `from_document`/`to_document` for `registry/stop.json`
- `shared/domain/repositories/stop_repository.py` — new `StopRepository`: `read()`, `save(shutdown)`, `clear()`
- `shared/domain/repositories/registry_repository.py` + `shared/files/repositories/json_registry_repository.py` — add `remove(agent_id)`
- `shared/domain/apis/process_api.py` — new `ProcessApi`: `terminate(pid)`, `kill(pid)`, `children(pid)`
- `shared/api/impl/posix_process_api.py` — new `PosixProcessApi`: `os.kill` and `ps -A -o pid=,ppid=`
- `shared/domain/apis/launchd_api.py` + `shared/api/impl/macos_launchd_api.py` — add `bootout(label)`
- `shared/files/repositories/json_stop_repository.py` — new `JsonStopRepository` over `registry/stop.json`
- `shared/domain/types/factory_home.py` — `stop_file`
- `shared/domain/constants/timings.py` — `STOP_WAIT` (CLI wait), `STOP_POLL_SECONDS`
- `modules/control/usecases/pause_factory_usecase.py`, `resume_factory_usecase.py`, `set_hold_usecase.py`, `stop_factory_usecase.py` — new; `usecases/notices.py` writes one notice and sends `WakeAgentCommand`
- `modules/control/models/requests/` — `pause_factory_request.py`, `resume_factory_request.py`, `stop_factory_request.py`, `set_hold_request.py`
- `modules/control/usecases/get_status_usecase.py`, `models/presenters/factory_status_presenter.py` — `stopped` state; `of(state, …)`
- `modules/control/usecases/start_factory_usecase.py` — clears the stop record
- `modules/control/control_controller.py`, `control_module.py` — four methods
- `modules/sessions/usecases/advance_stop_usecase.py` — new, the tick step
- `modules/sessions/usecases/confirm_final_save_usecase.py` + request + presenter — new
- `modules/sessions/usecases/refresh_session_status_usecase.py` — no resume while a stop is recorded
- `modules/sessions/sessions_controller.py`, `sessions_module.py` — `agent.final-save`, `sessions.stop-sessions`
- `shared/transports/cli/runner_commands.py` — `runner_label`, `stop(...)` with the status poll and the bootout
- `apps/cli_app.py` — `pause`, `resume`, `stop`, `hold`, `final-save`
- `apps/runner_app.py` — `OutsideCalls.process`, the stop repository, the new use cases
- `skills/factory/SKILL.md` — new User skill, the `user-control.md` table
- Reuse: `JsonSnapshotRepository` (`control.json`), `JsonlRecordRepository`, `CommandBus`, `WakeAgentCommand`, `HealthProblemRepository`, `MacosPowerApi.release_awake`

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/entities/shutdown.py`, `control.py`, `shared/files/repositories/json_stop_repository.py` + tests — the document round trip, the control document with and without a pause
- [x] `shared/domain/apis/process_api.py`, `shared/api/impl/posix_process_api.py` + test — the two signals, `children`, a gone pid
- [x] `shared/domain/apis/launchd_api.py`, `shared/api/impl/macos_launchd_api.py` + test — `bootout` argv, its failure, a missing job
- [x] `shared/domain/repositories/registry_repository.py`, `json_registry_repository.py` + test — `remove`
- [x] `modules/control/` use cases, requests, presenter, controller, module + tests — pause, resume, hold, stop, status
- [x] `modules/sessions/` use cases, controller, module + tests — advance, final save, refresh skip
- [x] `shared/transports/cli/runner_commands.py`, `apps/cli_app.py` + test — the four commands, `--json`, the poll, the bootout
- [x] `apps/runner_app.py` + test — wiring, one tick of a stop
- [x] `skills/factory/SKILL.md` — the mapping table, plain summary as is
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md`, `tests/uat/` — the `CF410` deferral, the cases, the run

**Acceptance Criteria:**
- Given the Factory runs, when `celestia pause` answers, then `control.json` holds `paused: true` and every registered Agent has one `notice` in its inbox, and `caffeinate` is released before the answer.
- Given the Factory is paused, when `celestia resume` answers, then `paused` is false, each Agent has a `notice`, and the runner holds `caffeinate` again.
- Given `celestia hold <id or display name>` then that id is in `holds`; with `--off` it is gone; an unknown Agent is `CF102`.
- Given `celestia stop`, then every session gets a `shutdown` notice, each is SIGTERMed after its `celestia final-save` or 180 s and SIGKILLed 10 s later, `session.ended` (`stop`) is written, `control.status` answers `stopped`, and the CLI boots the launchd job out.
- Given `skills/factory/SKILL.md`, then it maps the seven User phrases to the CLI commands of `user-control.md` and prints the summary unchanged.

## Design Notes

`control.json` cannot hold the stop progress: its design schema has `additionalProperties: false`. AD-1 names no vessel, so the stop lives in `registry/stop.json`, beside `registry/sessions.json`: runner-only state that survives a runner restart, outside the committed `.factory/`. `control.status` reads it with the same file reads it already does.

`stopping` is not a `control.status` `state` value in the design, so status answers `running` with a "Stopping" summary while the sequence runs and `stopped` once it ends; `celestia stop` polls that and then boots the job out. `control.stop` answers at once because the one worker thread must stay free to serve `agent.final-save` and `control.status`.

All sessions get the notice at once and each has its own deadline: "after its `celestia final-save` call or 180 s" is per session, so a shared phase per session is enough. The stop entry runs before the refresh on the same tick, and the refresh keeps every status while a stop is recorded, so a killed pane is never read as a crash and resumed.

The SIGKILL leaves a dead pane behind, so the step closes that session's window last, with the `window_id` of its registry entry (`04-egress-api/tmux.md`, the "Stop window" row). It goes after `session.ended` and the registry removal, and no tmux answer can fail the step, because the record is already written: a window the User closed answers `False` and logs one debug line, and any other tmux failure logs a warning. The tmux answers stay in `TmuxCliApi`, which is why `TmuxApi.kill_window` answers a boolean instead of raising for a gone window.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-1.14-*.md`, run folder `tests/uat/run/2026-11-01-02`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 463 files already formatted
- `uv run --no-project --with ruff ruff check`: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1457 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-02`):**
- TC-1.14-01 PASS: `celestia pause` recorded `paused: true`, `paused_at` and `pause_reason: "User asked"`, wrote one `notice` per Agent, released `caffeinate`, exit 0; `celestia resume` cleared the pause, wrote a second notice and held `caffeinate -i -m -s -w <runner pid>`.
- TC-1.14-02 PASS: `hold Neuvillette` set `review-lead`, `hold po --json` set `po`, `--off` cleared each, and `hold nobody` answered `CF102` with exit 2.
- TC-1.14-03 PASS: three `shutdown` notices; the session that called `celestia final-save` was SIGTERMed one tick later and ended with `final_save: true`; the two that never saved were SIGTERMed at 180 s and ended with `final_save: false` plus a missed-save line; `celestia stop` printed `Stopped.` with exit 0 and unloaded the launchd job.
- TC-1.14-04 PASS: `skills/factory/SKILL.md` carries the eight mapping rows, names the CLI and forbids the socket, and says to show the summary as it is.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 12 findings — high 0, medium 1, low 9, false 1, maybe-false 1
- findings:
  - `[medium]` `[defer]` The stop's progress is recorded in `registry/stop.json`, a file AD-1 and `shared-domain.md` do not name — `control.json` has a closed schema (`additionalProperties: false`) and `.factory/` holds committed records, so no design vessel exists. Recorded in `deferred-work.md` for a `bmad-correct-course` pass.
  - `[low]` `[patch]` `advance_stop_usecase._end` removed the registry entry before appending `session.ended`, so an append the schema refused lost the record and the next tick silently finished the step — the UAT found this with a non-UUID session id. The record is now appended first, then the entry removed.
  - `[low]` `[patch]` `STOP_WAIT` was `180 s + 10 s + 2 ticks`, exactly the worst case when both deadlines land just after a tick — now three ticks (205 s), with the mechanism in the comment.
  - `[low]` `[patch]` `notices.py` declared a second `CONTROL = "control.json"` beside `control_file.CONTROL` — it imports the one constant.
  - `[low]` `[patch]` `advance_stop_usecase` dropped a step whose registry entry had vanished without a trace — it now logs a warning, because the session's end record cannot be recovered.
  - `[low]` `[patch]` A test took an unused `tmp_path` and a test double carried an unused `to_dict`.
  - `[low]` `[reject]` Three "takes no field" request classes repeat `from_params` — every use case in this repo owns one `{action}_request.py`; a shared class would break that convention for six lines each.
  - `[low]` `[reject]` `_moment`/`_date` repeat between `entities/control.py` and `entities/shutdown.py` — two private date helpers; a shared home would add a third file for four uses across two entities.
  - `[low]` `[reject]` A notice that fails to append leaves the Factory paused with a failed answer — the state is the half that matters, the re-wake covers a lost wake, and a retry with the same minute is idempotent.
  - `[low]` `[defer]` A second `celestia stop` restarts the 180 s clock and re-sends idempotent notices — the design names no rule for a stop during a stop; a restarted wait is the reading a second stop suggests.
  - `[false]` `[reject]` `control.status` answers `running` while a stop runs, so a reader may think the Factory is idle — the summary says `Stopping.` and the CLI polls the `state` value only; the design enumerates `running|paused|stopped` for that field.
  - `[maybe-false]` `[defer]` `agent.final-save` mints a `request_id` in the CLI when stdin carries none, while the design gives that id to the Agent. If the socket contract must refuse a minted id, the fix is one branch in `_final_save`; the socket still requires the field, so the Agent path is unchanged. If true, its grade would be low.

### 2026-11-01 — follow-up pass (leader review finding)

- verdicts: 1 finding — high 0, medium 1, low 0, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` `04-egress-api/tmux.md` has a "Stop window" row (`StopSessionCommand` kills the window after the session ended), but the stop sequence left the dead pane behind, so every stop collected one window and the next `control.start` opened a second one with the same name — `advance_stop_usecase._end` now calls `TmuxApi.kill_window(entry.window_id)` after `session.ended` and the registry removal, `TmuxApi.kill_window` answers `False` for a window that is already gone (the tmux phrasing stays in `TmuxCliApi`), a gone window logs one debug line, any other tmux failure logs a warning, and the step finishes either way. Tests: the use case kills the entry's window id, a gone window and a refused kill still finish the step, the transport answers `True`/`False`/`CF999`, and a runner tick closes the window.

## Auto Run Result

Status: in-review. The change is uncommitted: `AGENTS.md` and this run's instructions forbid the agent to commit, so the leader reviews the diff and commits.

Summary: `control.pause`, `resume`, `hold` and `stop` over the socket with their `celestia` commands; pause and resume write `control.json`, release or take `caffeinate` at once and send a `notice` to every registered Agent; `stop` answers at once and the `tick` runs the per-session shutdown (notice → final save or 180 s → SIGTERM → SIGKILL after 10 s → leftover children → `session.ended` → registry entry removed), `control.status` answers `stopped`, and `celestia stop` then boots the launchd job out; `skills/factory/SKILL.md` gives the User the mapping.

Files changed:
- `shared/domain/entities/shutdown.py` — new: the stop record, its phases, its document.
- `shared/domain/entities/control.py` — `paused_at`, `pause_reason`, `to_document`.
- `shared/domain/repositories/stop_repository.py`, `shared/files/repositories/json_stop_repository.py` — new: `registry/stop.json`.
- `shared/domain/repositories/registry_repository.py`, `json_registry_repository.py` — `remove(agent_id)`.
- `shared/domain/apis/process_api.py`, `shared/api/impl/posix_process_api.py` — new: SIGTERM, SIGKILL, children.
- `shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py` — `kill_window` answers a boolean, so a window that is already gone is no failure.
- `shared/domain/apis/launchd_api.py`, `shared/api/impl/macos_launchd_api.py` — `bootout(label)`.
- `shared/domain/types/factory_home.py` — `stop_file`.
- `shared/domain/constants/timings.py` — `STOP_WAIT`, `STOP_POLL_SECONDS`.
- `modules/control/usecases/` — `pause_factory_usecase.py`, `resume_factory_usecase.py`, `set_hold_usecase.py`, `stop_factory_usecase.py`, `control_file.py`, `notices.py`.
- `modules/control/models/requests/` — the four new requests.
- `modules/control/models/presenters/factory_status_presenter.py` — `of(state, …)`.
- `modules/control/usecases/get_status_usecase.py` — `stopping`/`stopped`.
- `modules/control/usecases/start_factory_usecase.py` — clears the stop record.
- `modules/control/usecases/watch_power_usecase.py` — reads `control.json` through the shared helper.
- `modules/control/control_controller.py`, `control_module.py` — the four methods.
- `modules/sessions/usecases/advance_stop_usecase.py` — new: the tick step.
- `modules/sessions/usecases/confirm_final_save_usecase.py`, request, presenter — new: `agent.final-save`.
- `modules/sessions/usecases/refresh_session_status_usecase.py` — no resume while stopping.
- `modules/sessions/sessions_controller.py`, `sessions_module.py` — `agent.final-save`, `sessions.stop-sessions`.
- `shared/transports/cli/runner_commands.py` — `runner_label`, `stop` with the status poll and the bootout.
- `apps/cli_app.py` — `pause`, `resume`, `stop`, `hold`, `final-save`.
- `apps/runner_app.py` — `OutsideCalls.process`, the stop store, the new use cases.
- `skills/factory/SKILL.md` — new: the User's skill.
- `installer/test_install.mjs` — the fake package root writes its `skills/factory` over the one now shipped.
- Tests: `test_shutdown.py`, `test_control.py`, `test_json_stop_repository.py`, `test_posix_process_api.py`, `test_macos_launchd_api.py`, `test_json_registry_repository.py`, `test_pause_factory_usecase.py`, `test_resume_factory_usecase.py`, `test_set_hold_usecase.py`, `test_stop_factory_usecase.py`, `test_advance_stop_usecase.py`, `test_confirm_final_save_usecase.py`, `test_refresh_session_status_usecase.py`, `test_control_controller.py`, `test_control_module.py`, `test_sessions_module.py`, `test_cli_app.py`, `test_runner_app.py`, plus the `FakeStops`/`FakeProcess` fakes.

Review findings: no review subagent was available in this harness, so the pass above is a self-review over the diff. Patches applied: five. A later leader review found one more medium gap — the stop left each session's tmux window with a dead pane — patched in the follow-up pass above, so six patches in total. Deferred: three (the `registry/stop.json` design gap, a second stop restarting the clock, the CLI-minted final-save id). Rejected: four `low` and one `false`.

Residual risks: the pause gate `CF410` has no reader until Story 4.2's claim path; `control.status` still says `Running.` while paused (Story 1.16); wake rung 4 stays unbuilt although `epics.md` Story 1.12 names this Story for it; a tmux that refuses `kill-window` leaves one dead pane behind, with the warning in the runner log and no effect on the stop.
