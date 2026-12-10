# Build plan: Story 9.23 — One blocked or deaf session, one restart, one question

**Approved by the build leader, 2026-12-09.** Checks pass against `epics.md:2758-2780`, AD-1, AD-26,
`obligations.md` "The sweep" step 3, `P_HEALTH.schema.json`, the configuration rows, probes 2–3 and D4 (changed:
the runner restarts). Leader decisions: **Q1** key the owner Escalation `owner:<owner>` with the open-issue check;
**Q2** a later overdue row comments on the open issue (still one issue); **Q3** the restart count resets when the
session proves healthy; **Q4** the restart limit opens the owner Escalation, as AC 4 says; **Q5** yes,
`session_environment.py` is in scope — AC 1 needs the survey variable exported, not only in settings `env`.
The probe-driven survey control (`feedbackSurveyRate: 1`) replaces the spec's failed-turn pass condition.

Source: `spec-9-23-one-blocked-or-deaf-session-one-restart-one-question.md` (status `ready-for-dev`).
ACs: `epics.md:2758-2780`. Requirements FR-17, FR-27. Spine AD-1 (`ARCHITECTURE-SPINE.md:128`) and AD-26.
Design: `09-story-pipeline/obligations.md:62-99`, `P_HEALTH.schema.json:26-38`,
`01-project-structure/configuration.md:111-113,157`, `01-project-structure/modules.md:98,108`,
`designs/README.md:248` D31. Proposal 4.5, 10.2 (N2, N5), 10.4 D4 (changed).
Probes: `probe-report-2026-12-08-epic-9-followup.md` probes 2 and 3.

## Baseline

- The code read for this plan is `27155907`, the tip of
  `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`. That tree holds 9.21's `_escalate`,
  `claim_wait_min`, `plan_wait_min`, `plan:` rows and the raised `read_obligation_logs`.
- `HEAD` is `eca5bebb` on `feat/epic-9-reliability`. It holds 9.27 but **not** 9.21. Its
  `sweep_obligations_usecase.py` and `config.py` are older than `27155907`. Do not build 9.23 on `HEAD`
  alone.
- Build branch: cut from the merge of `27155907` (9.21) and `eaf52f60` (9.27) into
  `feat/epic-9-reliability`. 9.27 adds the `PermissionRequest` hook to the seven settings files; it does
  not change the `env` blocks this Story edits.
- No product file is dirty in the working tree. The planning artifacts and UAT evidence are dirty; do not
  include them in a product commit.
- The design is already amended for D31 and AD-1. **No design file needs an edit for this Story.**

## Drift check

Every `file:line` the spec cites, against `27155907`.

| Spec cite | Current | Symbol, or the quoted line | Verdict |
| --- | --- | --- | --- |
| `epics.md:2758-2780` | 2758-2780 | Story 9.23, four ACs | OK |
| `ARCHITECTURE-SPINE.md:128` | 128 | "a session blocked on a pane prompt, or deaf to its wakes while `idle`, for `blocked_session_restart_min` is restarted by the runner (`end_reason: signal-restart`), inside the Profile restart limits and the `hold` flag, at most `session_restart_cap` times" | OK |
| `obligations.md:76-90` | 76-90 | "A session that cannot act"; the two causes, the cap, one Escalation at the cap | OK |
| `obligations.md` "The sweep" step 3 | 71-74 | "An owner has at most one open Escalation: a later overdue row of the same owner is added to that question, not asked again." | OK |
| `P_HEALTH.schema.json` `deaf-session`, `blocked-session` | 31, 36 | both in the `check` enum | OK |
| `configuration.md` `deaf_wake_min` 10, `blocked_session_restart_min` 10, `session_restart_cap` 2 | 111-113 | all three rows, exact defaults | OK |
| `configuration.md` survey row | 157 | `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY` = `1`, "also in `--settings` `env`" | OK |
| `modules.md:98` `RestartOnSignalUseCase` | 98 | "also restarts a session in `blocked-session` or `deaf-session` ... at the limit, one Escalation names the cause (D31)" | OK |
| `modules.md:108` `WakeAgentCommand` | 108 | "A wake that stays unproven ... writes one `deaf-session` health problem naming the session and its last proven wake (D31)" | OK |
| `designs/README.md` D31 | 248 | the full D31 row | OK |
| `wake_agent_handler.py:40-46` | 39-47 | `@dataclass class WakeState`; fields `wake_id, rung, item_ids, sent_at` | OK (end +1) |
| `wake_agent_handler.py:124-127` | 124-127 | `if state is not None and state.item_ids != item_ids: ... self._states.pop` | OK |
| `wake_agent_handler.py:131-145` | 130-146 | `wake_id = ...`; `start = ...`; `if start == len(RUNGS): pop`; `logger.warning("... reached no rung")` at **145** | OK |
| `restart_on_signal_usecase.py:124-140` | 124-140 | `_add_due`; `if entry.status is not SessionStatus.IDLE: continue` at **130** | OK |
| `restart_on_signal_usecase.py:121` | 121 | `self._write(lambda: self._health.add(RESTART_PROBLEM, message, ...))` | OK |
| `health_digest.py:36` | 36 | `BLOCKED_SESSION = "blocked-session"` | OK |
| `health_digest.py:135-139` | 135-139 | the `blocked` / `waiting` loop | OK |
| `sweep_obligations_usecase.py:153-186` | **174-207** | `_escalate`; `request_id = request_key(row.key, "escalation")` at **175**; options at 196-200; recommendation at **201** | **DRIFT** (start +21, end +21) |
| `github_watch.py:186-200` | 186-200 | `reply_item`; `"to": answered_by(opener)` at **194** | OK |
| `github_watch.py:32` | 32 | `REPLY_HINT = "The User replied on Escalation issue {issue}..."` | OK |
| `control.py:35-50` | 35-52 | `from_document`; `holds`; `is_held` at 66-68 | OK |
| `config.py:33-47` | **32-51** | `TimeoutSettings`; fields 36-51; no `deaf_wake_min`, `blocked_session_restart_min`, `session_restart_cap` | **DRIFT** (end +4, fields missing) |
| `operations-director.json:30-40` | 30-40 | `env` block; no survey key | OK |
| `designs/05-claude-code-integration/settings/dev.settings.json` | 32 | `"CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1"` | OK |
| `session_environment.py:42-54` | 42-54 | the `environment` dict; no survey key | OK |
| `runtime/celestia/shared/config/schemas/factory-config.schema.json` | 186-201 | all three timeout keys already present | OK |
| Probe 2, probe report 174-206 | 174-206 | the control form with `feedbackSurveyRate: 1`; `--settings` `env` is not exported to `ps eww` | OK |
| Probe 3, probe report 260-273 | 260-273 | the bell reaches the transcript only at a turn boundary; a failing turn holds the line | OK |

### Claims the code contradicts, or cannot support

1. **The spec's `_escalate` cite is stale.** Post-9.21 it is `sweep_obligations_usecase.py:174-207`.
   The key is still per row: `request_key(row.key, "escalation")` (`:175`). The question, options and
   recommendation at `:178-203` are row-shaped.
2. **No `deaf-session` writer exists.** `WakeAgentHandler` has no `HealthProblemRepository`; its state is
   `WakeState` without a first-seen time (`wake_agent_handler.py:39-47`), and a wake that lands but is
   never proven keeps the same state forever, so the "reached no rung" warning repeats every tick
   (`:145`). `FakeConfig` in the test has no `timeouts` (`test_wake_agent_handler.py:50-60`).
3. **The restart use case cannot see a blocked session.** `_add_due` skips every non-`IDLE` entry at
   `:130`. It has no `ControlState`, no stuck clock and no `session_restart_cap`.
4. **A health key is reported as `health-problem`, not as its own check.** `recorded_problems`
   (`health_digest.py:310-322`) turns every key that is not a dependency or obligation key into
   `Problem(HEALTH_PROBLEM, key, message)`. A `deaf-session:<agent>` key therefore never reaches
   `P_HEALTH` as `deaf-session` without a mapping.
5. **The UAT's `ps eww` check cannot pass from the settings `env` alone.** Probe 2 measured that Claude
   Code applies `--settings` `env` inside the process and does not export it (`probe-report:183-206`).
   Scenario 1 of `TC-9.23-01` reads `ps eww`.
6. **`answered_by("runner")` always answers the DM.** `escalation.py:70-76`;
   `watch_github_usecase.py:176` calls it. The owner is not in `Escalation`
   (`shared/domain/entities/escalation.py:9-34`), so an obligation answer cannot reach its owner.
7. **The three settings keys exist in both config schemas but not in `TimeoutSettings`.** A
   `factory.toml` that sets one raises `TypeError` at `load_config.py:242` today.
8. **The literal owner key has a lifetime flaw.** `request_key(f"owner:{row.owner}", "escalation")` is
   constant for the Factory life. Once the first owner issue is answered or closed, a later episode
   reuses the record and can never open a new question. Task 7 adds an episode segment and an open-issue
   check (Q1).

## Tasks

Ordered; each names its AC and its contract.

### 1. AC 1 — the survey is off, in settings and in the process env

- `runtime/settings/{architect,delivery-manager,dev,operations-director,po,review-lead,validator}.json`,
  in each `env` block after `"CLAUDE_CODE_RETRY_WATCHDOG": "1"`:
  `"CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1"`. Keep 9.27's `PermissionRequest` hook.
- `runtime/celestia/shared/domain/rules/session_environment.py:42-54`: add the same key to the
  `environment` dict beside `CLAUDE_CODE_RETRY_WATCHDOG`. This is the probe-driven addition: the UAT
  reads the process env, and Claude Code does not export a `--settings` `env` block.
- `runtime/celestia/shared/domain/rules/test_render_settings.py`: add
  `test_should_disable_the_feedback_survey_when_any_role_settings_render`, parametrized over
  `TEMPLATES.glob("*.json")`, asserting `result["env"]["CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY"] == "1"`.
- `runtime/celestia/shared/domain/rules/test_session_environment.py`: add
  `test_should_put_the_feedback_survey_off_in_the_agent_environment_when_a_role_session_starts`.
- Contract: `epics.md:2767-2768`, `configuration.md:157`, D31, probe 2.

### 2. AC 2 and AC 3 — the three waits in `TimeoutSettings`

- `runtime/celestia/shared/domain/entities/config.py:36-51`: append
  `deaf_wake_min: int = 10`, `blocked_session_restart_min: int = 10`,
  `session_restart_cap: int = 2`.
- `runtime/celestia/shared/domain/entities/test_config.py:341-358`: extend `_obligation_waits` with the
  three fields and update both expected tuples.
- `runtime/celestia/shared/config/test_load_config.py`: add
  `test_should_read_the_three_stuck_session_waits_when_timeouts_set_them`, appending
  `deaf_wake_min = 4`, `blocked_session_restart_min = 5`, `session_restart_cap = 3` and asserting
  `(4, 5, 3)`.
- No schema change: both copies already hold the keys (`factory-config.schema.json:186-201`). No
  `load_config.py` change: `TimeoutSettings(**timeouts)` at `:242` picks the fields up.
- Contract: `configuration.md:111-113`, `obligations.md:95-99`, D31.

### 3. AC 2 — a `deaf-session` key reports as the `deaf-session` check

- `runtime/celestia/shared/domain/rules/health_digest.py`:
  - add `DEAF_SESSION = "deaf-session"` beside `BLOCKED_SESSION` (`:36`);
  - add `DEAF_SESSION_KEY = "deaf-session:"` and `RESTART_LIMIT_KEY = "session-restart-limit:"` beside
    `DEPENDENCY_KEY` (`:38`);
  - in `recorded_problems` (`:310-322`), map a `DEAF_SESSION_KEY` problem to
    `Problem(DEAF_SESSION, agent_id, message)` and exclude it from the generic `HEALTH_PROBLEM` branch.
    Keep `RESTART_LIMIT_KEY` on the generic branch so the DM sees it as a health problem.
- `runtime/celestia/shared/domain/rules/test_health_digest.py`: add
  `test_should_report_a_deaf_session_problem_as_the_deaf_session_check`.
- Contract: `P_HEALTH.schema.json:36`, `obligations.md:82,87`, D31.

### 4. AC 2 — one `deaf-session` problem, one log per wake, a proven wake clears it

- `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py`:
  - `WakeState` (`:39-47`) gains `first_sent_at: datetime`.
  - `__init__` gains `health: HealthProblemRepository` after `doorbell` and keeps these memory maps:
    `_started: dict[str, tuple[frozenset[str], datetime]]` (the first-seen time carried across the
    "start again" pop), `_last_proven: dict[str, str]`, `_reported: set[str]` (the one health write per
    deaf cycle) and `_no_rung_logged: set[str]`.
  - `execute`: after `waiting` is read and `may_wake` allows a wake, compute
    `first_sent_at = state.first_sent_at if state is not None else self._started.get(agent, (item_ids, now))[1]`
    when `item_ids` match; drop `_started` and `_reported` when the item set changes (`:124-127`) or when
    nothing waits (`:111-113`).
  - When `status is IDLE` and `now - first_sent_at >= deaf_wake_min`, call
    `health.add(f"{DEAF_SESSION_KEY}{entry.agent_id}", message, now)` once per cycle
    (`_reported`). Message: `f"{entry.agent_id} is idle; its wake {last} is still unproven after
    {minutes} minutes"`, where `last = _last_proven.get(agent, "none")`. Wrap `OSError`/`FactoryError`
    in a warning, as `restart_on_signal_usecase.py:228-232` does.
  - `_done` (`:148-151`) sets `_last_proven[agent] = state.wake_id` when a state was proven and calls
    `health.remove(f"{DEAF_SESSION_KEY}{agent}")`; also drop `_started`, `_reported`, `_no_rung_logged`.
  - On `start == len(RUNGS)` (`:132-139`), store `(state.item_ids, state.first_sent_at)` in `_started`
    before popping, so the next wake for the same items keeps the clock.
  - At `:145`, log only when `wake_id not in self._no_rung_logged`; add the id. Clear the set on proof
    or a new cycle.
  - Read `deaf_wake_min` from `self._config.load().factory.timeouts`; a config fault keeps the default
    10 and logs, never raises.
- `runtime/celestia/apps/runner_app.py:1010-1020`: pass `health` to `WakeAgentHandler` after
  `FileDoorbell(...)`.
- Tests in `test_wake_agent_handler.py`: extend `_handler` with a `FakeHealth` and
  `FakeSnapshots`; make `FakeConfig.Factory` hold `timeouts=TimeoutSettings()`.
  First red test:
  `test_should_write_one_deaf_session_problem_when_the_dm_bell_stays_unproven_for_deaf_wake_min`
  (socket refused, bell lands, keys shut by a draft; advance `deaf_wake_min`). Then
  `test_should_clear_the_deaf_session_problem_when_a_wake_is_proven`,
  `test_should_log_reached_no_rung_once_per_wake_when_the_keys_rung_stays_shut`,
  `test_should_keep_the_deaf_clock_when_the_last_rung_starts_the_wake_again`,
  `test_should_clear_the_deaf_clock_when_other_items_wait`.
- Contract: `epics.md:2770-2771`, `obligations.md:82`, `modules.md:108`, D31.

### 5. AC 3 — the pure stuck-session decision

- `runtime/celestia/shared/domain/rules/restart_limits.py`:
  - add `BLOCKED_SESSION`/`DEAF_SESSION` imports from `health_digest.py` (no cycle: `health_digest`
    does not import `restart_limits`);
  - add
    `stuck_cause(entry: Session, deaf_agents: frozenset[str]) -> str | None`: `DEAF_SESSION` when the
    entry is `IDLE` and its id is in `deaf_agents`; `BLOCKED_SESSION` when the status is `BLOCKED` or
    `WAITING`; else `None`;
  - add `stuck_due(onset: datetime, now: datetime, minutes: int) -> bool`, `now - onset >=
    timedelta(minutes=minutes)`.
- `runtime/celestia/shared/domain/rules/test_restart_limits.py`: add
  `test_should_name_the_deaf_cause_when_the_idle_session_has_the_problem`,
  `test_should_name_the_blocked_cause_when_the_session_waits_on_a_prompt`,
  `test_should_answer_no_cause_when_the_session_is_idle_and_not_deaf`,
  `test_should_answer_due_at_the_minute_when_the_onset_is_old_enough`.
- Contract: `obligations.md:81-82`, `restart_limits.py:10`; D18 keeps it pure.

### 6. AC 3 — the runner restarts a stuck session

- `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py`:
  - constructor gains `snapshots: SnapshotRepository` after `health`;
  - new memory maps: `_stuck_since: dict[str, datetime]`, `_stuck_restarts: dict[str, int]`,
    `_last_restart_at: dict[str, datetime]`, `_limit_written: set[str]`;
  - `_add_due` (`:124-140`): build `deaf_agents` from `self._health.problems()` keys that start
    `DEAF_SESSION_KEY` (a health read fault logs and counts as no deaf agent); for each entry:
    - skip when a step already exists (`:128-129`, unchanged);
    - `cause = stuck_cause(entry, deaf_agents)`; when `cause` is not `None`, set
      `onset = self._stuck_since.setdefault(entry.agent_id, problem.since if deaf else now)`;
      when not due (`stuck_due`), continue;
    - read the control state (`control.json` through `snapshots`); a pause or `is_held(agent_id)`
      skips the entry and logs a debug line;
    - when `self._stuck_restarts.get(agent, 0) >= session_restart_cap`: write exactly one
      `f"{RESTART_LIMIT_KEY}{agent}"` health problem, with
      `f"{agent}: the runner restarted it {cap} times; the last at {ISO}; the restart limit is
      reached ({cause})"`, and continue;
    - otherwise `reason = restart_reason(...) or SIGNAL_RESTART`; create the step with
      `_with_step` (`:142-160`); increment `_stuck_restarts` only when `restart_reason(...)` answered
      `None` (a deploy restart is not a stuck restart); reset `_stuck_since[agent] = now` so the next
      stuck cycle waits `blocked_session_restart_min` again; record `_last_restart_at[agent] = now`;
    - when `cause` is `None`, keep the existing `IDLE` filter and `restart_reason` path.
  - A healthy entry (`cause is None` and `IDLE`) drops `_stuck_since` and `_limit_written`; it removes
    a stale `RESTART_LIMIT_KEY` problem. Do not reset `_stuck_restarts` inside one Factory start.
  - `end_reason` is `SIGNAL_RESTART` for the stuck cause, `RUNTIME_UPDATE` when the deploy outranks it.
    `Relaunch(entry.role, entry.session_id, entry.holdout_read)` is unchanged, so `--resume <session
    id>` is the existing `relaunch_command` path (`relaunch.py:30-44`).
- `runtime/celestia/apps/runner_app.py:621-631`: pass `snapshots` (the same object the wake handler
  uses) to `RestartOnSignalUseCase`.
- Tests in `test_restart_on_signal_usecase.py`: `_target` gains a `FakeSnapshots` and an advancing
  clock. First red:
  `test_should_restart_the_od_when_it_waited_on_a_prompt_for_blocked_session_restart_min`; then
  `test_should_restart_a_deaf_idle_session_when_its_problem_lasts_blocked_session_restart_min`,
  `test_should_not_restart_a_stuck_session_when_the_factory_holds`,
  `test_should_resume_the_same_session_id_when_a_stuck_session_restarts`,
  `test_should_write_one_restart_limit_problem_when_the_cap_is_reached`,
  `test_should_not_count_a_runtime_update_restart_as_a_stuck_restart`,
  `test_should_clear_the_stuck_clock_when_the_session_is_idle_again`,
  `test_should_not_restart_a_stuck_session_when_the_factory_is_paused`.
- Contract: `epics.md:2773-2775`, AD-1 `:128`, `obligations.md:84-88`, `modules.md:98`, D31.

### 7. AC 4 — one escalation per owner, with the cause

- `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py`:
  - `execute` (`:87-122`) keeps the `obligations` list and passes it to `_act`/`_escalate`; it reads
    `self._problems()` once before the loop and builds:
    `deaf_agents`, `limit_markers` (keys start `RESTART_LIMIT_KEY`), `blocked_agents` (registry status
    `BLOCKED`/`WAITING`), `login_agents` (keys start `"claude-login:"`, for 9.28);
  - `_escalate` (`:174-207`) becomes owner-shaped:
    - group `rows = [candidate for candidate in obligations if candidate.owner == row.owner and
      candidate.key in escalating]`, sorted by key; the first (`episode`) is stable;
    - `episode` is the first 12 characters of the first grouped row key (or the marker `since` reduced
      to `YYYY-MM-DDTHH`); `request_id = request_key(f"owner:{row.owner}:{episode}", "escalation")`
      stays readable, so the open check and the reply route can read the owner;
    - open check: read `escalations_from(logs["escalations.jsonl"])` and skip when any escalation with
      `is_open` and the request id prefix `runner:obligation:owner:{owner}:` exists; this is the
      "at most one open" rule and replaces the row-only `find_by_request_id` guard;
    - question names every grouped row's key and the cause:
      `f"{display} has {n} overdue row(s): {', '.join(row.key ...)}. The runner knows the cause:
      {cause}. How should the Factory go on?"`; a marker-only question names the session and cause;
    - cause: `deaf-session` when any of the owner's sessions is in `deaf_agents`; `blocked-session` when
      any is in `blocked_agents`; `claude-login` when the key exists; else `None`;
    - options drop `"Restart the owner's session"` (no Role command exists): use
      `("Ring the owner again and keep waiting", "Park the Story")`. With a cause, the first option is
      `"Keep waiting for the runner's restart"`;
    - recommendation:
      - limit reached: `f"The runner restarted {display} {count} times; the last at {time}; the
        restart limit is reached ({cause})."`
      - cause without the limit: `f"The runner restarts {display} when a session is {cause}; restart
        {self._stuck_restarts.get(agent, 0)} of {cap}."`
      - no cause: `f"Ring {display} again and keep waiting: {attempt} rings got no outcome."`
  - marker-only trigger: for each limit marker whose owner has no escalation action this pass, call
    `_escalate` with a synthetic owner row; the open check makes it one issue with a row-triggered one.
  - `_write_overdue` (`:157-172`) stays per row, so each row records its own `obligation.overdue`
    `action: escalation` even when only one issue opens.
- `runtime/celestia/apps/runner_app.py:665-677`: no constructor change.
- Tests in `test_sweep_obligations_usecase.py`: first red
  `test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items`; then
  `test_should_name_deaf_session_as_the_cause_when_the_owner_is_deaf`,
  `test_should_open_the_owner_escalation_when_the_restart_limit_is_reached`,
  `test_should_open_no_second_owner_escalation_when_another_row_is_overdue`,
  `test_should_open_a_new_owner_escalation_when_the_first_is_closed`.
- Contract: `epics.md:2777-2779`, `obligations.md:71-74,85-88`, D31.

### 8. AC 4 — the answer reaches the owner

- `runtime/celestia/shared/domain/entities/escalation.py`: add `request_id: str = ""` to the dataclass
  (after `help_id`, with a default so existing construction is unchanged) and set it from
  `opened.request_id` in `of` (`:45-66`).
- `runtime/celestia/shared/domain/rules/escalation.py`: add
  `OWNER_ESCALATION_KEY = "runner:obligation:owner:"` and
  `reply_target(opener: str, request_id: str) -> str`: when the request id starts with the prefix,
  return `request_id.removeprefix(prefix).split(":", 1)[0]` (owner ids hold no colon); otherwise
  `answered_by(opener)`.
- `runtime/celestia/shared/domain/rules/github_watch.py:186-200`: `reply_item` gains
  `request_id: str = ""`; `"to": reply_target(opener, request_id)`. The summary keeps
  `REPLY_HINT.format(issue=issue)` (`:32`), so the item names the issue. No new item kind.
- `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:176`: pass
  `escalation.request_id` to `_append_item`/`reply_item`; `_append_item` gains the parameter and passes
  it on. The wake goes to that reader (already `openers[reader]`).
- Tests: `test_should_send_the_reply_to_the_row_owner_when_the_escalation_is_an_obligation_escalation`
  in `test_github_watch.py`; `test_should_read_the_owner_from_the_obligation_request_key` in
  `test_escalation.py`; `test_should_write_the_owner_item_when_the_user_answers_an_obligation_escalation`
  in `test_watch_github_usecase.py`; extend `test_escalation.py` entity test for `request_id`.
- Contract: `epics.md:2779`, `github_watch.py:32`, D21.

### 9. Gates, the UAT case and the records

- Four gates in order (AGENTS.md 9), then `TC-9.23-01` on `factory-lab` (AGENTS.md 15), then record the
  result in the Story spec's `## Verification` and the Story report. Do not edit this plan.
- `tests/uat/testcases/TC-9.23-01-...md`: keep Scenario 1's `ps eww` check (it now passes through
  `session_environment.py`). Add one line to Scenario 1 or the harness gate that the survey probe used
  the `feedbackSurveyRate: 1` control, not the spec's failed-turn form (Q5). Keep Scenarios 2-4 as they
  are; Scenario 2 already depends on 9.27's hook being off or absent.
- Do not run the full suite while the 9.21 and 9.27 branches are not merged into the build branch.

## The `deaf-session` detection

- The clock starts at the first rung that landed for a wake and its item set. It stays with the same
  item set through a "start again" pop (`start == len(RUNGS)`) and through a wake id change. A different
  item set starts a new clock.
- The problem is written once per cycle, when the session is `IDLE` and
  `now - first_sent_at >= deaf_wake_min`, with subject `agent_id` and a message naming the last wake
  the handler proved (`_last_proven`). The key is `deaf-session:<agent_id>`, so `health.add` updates one
  row and keeps its `since`.
- A proven wake, no waiting items, or a changed item set removes the key and clears the maps. A runner
  restart loses the handler memory; the next cycle starts the clock again, which delays detection by at
  most `deaf_wake_min` (accepted in the spec's Layers).
- The "reached no rung" warning is once per wake id. A wake that lands and stays unproven keeps the same
  id, so the warning does not repeat every tick.
- The digest reports the key as `P_HEALTH` check `deaf-session` through `recorded_problems`
  (Task 3). The restart use case reads the same key as its cause and does not depend on the digest
  cadence.
- The doorbell timing from probe 3 is accepted: a line waits for the running turn to end. A session
  whose turns keep failing is not `IDLE`, so this check does not blame it; the restart is the cure when
  it next stands idle.

## The restart cause

- Cause: `deaf-session` for an `IDLE` entry with the health key; `blocked-session` for status `blocked`
  or `waiting`; else the existing `runtime-update` / Profile `signal-restart` causes.
- Onset: the health key's `since` for deaf; the first tick the use case saw the blocked status for
  blocked; reset to `now` after every stuck restart, so two restarts are `blocked_session_restart_min`
  apart.
- Gate: `ControlState` from `control.json`. A pause or `is_held(agent_id)` skips the restart and does
  not count it. An unreadable control file counts as running and logs, as the wake handler does.
- Cap: `session_restart_cap` per session per Factory start, in memory. A deploy restart does not count.
  At the cap the use case writes one `session-restart-limit:<agent>` health problem and opens no step.
- Step: the existing shutdown order (`AdvanceStopUseCase`: notice, final save, SIGTERM, SIGKILL) with
  `end_reason: signal-restart`. The existing relaunch uses `Relaunch(role, session_id, holdout_read)`;
  `relaunch_command` resumes the same session id when its transcript exists. A stuck session cannot
  save; the save wait ends it, as the 2026-12-08-02 stop did.
- The restarted Agent boots with its Role skill, reads its inbox and decides. That is session health,
  not routing (AD-26).

## The one-Escalation-per-owner rule

- The sweep groups the owner's rows that are due for an escalation into one question. The request id
  carries the owner and a stable episode (the first row key, or the marker `since`).
- The open check reads `escalations.jsonl` and skips when the owner already has an open obligation
  escalation. The existing `OpenEscalationUseCase.find_issue` still recovers an issue opened before its
  record landed.
- Each grouped row still writes its own `obligation.overdue` `action: escalation`, keyed by the row, so
  a replay writes nothing twice.
- A later row that becomes overdue while the question is open adds no second issue (Q2: it is not
  commented onto the issue in this build). A closed question with the same rows does not reopen; a new
  episode after the close opens a new question (Q1).
- A marker-only restart-limit owner gets the same owner key, so a row-triggered escalation and the
  limit marker produce one issue.

### Cause names and recommendation text

| Cause | Question fragment | Recommendation |
| --- | --- | --- |
| `blocked-session` | `"The session is blocked on a pane prompt."` | no cap: `"The runner restarts <name> after <n> minutes when a session is blocked-session; restart <k> of <cap>."` |
| `deaf-session` | `"The session is idle and its wakes stay unproven."` | no cap: `"The runner restarts <name> when a session is deaf-session; restart <k> of <cap>."` |
| `claude-login` (9.28) | `"Claude Code is logged out."` | `"The runner paused the Factory; run celestia login."` |
| any cause, cap reached | the same fragment | `"The runner restarted <name> <cap> times; the last at <ISO>; the restart limit is reached (<cause>)."` |
| no cause | none | `"Ring <name> again and keep waiting: <n> rings got no outcome."` |

The question always names every grouped row key. The options drop `"Restart the owner's session"`,
because no Role command can restart one session; the runner already owns the restart.

## First failing test per AC, and the spec map

Spec map, verbatim, plus the plan's additions.

| AC | Test | File | Red today |
| --- | --- | --- | --- |
| 1 | `test_should_disable_the_feedback_survey_when_any_role_settings_render` | `shared/domain/rules/test_render_settings.py` | no `env` key in any shipped template |
| 1 | `test_should_put_the_feedback_survey_off_in_the_agent_environment_when_a_role_session_starts` | `shared/domain/rules/test_session_environment.py` | no key in the process env; UAT Scenario 1 gets `0` |
| 1 | `test_should_read_the_survey_line_as_a_draft_when_it_shows` | `shared/domain/rules/test_prompt_draft.py` | passes today; pins why AC 1 is needed |
| 2 | `test_should_write_one_deaf_session_problem_when_the_dm_bell_stays_unproven_for_deaf_wake_min` | `modules/sessions/commands/handlers/test_wake_agent_handler.py` | the handler has no health repository and no `first_sent_at` |
| 2 | `test_should_clear_the_deaf_session_problem_when_a_wake_is_proven` | same | passes vacuously today; the counter-test after the first is green |
| 2 | `test_should_log_reached_no_rung_once_per_wake_when_the_keys_rung_stays_shut` | same | `:145` logs on every tick |
| 2 | `test_should_keep_the_deaf_clock_when_the_last_rung_starts_the_wake_again` | same | the pop at `:133` loses the first-seen time |
| 2 | `test_should_clear_the_deaf_clock_when_other_items_wait` | same | no clock exists |
| 2 | `test_should_report_a_deaf_session_problem_as_the_deaf_session_check` | `shared/domain/rules/test_health_digest.py` | `recorded_problems` answers `health-problem` |
| 3 | `test_should_restart_the_od_when_it_waited_on_a_prompt_for_blocked_session_restart_min` | `modules/sessions/usecases/test_restart_on_signal_usecase.py` | `:130` skips a non-`IDLE` entry; no step |
| 3 | `test_should_restart_a_deaf_idle_session_when_its_problem_lasts_blocked_session_restart_min` | same | no deaf cause |
| 3 | `test_should_not_restart_a_stuck_session_when_the_factory_holds` | same | passes vacuously today; guard against a restart that ignores `hold` |
| 3 | `test_should_resume_the_same_session_id_when_a_stuck_session_restarts` | same | no stuck step exists |
| 3 | `test_should_write_one_restart_limit_problem_when_the_cap_is_reached` | same | no cap or marker |
| 3 | `test_should_not_count_a_runtime_update_restart_as_a_stuck_restart` | same | no counter |
| 3 | `test_should_clear_the_stuck_clock_when_the_session_is_idle_again` | same | no clock |
| 3 | `test_should_not_restart_a_stuck_session_when_the_factory_is_paused` | same | passes vacuously; guard |
| 3 | `test_should_name_the_deaf_cause_when_the_idle_session_has_the_problem`, `test_should_name_the_blocked_cause_when_the_session_waits_on_a_prompt`, `test_should_answer_due_at_the_minute_when_the_onset_is_old_enough` | `shared/domain/rules/test_restart_limits.py` | no helpers |
| 3 | `test_should_read_the_three_stuck_session_waits_when_timeouts_set_them`; `_obligation_waits` update | `shared/config/test_load_config.py`, `shared/domain/entities/test_config.py` | fields absent; a config that sets one raises `TypeError` |
| 4 | `test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items` | `modules/clocks/usecases/test_sweep_obligations_usecase.py` | one command per row (`:175`) |
| 4 | `test_should_name_deaf_session_as_the_cause_when_the_owner_is_deaf` | same | no cause; fixed recommendation at `:201` |
| 4 | `test_should_open_the_owner_escalation_when_the_restart_limit_is_reached` | same | no marker trigger |
| 4 | `test_should_open_no_second_owner_escalation_when_another_row_is_overdue` | same | one per row today |
| 4 | `test_should_open_a_new_owner_escalation_when_the_first_is_closed` | same | no open check / episode |
| 4 | `test_should_send_the_reply_to_the_row_owner_when_the_escalation_is_an_obligation_escalation` | `shared/domain/rules/test_github_watch.py` | `:194` answers `answered_by("runner")` = DM |
| 4 | `test_should_read_the_owner_from_the_obligation_request_key` | `shared/domain/rules/test_escalation.py` | no rule |
| 4 | `test_should_write_the_owner_item_when_the_user_answers_an_obligation_escalation` | `modules/observing/usecases/test_watch_github_usecase.py` | reader is the DM |

Tests the spec misses, all added above: the survey process-env test, the digest mapping test, the
"start again" deaf-clock test, the cap/marker test, the deploy-vs-stuck count test, the paused guard,
the owner-episode tests, and the watch-level owner route.

## The probe-driven fix to the spec's pass condition

- Spec probe 1 ("force one failed turn ... `grep -c` = `0`") cannot fail: a failed turn alone does not
  raise the survey. Probe 2 measured the survey at `feedbackSurveyRate: 1`; the control showed the line
  and the session with `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` showed none. The build records that
  control form in `## Verification`; AC 1's tests assert the setting, not the absence of a survey in an
  arbitrary run.
- Spec probe 2's pass condition ("both lines appear as user turns") stands. Probe 3 adds the timing:
  a line waits for the running turn to end, so a session whose turns keep failing is deaf for the
  length of each turn. The plan's AC 2 detection is `IDLE`-only; the AC 3 restart is the cure.
- Probe 2's second finding changes the UAT: `--settings` `env` is not exported. Task 1 adds the variable
  to `session_environment.py`; Scenario 1's `ps eww` check then passes. Keep the settings `env` entry
  too, because the design settings carry it.

## Proof each check can go red

- **Survey render.** Today `render_settings(template, ...)["env"]` has no
  `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY`; the assertion gets `None`.
- **Survey process env.** `session_environment(...)` at `:42-54` has no key; the test gets `KeyError`.
- **Deaf problem.** The handler constructor takes no health repository; the test cannot construct the
  target as written, and a health assertion gets `[]`. After the constructor is wired, the
  `first_sent_at` assertion still fails until Task 4.
- **One log.** With socket refused, bell landing and keys shut, `:145` writes the same warning on every
  call; `caplog` counts more than one.
- **Digest check.** `recorded_problems([HealthProblem("deaf-session:po", "...", NOW)])` answers
  `Problem("health-problem", "deaf-session:po", ...)`; the `deaf-session` assertion fails.
- **Blocked restart.** `_add_due` at `:130` `continue`s on a `BLOCKED` entry, so `_stop.read()` is
  `None` and zero steps exist.
- **Deaf restart.** `restart_reason` answers `None` for a fresh idle session, and no cause exists, so no
  step.
- **Hold / pause.** These pass today because nothing restarts a stuck session. They go red if the new
  path ignores `ControlState`.
- **Cap.** No `_stuck_restarts` or marker exists; the health list stays empty.
- **Config fields.** `TimeoutSettings(**{"deaf_wake_min": 3})` raises `TypeError` today; the loader
  test fails.
- **One escalation.** With three overdue rows of one owner, `_escalate` runs three times with three
  request ids; the test sees three commands, not one.
- **Cause.** Today's `recommendation` is the fixed `f"Restart the owner's session: ..."` at `:201`;
  no `deaf-session` text exists.
- **Reply owner.** `reply_item(..., opener="runner")` sends `to: delivery-manager`; the owner test gets
  the DM. The entity has no `request_id` today.
- **Passes today on purpose (guards):** the hold/pause tests, the "clear the problem" test and the
  digest mapping's negative cases only bite after the positive path is green. They are the
  counter-tests against an over-broad restart or an over-broad clear.

## Test plan

Use the repo's pinned commands. Targeted runs only until the Story gate.

| AC | Level | Command |
| --- | --- | --- |
| 1 | unit (settings, env, prompt) | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/domain/rules/test_render_settings.py runtime/celestia/shared/domain/rules/test_session_environment.py runtime/celestia/shared/domain/rules/test_prompt_draft.py -q` |
| 2 | unit (handler, digest) | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/modules/sessions/commands/handlers/test_wake_agent_handler.py runtime/celestia/shared/domain/rules/test_health_digest.py -q` |
| 3 | unit (restart, rules, config) | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/modules/sessions/usecases/test_restart_on_signal_usecase.py runtime/celestia/shared/domain/rules/test_restart_limits.py runtime/celestia/shared/domain/entities/test_config.py runtime/celestia/shared/config/test_load_config.py -q` |
| 4 | unit (sweep, rules, watch) | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py runtime/celestia/shared/domain/rules/test_github_watch.py runtime/celestia/shared/domain/rules/test_escalation.py runtime/celestia/shared/domain/entities/test_escalation.py runtime/celestia/modules/observing/usecases/test_watch_github_usecase.py -q` |
| all changed files | format and lint | `uv run --no-project --with ruff==0.17.3 ruff format --check`; `uv run --no-project --with ruff==0.17.3 ruff check` |
| all | Story gate, after 9.21 and 9.27 are merged | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`; `node --test "installer/**/test_*.mjs"` |
| UAT | live court on `factory-lab` | `tests/uat/testcases/TC-9.23-01-one-blocked-or-deaf-session-one-restart-one-question.md` |

Do not run the full suite before the branch merge. Do not run the UAT on the host.

## Contract check

- **No routing (AD-26).** The restart is session health; it moves no Story state and chooses no next
  Agent. The restarted Agent reads its inbox and decides. The Escalation still asks the User.
- **No new record kind.** The writes are `registry/health.json` keys (`deaf-session:<agent>`,
  `session-restart-limit:<agent>`), `inbox.item`, `obligation.overdue` and `escalation.*`. All exist.
  The `P_HEALTH` enum already holds `deaf-session`; no schema file changes.
- **No new RPC.** Every behavior runs in the existing runner tick (`RestartOnSignalUseCase`) or loop
  (`SweepObligationsUseCase`), or in the wake handler behind `WakeAgentCommand`. No controller entry,
  no CLI command.
- **No new error code.** A health or control read fault logs; it does not raise.
- **No config schema edit.** `TimeoutSettings` gains the three keys the shipped schema already names.
- **No design edit.** D31, AD-1, `obligations.md`, `configuration.md`, `modules.md` and `P_HEALTH` are
  already amended.
- **D18 layers.** `restart_limits.py`, `health_digest.py`, `escalation.py` and the owner key rule stay
  pure. The repositories, `control.json` and the bus are read in the use cases. `sessions` imports
  `shared/domain`, not another module's internals. The sweep is the one writer of obligation
  Escalations.

## Risks

- **Forced shutdown loses unsaved work.** A blocked or deaf session cannot save; the shutdown order
  force-ends it after the save wait. The spec accepts this (2026-12-08-02 ended the DM and OD after
  192 s). Do not shorten the wait in this Story.
- **In-memory clocks.** A runner restart loses `_stuck_since` and `_stuck_restarts`, delaying a stuck
  restart by at most `blocked_session_restart_min` and resetting the cap. This is the spec's accepted
  Layers cost for deaf; the plan applies the same rule to blocked.
- **Health write frequency.** `JsonHealthProblemRepository.add` rewrites the whole file. Task 4 writes
  once per deaf cycle (`_reported`), and Task 6 writes the cap marker once (`_limit_written`), so no
  per-tick rewrite.
- **One owner question may hide a new episode.** The open check keeps one open issue per owner; a
  later episode waits until the first is answered or closed. That is the design rule, not a bug.
- **Marker staleness after a runner restart.** `session-restart-limit` persists in `health.json` while
  the counter resets. Task 6 removes the marker when the session is healthy and does not restart before
  the cap; the first ticks may show a stale row to the DM for one digest. Report it, do not add a
  migration.
- **`request_id` parse.** The owner is the first segment after `runner:obligation:owner:`; agent ids
  hold no colon. A future owner id with a colon would break it. A test pins the shape.
- **`request_key` may hash a long owner + episode id.** When the readable id exceeds 128 characters,
  `request_key` (`health_digest.py:457-470`) answers a SHA-256 id, and both the open check and the
  reply route lose the owner prefix. Keep the episode short (the first 12 characters of the first row
  key, or the marker `since` reduced to its date and hour) and add one test that the id starts with
  `runner:obligation:owner:`. If it still hashes, the reply falls back to the DM; report it, do not add
  an `owner` field to `escalation.opened` in this Story.

## Open questions

**Q1. Does the owner escalation keep the literal `owner:<owner>` request id, or add an episode?**
The literal key is stable for the Factory life, so after the first question is answered or closed a
later episode can never open a new one.

- (a) **Episode + open check (recommended).** `request_key(f"owner:{owner}:{short first row key}",
  "escalation")`; the open check reads `escalations.jsonl`. One open question per owner, a new question after the close.
  Slightly more code and one extra read per sweep.
- (b) Literal `owner:<owner>` and the record guard only. Simplest, but one question per owner for the
  whole Factory life; a second outage is silent.
- (c) Literal key and no record guard, relying only on the open check. A replay after the close reopens
  the same issue.

**Q2. How is a later overdue row "added to that question" (`obligations.md:74`)?**
- (a) **No comment in the MVP (recommended).** The owner-level question already names every row that
  was due when it opened; later rows ride their own rering and health rows. No new GitHub write, no new
  record.
- (b) Post one comment on the open issue, keyed by the row, through `GitHubApi.comment`. Faithful to the
  design, but adds a write and a recovery path beside the record.

**Q3. Does `session_restart_cap` reset when a session recovers?**
- (a) **No reset inside one Factory start (recommended).** The design says "per session per Factory
  start"; a recovered session that gets stuck again uses the same allowance.
- (b) Reset on recovery. A session that cycles healthy/stuck can restart for ever; the cap loses its
  meaning.

**Q4. Where does the restart-limit marker live?**
- (a) **One `session-restart-limit:<agent>` health problem (recommended).** The sweep already reads
  health every loop, the DM sees the row, and one owner question can name the rows and the cause.
- (b) The restart use case opens the Escalation itself. `modules.md:98` allows this reading, but the
  use case has no list of overdue rows, so AC 4's "names every overdue row" fails when it wins the race
  against the sweep.

**Q5. Is adding the survey key to `session_environment.py` in scope?**
- (a) **Yes (recommended).** Probe 2 measured that the settings `env` is not exported; the UAT's
  `ps eww` check cannot pass otherwise. The key is not a secret and is already in the design settings.
- (b) Change the UAT to read the rendered settings file instead. No product change, but the case would
  no longer observe the process the Agent runs in.

## Deferred items this Story touches

- `deferred-work.md` has no 9.23 entry. The `claude-login` cause is read when present but written by
  Story 9.28, which is built after this Story. Do not add a login writer here.
- The design sentence "a later overdue row ... is added to that question" is reported by Q2; do not edit
  `obligations.md` in this Story.
