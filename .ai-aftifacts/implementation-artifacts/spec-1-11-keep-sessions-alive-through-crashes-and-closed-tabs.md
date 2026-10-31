---
title: 'Story 1.11: Keep sessions alive through crashes and closed tabs'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '8701c388ef6fc63793212ff3f006527b6e766b61'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/claude-cli.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/tmux.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The runner never looks at its sessions after launch. A `claude` that crashed, a tab the User closed, or a `waiting` session all stay `starting` in the registry forever, and nothing resumes them.

**Approach:** The `sessions` module gains `RefreshSessionStatusUseCase` on the `tick` timer. Each tick matches registry pids against `claude agents --json` and the tmux windows: a live session takes the Agent's status (`waiting` becomes `blocked`, never woken), a missing window is recorded `window-closed` and a dead pane `crash`, then the session is resumed with the same launch command. A crash inside 10 s is retried once, then reported as a health problem; two failures of `claude agents --json` also open one.

## Boundaries & Constraints

**Always:** D18 layers. `shared/domain/rules/session_health.py` decides from plain inputs; the use case reads the registry, `ClaudeCliApi`, `TmuxApi` and `RecordRepository` and sends `LaunchSessionCommand`. Never wake a session, never start tmux or `claude` from a test. A tick that fails never stops the next tick.

**Decisions (2026-10-31):**
- Resume reuses `LaunchSessionCommand` with `resume_session_id` set, so the flags, settings, env and lock of a start apply unchanged. A session without a transcript starts fresh (design `claude-cli.md:43-45`), which replaces its registry entry.
- The worktree of a resumable session is `home.work/<role>` for the five shared Roles; the first prompt is the existing `first_prompt` rule. Lab worktrees arrive in Epic 4.
- A live pid wins over a missing window: a `claude` that outlived its tab is left alone, because killing it is Story 1.14.
- Status is written from `claude agents --json` every tick, so `blocked` clears by itself when the Agent goes `idle` or `busy`. Only `waiting` is mapped to `blocked`.
- Crash retry state is in memory, keyed by the fixed Agent id (a resume without a transcript starts a new session id, so a session-keyed budget would reset every tick), and dies with the runner: one retry per Agent per runner process. A restart adopts or resumes cleanly, which is a fresh budget.
- Two `claude agents --json` failures in a row open health problem `claude-agents`; the next good call closes it. The first failure changes nothing.
- `LAUNCH_CRASH_WINDOW` 10 s and `AGENTS_FAILURES_BEFORE_PROBLEM` 2 go in `shared/domain/constants/timings.py`; the health key is `claude-agents` (design leaves both open; proposal records them).
- The tick runs from runner start whether or not the config is good; a bad config has its own `config` problem and the tick keeps the last status.
- Design deltas go in `sprint-change-proposal-2026-10-31-session-recovery-contract.md`.

**Never:** waking an Agent, `send-keys`, doorbell, messaging socket, final save, stop or hold, sleep recovery (Story 1.13), Lab sessions, a new `CF` code.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Live idle | session pid is live, `status: idle` | registry `idle`, no record, no launch | N/A |
| Live busy | `status: busy` | registry `busy`, no launch | N/A |
| Waiting | `status: waiting` | registry `blocked`, never woken | N/A |
| Blocked clears | was `blocked`, now `idle` | registry `idle` | N/A |
| Closed tab | window id not in tmux, pid gone | `session.ended` `window-closed`, resume | N/A |
| Dead pane | window listed `pane_dead: 1` | `session.ended` `crash`, resume | N/A |
| Live process, no window | pid live, window gone | registry follows the Agent, no resume | N/A |
| Missing window, no record of the process | pane gone, no agents entry | `window-closed`, resume once | N/A |
| Early crash | process ended within 10 s of `started_at` | one retry; a second early crash opens the health problem and stops retrying | health `claude-agents` |
| Late crash | process ended after 10 s | resume, no health problem | N/A |
| Agents fails once | call raises `CF999` | last status kept, nothing written | N/A |
| Agents fails twice | two ticks in a row | `claude-agents` problem opened; statuses kept | health |
| Agents recovers | good call after a failure | problem removed, statuses written | N/A |
| Resume refused | handler answers `CF602`/`CF603` | log, next tick retries | logged |
| Runner restart | registry holds live and dead sessions | live adopted, dead resumed on the first tick | N/A |

</frozen-after-approval>

## Code Map

- `shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py` -- add `windows() -> list[TmuxWindowState]`; `list-windows -t factory -F '#{window_id} #{pane_pid} #{pane_dead}'`; no session means `[]`
- `shared/domain/types/tmux_window_state.py` -- new; `window_id`, `pane_pid`, `pane_dead`
- `shared/domain/types/session_verdict.py` -- new; `kind` (`live`, `window-closed`, `crash`, `keep`), `status`, `end_reason`
- `shared/domain/rules/session_health.py` -- new; `verdict_for(entry, agents, windows, crashes) -> SessionVerdict`; `is_early_crash(started_at, now, window)`
- `shared/domain/constants/timings.py` -- `LAUNCH_CRASH_WINDOW` 10 s, `AGENTS_FAILURES_BEFORE_PROBLEM` 2 (test table)
- `modules/sessions/usecases/refresh_session_status_usecase.py` + `models/requests/refresh_sessions_request.py`, `models/responses/tick_response.py` -- new; reads registry, marks blocked, writes `session.ended`, kills a dead window, sends `LaunchSessionCommand` through the `CommandBus`, owns the failure counter and the health problem
- `modules/sessions/sessions_module.py` -- new; `timer_entries(tick)` returns `{"sessions.refresh-status": lambda: use_case.execute(RefreshSessionsRequest())}`, because a timer entry takes no argument
- `apps/runner_app.py` -- build the use case over the one `JsonlRecordRepository` that `LaunchSessionHandler` also holds; register the tick entry (`entries["tick"]`), keep it on a bad config
- Reuse: `LaunchSessionCommand`, `CommandBus`, `Record.create`, `first_prompt`, `ClaudeConfigRepository.has_transcript`, `JsonHealthProblemRepository`, `JsonRegistryRepository.save`
- Do not touch: `LaunchSessionHandler` flow, `StartFactoryUseCase`, `guarding`/`observing`, settings templates.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/rules/session_health.py` + test -- table per matrix row, crash window boundary at exactly 10 s
- [x] `shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py` + test -- `windows()` argv, empty session, dead pane parse
- [x] `modules/sessions/usecases/refresh_session_status_usecase.py` + tests -- live/waiting/resume paths, retry once, health problem, no wake
- [x] `modules/sessions/sessions_module.py` + test -- the tick entry name and callable
- [x] `apps/runner_app.py` + test -- tick entry registered at build, one tick resumes a dead session end to end
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-session-recovery-contract.md`

**Acceptance Criteria:**
- Given a registry entry whose window is gone and a `claude agents --json` with no entry for its pid, when the tick runs, then `agents/<id>/sessions.jsonl` gains one `session.ended` with `end_reason: window-closed` and the bus receives one `LaunchSessionCommand` with that session id.
- Given a registry entry with `status: waiting` and a live pid, when the tick runs, then the saved entry reads `blocked` and no `send-keys`, doorbell or launch happens.
- Given two consecutive `agents()` failures, when the second tick ends, then `registry/health.json` holds `claude-agents` and every status is unchanged.
- Given a session that ended 5 s after its `started_at`, when the tick runs twice with the resumed session ending again, then the first tick resumes it and the second opens `claude-agents` and sends no third launch.

## Implementation Notes

- Crash retry budget: one per fixed Agent id per runner process, not per session id. A resume without a
  transcript starts a fresh session id, so a session-keyed budget would restart on every tick and break
  AC 4. Once spent, the budget is final for the runner: a later end is recorded and never resumed, whatever
  `started_at` says, and only a live session past the window clears it.
- `session.ended` request id is `runner:session:<session-id>:end:<marker>`: unique per launch and stable
  across ticks, so a repeated tick returns the first record instead of `CF104`.
- `claude-agents` holds two causes (the failed Agent list, and a session stopped after its retry). It stays
  open while a session stays stopped and closes on the first tick with neither cause.
- `windows()` calls `list-windows` itself and answers `[]` only for tmux's own "no server running" or
  "can't find session"/"no such session" answers; every other failure raises `CF999`. A window the pane
  still runs, with no Agent entry, is `keep`: no end, no resume, no wake.
- `sessions_module.timer_entries` registers the use case without a `SessionsController`: that controller
  arrives with the RPC entries of Stories 1.12 and 1.14. Proposal §4.7 records it.
- Tick statuses are saved only when they change, so an idle Factory writes no registry file every 5 s.

### Files

- New: `shared/domain/types/tmux_window_state.py`, `shared/domain/types/session_verdict.py`,
  `shared/domain/rules/session_health.py`, `modules/sessions/models/{requests,responses}/`,
  `modules/sessions/usecases/refresh_session_status_usecase.py`, `modules/sessions/sessions_module.py`
- Changed: `shared/domain/constants/timings.py`, `shared/domain/apis/tmux_api.py`,
  `shared/api/impl/tmux_cli_api.py`, `apps/runner_app.py`
- Tests: `shared/domain/rules/test_session_health.py`, `shared/api/impl/test_tmux_cli_api.py`,
  `modules/sessions/usecases/test_refresh_session_status_usecase.py`,
  `modules/sessions/test_sessions_module.py`, `shared/domain/constants/test_timings.py`,
  `apps/test_runner_app.py`

- Review round 1 (2026-10-31): a spent retry is final for the runner process (only a live session past the window clears it); `windows()` answers `[]` only for tmux's own no-session answers and raises `CF999` otherwise; the crash path kills the dead window first; a Lab Role is skipped; one record store serves the launch and the tick; a failing registry, window list or single entry keeps the tick going; the proposal points at `_catalog.json` and records the deferred pane tail and DM notice.

## Spec Change Log

## Review Triage Log

| Id | Layer | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| BH-1 | blind, edge, verification-gap | The retry budget is popped once the crash window passes, so a stopped session resumes again and `claude-agents` closes | high | patch (G1) | `refresh_session_status_usecase.py:171-174` pops; `session_health.py:40-42` stops only while `is_early_crash(entry.started_at, now)`; a stopped entry keeps its old `started_at`, so tick 3 resumes it |
| BH-2 | blind, edge, verification-gap | `windows()` answers `[]` when tmux itself fails, so one hung tmux ends and resumes every session | high | patch (G2) | `tmux_cli_api.py:29-33` swallows every `FactoryError`; `windows()` returns `[]`, and `_end_reason` reads a missing window as `window-closed` |
| BH-3 | blind, edge | `FakeRecords` ignores the request-id contract, so no test shows the `session.ended` idempotency it relies on | medium | patch (G3) | `jsonl_record_repository.py:70-76` returns the first record on identical content and raises `CF104` on different fields; the fake always appends |
| BH-4 | blind, edge | One raising entry or a registry read failure aborts the whole tick | medium | patch (G4) | No per-entry guard around `verdict_for`/`_end`/`_resume`, and `registry.sessions()` may raise on a corrupt file |
| BH-5 | blind | The use case builds a second `JsonlRecordRepository`, so two request-id indexes diverge | medium | patch (G5) | `runner_app.py:238-240` inline repo; `_launch_session_handler` builds its own at `:298`; `jsonl_record_repository.py:44-46` keeps the index in memory |
| BH-6 | blind | The dead window is never killed, so `factory` keeps one dead window per crash | medium | patch (G6) | `LaunchSessionHandler` only opens windows; nothing calls `kill_window` on the crash path |
| BH-7 | blind | A Lab Role resumes into `work/<role>`, which is not its worktree | medium | patch (G7) | `refresh_session_status_usecase.py:151` has no `SHARED_ROLES` check; `claude-cli.md:30` |
| BH-8 | blind | `SessionVerdict.end_reason` is `str` while `EndReason` exists unused, and it duplicates `kind` | low | patch | `session_verdict.py:18-20`, `session_health.py:16` |
| BH-9 | blind | `WAITING`/`AGENT_STATUSES` literals repeat the enum | low | reject | One guarded mapping reads clearer than an enum round-trip; the table test pins every value |
| BH-10 | blind | No use-case test for `keep`, for pid-not-name matching, or for the problem closing when a stopped session resumes | medium | patch (G3) | The pure table covers `keep`; the use case never runs it |
| BH-11 | blind | Proposal §4.6 points at a generated `.md` | medium | patch (G8) | `designs/tools/README.md:9`: `render_records.py` writes that file from `_catalog.json`; AGENTS.md forbids the edit |
| BH-12 | blind | Proposal §4.3 drops "reads the window's last lines" and "the DM is told" without a note | medium | patch (G9) | No `capture-pane` or `MessagingApi` call exists; the rows lost both behaviours silently |
| BH-13 | blind | Proposal §4.4 drops `#{window_name}` without the reason | low | patch (G9) | `_window_state` splits on whitespace and needs exactly three fields; a name with a space would break it |
| BH-14 | blind | `deferred-work.md` still says Story 1.11 owns the crash window, and the accepted holes are unrecorded | medium | patch (G10) | `deferred-work.md:36-37`; no entries for the pane tail, the DM notice, the in-memory budget, the Lab cwd |
| BH-15 | blind | Sprint status says `in-progress` while the spec says `in-review` | low | reject | Step 5 sets the status after this review; the two agree from that point |
| BH-16 | blind | The spec Code Map describes `timer_entries` and the launch wiring differently from the code | low | patch (G11) | `sessions_module.py` wraps the call in a lambda; the use case dispatches through the bus |
| BH-17 | blind | The epic context names `CF601` for a state worktree that is not ready | false | reject | The statement matches the code, which raises `RUNNER_UNAVAILABLE`; the code choice belongs to Story 1.10 |
| BH-18 | blind | `TickResponse` docstring says `statuses_kept` means only the Agent list failed | low | patch | The config path sets it too, with `checked=0` |
| EH-1 | edge | Same as BH-1 | high | patch (G1) | Same root cause |
| EH-2 | edge | Same as BH-2 | high | patch (G2) | Same root cause |
| EH-3 | edge | Same as BH-3 | medium | patch (G3) | Same root cause |
| EH-4 | edge | Same as BH-4, plus a tmux failure aborting the tick | medium | patch (G4) | Same root cause |
| EH-5 | edge | A resume refused with a code other than `CF602`/`CF603` retries for ever with no health signal | low | reject | Every refusal is logged each tick, and Story 1.16's status shows the health list; a counter is a new behaviour no AC asks for |
| EH-6 | edge | A corrupt `sessions.json` fails the tick every 5 s | medium | patch (G4) | Same guard as BH-4 |
| EH-7 | edge | Same as BH-1, stated as a claim | high | patch (G1) | Same root cause |
| VG-1 | verification-gap | The `has-session` failure hop of `windows()` is unobserved, and the code answers `[]` where the spec says `CF999` | medium | patch (G2) | Pre-verified: both behaviours leave the suite green |
| VG-2 | verification gap (other) | Same as BH-1, with a probe over the repo's own fakes | high | patch (G1) | Pre-verified: tick 3 resumes and the problem closes |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass

**Results (2026-10-31, after review round 1):**
- `ruff format --check`: 303 files already formatted
- `ruff check`: all checks passed
- `pytest`: 1004 passed
- `node --test "installer/**/test_*.mjs"`: 25 passed

**Covered by test:**
- matrix rows of `session_health` (14 cases) and the 10 s boundary at exactly 10 s
- `windows()` argv, empty session, dead pane, and `CF999` on a broken line
- use case: live idle, `waiting` → `blocked` with no command, blocked clears, `window-closed` and `crash`
  records, fresh start with no transcript, retry once then `claude-agents`, retry charged to the Agent,
  one and two Agent-list failures, recovery, refused resume retried, bad config keeps statuses
- module: entry name `sessions.refresh-status` and its callable
- runner: tick entry on a missing config, one tick ends and resumes a dead session end to end,
  `registry/health.json` holds `claude-agents` after two failed Agent lists

**Not covered:** a live tmux server and a real `claude` (needs the User's Mac and is the smoke test's job),
Runner restart adoption end to end (no test builds two runners over one registry; the first tick path is
tested), and `claude agents --json` field drift.
