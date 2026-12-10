# Build plan: Story 9.28 — A lost Claude login pauses the Factory and asks once

**Approved by the build leader, 2026-12-09.** Plan checks pass against `epics.md:2851-2868`, AD-13
(`ARCHITECTURE-SPINE.md:395`), AD-25, `hooks.md:38`, `P_HEALTH.schema.json:37`, and probe 4
(`error: authentication_failed` measured). Leader decisions:

- A login failure during a User pause sends the login pause (recommendation a); a manual resume while logged out
  is accepted and the same key returns the open Escalation (b); the 5 s auth read is accepted and measured.
- AC 2 has no red today: the status line already names a new reason, so AC 2 is a **pin** plus the app-level
  assertion. Say so in the spec.
- `CloseEscalationUseCase` refuses an `OPEN` record and comments nothing: add the runner-only close-with-comment
  path if no design change is needed. **No new RPC method and no design edit** in this Story; if one is
  required, stop and report.
- The design notes (`modules.md:143`, `hooks.md:38` remaining, `obligations.md:87`) go to the epic-close
  correct-course batch.

Status: plan for the build leader. No product code written; the repository is read-only for this session.
Source: `spec-9-28-a-lost-claude-login-pauses-the-factory-and-asks-once.md` (status `ready-for-dev`, the contract).
ACs: `epics.md:2851-2868` (AC1 `:2860-2862`, AC2 `:2864-2865`, AC3 `:2867-2868`). Spine: AD-13 "Lost login"
(`ARCHITECTURE-SPINE.md:395`), AD-25 (`:598-610`). Proposal: §10.2 N4, decision D8 (§10.4 `:638`).
Design: `hooks.md:38`, `modules.md:151`, `P_HEALTH.schema.json:37`, `health.digest.md:28`,
`designs/README.md:248` (D31). Probe 4 is **PASS**.

Branch: `feat/9-28-claude-login-pause`, cut from `feat/epic-9-reliability` @ `0caf001f`.

Baseline: every product file below was read with `git show c3955cc1:<path>`. The spec's baseline
`19d73797` differs from `c3955cc1` by no file this Story touches (`git diff 19d73797 c3955cc1` over
`modules/metering`, `modules/help`, `shared/domain/rules/{health_digest,status_summary}.py`,
`apps/runner_app.py` is empty). `c3955cc1..HEAD` touches `guarding/`, `hook_app.py` and
`render_settings.py` only, so every line number below also holds at HEAD.

One Story is in review (9.26). Do not run the full suite for this plan; the build runs the four gates in
Task 7 after that Story settles. No 9.28 file overlaps its files.

## Drift check

| Spec cites | Current at `c3955cc1` | Symbol or quoted line | Verdict |
| --- | --- | --- | --- |
| `epics.md:2851-2868` | 2851-2868 | Story block; ACs 2860-2862, 2864-2865, 2867-2868 | OK |
| AD-13 `ARCHITECTURE-SPINE.md:395` | 395 | "**Lost login** (… N4, D8) … pauses waking and dispatch … one `claude-login` health problem … one Escalation … `celestia status` names the lost login first" | OK |
| AD-25 `:598-610` | 598-610 | detection by `claude auth status --json`; supervised login; "The credential stays Claude Code's" | OK |
| `hooks.md:38` | 38 | the `StopFailure` row, incl. the `authentication_failed` sentence | OK (one design note, drift 6) |
| `modules.md:151` | 151 | `HandleRateLimitUseCase` row names `authentication_failed`, the pause, the health problem and the Escalation | OK (one design note, drift 5) |
| `P_HEALTH.schema.json:37` | 37 | `"claude-login"` in the `check` enum | OK |
| `designs/README.md` D31 | 248 | "a lost Claude login pauses waking and dispatch and asks the User once to run `celestia login`" | OK (no line cited) |
| `handle_rate_limit_usecase.py:51-64` | 51-64 | `execute`: 52 non-rate-limit branch, 62 `PauseFactoryCommand(SCOPE, REASON, NOTICE)` | OK |
| `handle_rate_limit_usecase.py:51-58` | 51-58 | the early return the new branch goes before | OK |
| `sum_meters_usecase.py:322-345` | 322-344 | `_release_rate_limit` 322-334, `_paused_for_rate_limit` 337-344 | OK (range end differs by 1) |
| `sum_meters_usecase.py:107` | 107 | `resumed = self._release_rate_limit(budget, stored)` | OK |
| `pause_factory_command.py:7-15` | 7-15 | `scope`, `reason`, `notice` | OK |
| `health_digest.py:310-322` | 310-323 | `recorded_problems`, the dependency/obligation filters | OK |
| `status_summary.py:65-72` | 65-72 | `_state_line`, appends `pause_reason` | OK |
| `status_summary.py:75` | 75-77 | `_reason_is_new` returns true for a non-default reason | OK |
| `claude_auth_api.py:39` | 36-44 | `status(pin) -> AuthStatus`; raises `CF999` | OK |
| `health_problem_repository.py:12` | 12-14 | `add(key, message, now)`: opens, or updates and keeps `since` | OK |
| `sweep_obligations_usecase.py:166-184` | 167-184 | the `OpenEscalationCommand` block: `agent_id=RUNNER`, `role=Role.OPERATIONS_DIRECTOR`, kind `rescue` | OK (+1 line) |
| `login_coordinator.py:136-138` | 135-138 | status read at 135; `if status.logged_in: … VERIFIED` at 136-138 | OK (read is at 135; the cited range is the success branch) |
| `report_stop_failure_usecase.py:24-35` | 24-34 | `params = {"session_id": …, "error": …}`, `runner.call("hook.stop-failure", …)` | OK |
| `metering_controller.py:27-30` | 27-30 | `stop_failure` calls `HandleRateLimitUseCase.execute` | OK |
| `runner_app.py:1176` | 1155-1177 | `_metering_controller`; `HandleRateLimitUseCase(bus, meters, snapshots, config)` at 1176 | OK |
| `apps/runner_app.py` auth | 384 | `ClaudeAuthProcessApi(home.claude_tools, home.claude_config, run)` is `OutsideCalls.auth` (13) | OK |
| probe 4 | `probe-report…:277-324` | `hook_event_name: "StopFailure"`, `error: "authentication_failed"`, `last_assistant_message: "Not logged in · Please run /login"`; `server_error` is not a login loss | PASS |

### Claims the code contradicts, or cannot support

1. **"close the Escalation through the close path (`close_escalation_usecase.py`)"** cannot use
   `CloseEscalationUseCase.execute`. `CLOSABLE = (ANSWERED, DEFAULT_USED)` (`:22`) and the guard raises
   `STATE_MOVE_INVALID` for an `OPEN` record; `test_should_keep_an_escalation_open_when_nobody_answered_and_the_opener_closes_it`
   (`test_close_escalation_usecase.py:86-101`) pins that refusal. The resolver never answers the login
   question, so the record is `OPEN`. **Decision:** add a separate runner-only
   `close_resolved(opened_request_id, request_id, outcome)` method (Task 3). Do **not** widen `execute`:
   that would let an Agent close its own unanswered Escalation (FR-17).
2. **"closes the Escalation with a comment"** has no referent: `CloseEscalationUseCase.execute` closes the
   issue (`github.close_issue`, `:73`) and writes the record; it never comments. `close_resolved` posts the
   comment with `comment_once` before it closes (idempotent by request id).
3. **AC2 needs no code change.** `_state_line` (`:65-72`) already appends any non-default `pause_reason`,
   and `GetStatusUseCase` passes `control.pause_reason` (`get_status_usecase.py:74-83`). The spec says
   "pin it with a test; change code only if `_reason_is_new` drops it". There is no red AC2 test at
   `c3955cc1`; Task 6 adds the pin, and the app-level AC1 test reads the real status first line.
4. **`ControlState.to_document` keeps the first pause reason**: `self.pause_reason or pause_reason`
   (`control.py:61-63`). A login pause taken while a User pause is active keeps `"User asked"` and only
   moves `paused_at`. Consequence: AC2's first line does not name the login in that edge, and a User pause
   must never be resumed by the login release. The plan keys the outage by the health problem's `since`,
   not by `paused_at`, so the one-Escalation rule holds anyway. See Q1/Q2.
5. **Design `modules.md:143` (metering Writes) omits `escalation.opened`/`escalation.closed`** while
   `:151` says the use case opens one. A design-owner edit; the builder does not change the design.
6. **`hooks.md:38` still marks `error` `[ASSUMPTION]`** though probe 4 measured it. Design-owner edit.
7. **`obligations.md:87` already names `claude-login` as a sweep cause**, but
   `sweep_obligations_usecase.py` has no cause classification (`grep` for `claude-login`/`cause` is
   empty). That belongs to 9.23/AD-26; out of scope here.
8. **`SumMetersUseCase` goes from 8 to 11 constructor parameters.** Accepted Long Parameter List with the
   reason in Risks; the spec places the release on the meter pass.

## The design this plan builds

| Fact | Value | Written by |
| --- | --- | --- |
| Pause scope (and notice id) | `claude-login`; notice `runner:notice:claude-login:<minute>` | `PauseFactoryCommand` → `control` |
| Pause reason = health message (the status first line ends with it) | ``Claude Code is not logged in; run `celestia login`.`` | `PauseFactoryCommand`, `health.add`, `summarize` |
| Health key = digest check | `claude-login` | `HandleRateLimitUseCase`, `recorded_problems` |
| Escalation open request id | `runner:claude-login:<YYYY-MM-DDTHH:MM>`; `<outage start>` = the `claude-login` health problem's `since`, else `control.paused_at` while the reason is the login, else `now` | `OpenEscalationCommand` (through the bus) |
| Escalation close request id / outcome | `<open key>:closed` / `The login is back; the Factory resumed.` | `CloseEscalationUseCase.close_resolved` |
| Auth pin | `config.factory.claude_code_version` (as `login_coordinator.py:102,111,135`) | both use cases |
| Pause order | pause → health → escalation | `HandleRateLimitUseCase` |
| Release order | comment + close + `escalation.closed` → `health.remove` → `ResumeFactoryCommand` | `SumMetersUseCase` |
| Status read budget | one `auth.status` per tick, only when `control.json` says paused with the login reason | `SumMetersUseCase._release_claude_login` |

The Escalation is `rescue`, `agent_id=runner`, `role=Role.OPERATIONS_DIRECTOR` (the sweep's shape), one
option ``I ran `celestia login` ``, `default_safe=True`, `default="The Factory stays paused."`,
`deadline_hours=None` (24 h). The pause stops waking and dispatch like the rate-limit pause; no session is
restarted, and the live sessions pick up the stored credential (AC3).

## Tasks

Each task is TDD: write the named test, run it red, then the code. Test names are
`test_should_<outcome>_when_<condition>`; bodies split `# Arrange` / `# Act` / `# Assert`; subject
`target`, fakes `mock_<name>`.

### 1. AC1 — the health digest reports the `claude-login` check

- `runtime/celestia/shared/domain/rules/health_digest.py`:
  - Add `CLAUDE_LOGIN = "claude-login"` beside `HEALTH_PROBLEM` (`:40`). One string serves the health key
    and the check name.
  - In `recorded_problems` (`:310-323`) change the built problem to
    `Problem(CLAUDE_LOGIN if problem.key == CLAUDE_LOGIN else HEALTH_PROBLEM, problem.key, problem.message)`.
    Keep the three key filters; do not add a fourth. The function stays pure.
- `runtime/celestia/shared/domain/rules/test_health_digest.py`:
  - `test_should_report_check_claude_login_when_the_claude_login_key_is_open` — seed
    `HealthProblem("claude-login", "…", NOW)`; assert exactly
    `(Problem(CLAUDE_LOGIN, "claude-login", "…"),)`.
  - `test_should_not_report_the_claude_login_key_as_a_health_problem` — seed the login key and
    `sync:main-staging`; assert two problems, `claude-login` and `health-problem`, in that order.
- Contract: AC1 (the health half); `P_HEALTH.schema.json:37` and `health.digest.md:28` already allow the
  value. No new record kind.
- Red today: the first test gets `Problem(HEALTH_PROBLEM, "claude-login", …)`.

### 2. AC1 — a lost login pauses, writes one health problem and opens one Escalation

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py`:
  - Constants after `RATE_LIMIT` (`:19-22`):
    `AUTHENTICATION_FAILED = "authentication_failed"`, `SCOPE_LOGIN = "claude-login"`,
    `REASON_LOGIN` (above), `NOTICE_LOGIN = "The Factory's Claude Code login is gone: finish your current
    step, then wait for the login."`, `LOGIN_QUESTION = "The Factory's Claude Code login is gone. Run
    \`celestia login\`."`, `LOGIN_CONTEXT` (names `authentication_failed` and `loggedIn: false`),
    `LOGIN_OPTION = "I ran \`celestia login\`"`, `LOGIN_RECOMMENDATION = "Run \`celestia login\`, open the
    URL it prints, then \`celestia login --code <code>\`."`, `LOGIN_DEFAULT = "The Factory stays paused."`,
    `OUTAGE_KEY = "runner:claude-login:"`, `DIGEST = "%Y-%m-%dT%H:%M"`.
  - Constructor (`:37-49`): add `auth: ClaudeAuthApi` and `health: HealthProblemRepository` after `config`.
  - `execute` (`:51-64`): before the generic non-rate-limit return, `if request.error ==
    AUTHENTICATION_FAILED: return self._login_lost(request.session_id)`. Keep the existing rate-limit body
    and the existing warning for every other value.
  - `_login_lost(self, session_id) -> MeterResponse`:
    1. `now = self._now()`; read `self._auth.status(self._config.load().factory.claude_code_version)`.
       `loggedIn: true` → `logger.warning("%s: the turn failed with %r but the login is present; nothing
       pauses", …)` and return `MeterResponse()`. A `FactoryError`/`OSError`/`ValueError` from the config or
       the status read → warn that the state did not read, return `MeterResponse()` (never pause on a guess).
    2. `started = self._outage_start(now)` (below).
    3. If not `self._paused_for_login()`: `self._bus.execute(PauseFactoryCommand(SCOPE_LOGIN, REASON_LOGIN,
       NOTICE_LOGIN))`. A pause write that raises aborts here, as the rate-limit path does; the next failed
       turn retries.
    4. `self._health.add(CLAUDE_LOGIN, REASON_LOGIN, now)` (import `CLAUDE_LOGIN` from `health_digest`).
    5. `self._bus.execute(OpenEscalationCommand(agent_id=RUNNER, role=Role.OPERATIONS_DIRECTOR,
       request_id=f"{OUTAGE_KEY}{started:{DIGEST}}", escalation_kind=EscalationKind.RESCUE,
       question=LOGIN_QUESTION, context=LOGIN_CONTEXT, options=(LOGIN_OPTION,),
       recommendation=LOGIN_RECOMMENDATION, default=LOGIN_DEFAULT, default_safe=True))`.
    6. Return `MeterResponse()` (the login pause is not a budget guard).
  - `_outage_start(now)` → `datetime`: the `since` of the open `claude-login` health problem if it exists;
    else `state.paused_at` when `control.json` is paused with `REASON_LOGIN`; else `now`. This keeps the key
    stable across the 20 failures, a runner restart and a sticky pause reason.
  - `_paused_for_login()` → `bool`: `ControlState.from_document(snapshots.read("control.json"))`; true only
    when `paused` and `pause_reason == REASON_LOGIN` (mirror `_paused_for_rate_limit` at
    `sum_meters_usecase.py:337-344`, including the `OSError`/`ValueError` catch).
  - Keep `SCOPE`/`REASON`/`NOTICE` untouched so `sum_meters_usecase.py:10` keeps working.
- `runtime/celestia/modules/metering/usecases/test_handle_rate_limit_usecase.py`:
  - `_target(readings=(), snapshots=None, bus=None, auth=None, health=None)` passes
    `auth or FakeAuth(logged_in=False)` and `health or FakeHealth()`; import `FakeAuth`
    (`celestia.modules.auth.usecases.fakes`) and `FakeHealth` (`celestia.modules.control.usecases.fakes`).
  - The local `_config` fake (`:29-36`) must gain `claude_code_version = PIN` (`"2.1.308"`): the new branch
    reads it, and a missing attribute would raise `AttributeError`, which the branch does not catch.
  - Update the direct construction at `:141` the same way.
  - `test_should_pause_and_escalate_when_session_626137ce_fails_authentication_and_auth_status_is_logged_out`
    — **the spec's first test.** Assert: one `PauseFactoryCommand` with `scope == "claude-login"` and
    `reason == REASON_LOGIN`; one `OpenEscalationCommand` with `agent_id == "runner"`,
    `role is Role.OPERATIONS_DIRECTOR`, `escalation_kind is EscalationKind.RESCUE`,
    `request_id == "runner:claude-login:2026-11-02T09:12"`, the question/option/recommendation/default
    strings, `default_safe is True`; `health.added == ["claude-login"]` and the message is `REASON_LOGIN`;
    `result.guard == "normal"`.
  - `test_should_only_log_when_authentication_failed_but_auth_status_is_logged_in` — `FakeAuth(logged_in=True)`;
    no command, no health entry, `auth.pins == [PIN]`.
  - `test_should_pause_nothing_when_the_auth_status_does_not_read` — `FakeAuth(error=FactoryError(CF999))`;
    no command, no health entry, no raise.
  - `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times` — seed `control.json`
    paused with `REASON_LOGIN` and one open `claude-login` health problem at `NOW`; call `execute` 20×;
    assert no `PauseFactoryCommand`, one distinct `OpenEscalationCommand.request_id`, and
    `set(health.added) == {"claude-login"}`.
  - `test_should_write_one_claude_login_health_problem_when_the_login_is_lost` — `health.added ==
    ["claude-login"]`, `health.open["claude-login"].message == REASON_LOGIN`.
  - `test_should_pause_again_when_the_factory_is_paused_for_another_reason` — seed paused `"User asked"`;
    assert a `PauseFactoryCommand` is still sent and the health and escalation are written (drift 4).
- Contract: AC1; AD-13 `:395`; AD-25 `:598-610`; D31. The pause is the rate-limit pause path.
- Red today: the first test sees `bus.commands == []` (the generic warning branch).

### 3. AC3 — a runner-only close for an unanswered Escalation

- `runtime/celestia/modules/help/usecases/close_escalation_usecase.py`:
  - Add `def close_resolved(self, opened_request_id: str, request_id: str, outcome: str) ->
    EscalationPresenter | None` after `execute`. Docstring: the runner closes its own Escalation when the
    cause cleared; the question may be unanswered, so this path does not reuse `CLOSABLE`.
  - Steps: if `find_by_request_id(ESCALATION_LOG, request_id)` exists → return the earlier presenter
    (verify `kind == CLOSED`, `agent == RUNNER`, the same `escalation_id`/`outcome`, else `CF104`).
    `opened = find_by_request_id(ESCALATION_LOG, opened_request_id)`; `None` → return `None`.
    `escalation = Escalation.of(opened)`; `escalation.opener != RUNNER` → `FactoryError(NOT_OWNER, …)`.
    `comment_once(self._github, escalation.issue, "issue", outcome, RUNNER, Role.OPERATIONS_DIRECTOR,
    RUNNER, request_id)`; `self._github.close_issue(escalation.issue)`; append
    `closed_record(escalation, RUNNER, outcome, request_id, self._now())`; return
    `EscalationPresenter(escalation.id, escalation.issue, issue_url(self._repo, escalation.issue))`.
  - Import `Role`, `RUNNER`, `CLOSED`, `Escalation`, `comment_once`. Do not touch `execute`, `CLOSABLE` or
    `_answer_again`.
- `runtime/celestia/modules/help/usecases/test_close_escalation_usecase.py`:
  - `test_should_close_an_open_runner_escalation_with_a_comment_when_the_cause_cleared` — seed an
    `escalation.opened` by `runner`, call `close_resolved`, assert one `github.commented` on 57 containing
    the outcome, `github.closed == [57]`, and a trailing `escalation.closed` with
    `{"escalation_id": id, "outcome": outcome}` and `agent == "runner"`.
  - `test_should_answer_the_first_close_when_the_cause_cleared_twice` — second call with the same request
    id writes no second comment and no second record.
  - `test_should_refuse_an_escalation_an_agent_opened_when_the_runner_closes_it_by_request_id` —
    `NOT_OWNER`, no comment, no close.
  - `test_should_close_nothing_when_no_escalation_holds_the_opening_request_id` — returns `None`.
- Contract: AC3; FR-17 (an Agent still cannot close an unanswered Escalation — the pinned test at `:86`
  stays green).

### 4. AC3 — the meter pass ends the pause and closes the Escalation

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py`:
  - Imports: `REASON_LOGIN`, `OUTAGE_KEY` and `DIGEST` from `handle_rate_limit_usecase` (beside
    `REASON as RATE_LIMIT_REASON`, `:10`), `CLAUDE_LOGIN` from `health_digest`, `CloseEscalationUseCase`,
    `ClaudeAuthApi`, `HealthProblemRepository`.
  - Constructor (`:56-74`): add `auth: ClaudeAuthApi`, `health: HealthProblemRepository`,
    `close_escalation: CloseEscalationUseCase` after `bus`.
  - `execute` (`:107-108`): `resumed = self._release_rate_limit(budget, stored)` then
    `resumed = self._release_claude_login(now) or resumed`; return the one flag.
  - `_release_claude_login(self, now) -> bool`:
    1. `if not self._paused_for_login(): return False` — this is the only gate that may read the auth state,
       so a User pause, a rate-limit pause and a running Factory cost zero `claude` calls.
    2. `status = self._auth.status(self._config.load().factory.claude_code_version)`; a
       `FactoryError`/`OSError`/`ValueError` logs "the login state did not read; the pause stays" and returns
       False. `not status.logged_in` → return False (the pause stays).
    3. `started = self._outage_start(now)`; `key = f"{OUTAGE_KEY}{started:{DIGEST}}"`.
    4. `try: self._close_escalation.close_resolved(key, f"{key}:closed", LOGIN_RESUMED)`; a `FactoryError`
       or `OSError` logs "the login Escalation did not close; the Factory resumes anyway" and continues
       (work must not wait on a GitHub hiccup).
    5. `self._health.remove(CLAUDE_LOGIN)` (a failure logs and does not block the resume).
    6. `self._bus.execute(ResumeFactoryCommand())` in the same `try/except Exception` shape as
       `_release_rate_limit` (`:330-334`); a failure returns False so the next tick retries.
    7. return True.
  - `_paused_for_login()` → the `ControlState` read of `_paused_for_rate_limit` (`:337-344`), matching
    `REASON_LOGIN`. `_outage_start` is the same rule as Task 2 (duplicated two-line read; see the smell
    note).
  - `LOGIN_RESUMED = "The login is back; the Factory resumed."`
- `runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py`:
  - `_target(..., auth=None, health=None, close_escalation=None)` passes `auth or FakeAuth(logged_in=True)`,
    `health or FakeHealth()`, `close_escalation or CloseEscalationUseCase(FakeGitHub(), records or
    FakeRecords(), REPO)`, with `FakeGitHub` from `celestia.modules.help.usecases.fakes` (it has
    `find_comment`, `comment`, `close_issue`) and `REPO = GitHubRepo("acme", "shop")`. Seed a
    paused-with-login `control.json` through `FakeSnapshots`.
  - The local `_config` fake (`:68-76`) must gain `claude_code_version = "2.1.308"` for the same reason as
    Task 2.
  - `test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again` — seed
    `control.json` (`paused`, the login reason, `paused_at`), the `claude-login` health problem, and one
    `escalation.opened` by `runner` with request id `runner:claude-login:2026-11-02T09:12`; assert
    `bus.commands == [ResumeFactoryCommand()]`, `result.resumed is True`, `health.removed ==
    ["claude-login"]`, `github.closed == [57]`, one comment, and the trailing `escalation.closed` record.
  - `test_should_not_read_auth_status_when_the_pause_is_the_users` — paused `"User asked"`;
    `auth.statuses == 0`, no command, no health removal.
  - `test_should_not_read_auth_status_when_the_factory_runs` — unpaused; `auth.statuses == 0`.
  - `test_should_keep_the_pause_when_auth_status_is_still_logged_out` — `FakeAuth(logged_in=False)`;
    no command, no removal, `result.resumed is False`.
  - `test_should_keep_the_pause_when_the_auth_status_does_not_read` — `FakeAuth(error=CF999)`; no raise,
    no command, the pause stays.
  - `test_should_read_the_auth_status_once_when_one_tick_runs_paused_for_the_login` — one `execute`;
    `auth.statuses == 1`. The unit `FakeBus` does not execute the resume handler, so `control.json` stays
    paused; do not assert a second tick here. The no-read cases above prove the gate.
  - `test_should_resume_without_a_restart_command_when_the_login_is_back` — assert the bus holds only
    `ResumeFactoryCommand` (no launch/restart command), which is AC3's "no restart".
- Contract: AC3; AD-13; AD-25 (the credential is Claude Code's, so no restart); the release is the same
  tick as the rate-limit release.

### 5. AC1+AC2+AC3 — the composition root and two app-level proofs

- `runtime/celestia/apps/runner_app.py`:
  - Before the `_metering_controller` call (`:716`), build
    `close_escalation = CloseEscalationUseCase(github, records, repo)`.
  - Call `_metering_controller(home, outside, config_repository, sessions, records, snapshots, bus, meters,
    health, close_escalation)`.
  - `_metering_controller` (`:1155-1177`): add `health: HealthProblemRepository` and
    `close_escalation: CloseEscalationUseCase`; build `HandleRateLimitUseCase(bus, meters, snapshots,
    config, outside.auth, health)` and pass `outside.auth`, `health`, `close_escalation` to
    `SumMetersUseCase`. Reuse the same `close_escalation` instance in `HelpController` (`:737`) instead of
    the inline `CloseEscalationUseCase(github, records, repo)`.
  - `outside.auth` already exists (`:13`, built at `:384`); no new API.
- `runtime/celestia/apps/test_runner_app.py`, beside
  `test_should_pause_with_the_reset_when_a_session_reports_a_rate_limit` (`:1554`):
  - `test_should_pause_escalate_and_name_the_login_when_the_stop_failure_is_an_authentication_failure` —
    `outside = replace(_outside(), auth=FakeAuth(logged_in=False))`; call `hook.stop-failure` with
    `{"session_id": GUARD_SESSION, "error": "authentication_failed"}`; assert `control.json` is paused with
    the login reason, `registry/health.json` holds one `claude-login` problem, `escalations.jsonl` holds one
    `escalation.opened` by `runner` with a `runner:claude-login:` request id, `github.issued` holds one
    issue, and `control.status`'s summary first line is
    ``Paused. … Claude Code is not logged in; run `celestia login`.``.
  - `test_should_resume_without_a_restart_when_the_tick_sees_the_login_back` — seed the paused state, one
    `claude-login` problem and one runner `escalation.opened`; `replace(_outside(), auth=FakeAuth(
    logged_in=True))`; fire `tick`; assert `control.json` unpaused, the health problem gone, the Escalation
    closed with a comment, and no session restart (the registry entries' `session_id`s unchanged).
- Contract: AC1, AC2, AC3 through the real bus, handlers, health file, records and `FakeGitHub`.

### 6. AC2 — the status pin

- `runtime/celestia/shared/domain/rules/test_status_summary.py`:
  `test_should_name_the_lost_login_in_the_first_line_when_paused_for_the_login` — call `summarize("paused",
  [AgentState.IDLE] * 6, [], 0.08, BudgetGuard.NORMAL, 1, 1,
  "Claude Code is not logged in; run `celestia login`.")`; assert
  `result.splitlines()[0] == "Paused. 6 idle. Claude Code is not logged in; run `celestia login`."` and
  `result.splitlines()[1]` names 1 health problem. Hard-code the sentence: the shared-domain test must not
  import a metering use case. This pin is green today (drift 3) and reddens if `_reason_is_new`
  (`:75-77`) is changed to ignore the reason.
- Contract: AC2; `status_summary.py` is shared-domain pure code (no change).

### 7. Gates, UAT and the spec's `## Verification`

- Targeted first:
  `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
  runtime/celestia/modules/metering/usecases/test_handle_rate_limit_usecase.py
  runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py
  runtime/celestia/shared/domain/rules/test_health_digest.py
  runtime/celestia/shared/domain/rules/test_status_summary.py
  runtime/celestia/modules/help/usecases/test_close_escalation_usecase.py
  runtime/celestia/apps/test_runner_app.py`.
- Then the four commands of `AGENTS.md` §9, in order: `ruff format --check`, `ruff check`, `pytest`,
  `node --test "installer/**/test_*.mjs"` — after the Story under review settles (no 9.28 file overlaps it).
- `tests/uat/testcases/TC-9.28-01-a-lost-claude-login-pauses-the-factory.md` on `factory-lab`;
  `tart-box start` before and `tart-box stop` after. Scenarios 1-2 are the agent's; scenario 3 needs the
  User at the browser (`celestia login --code`) — mark BLOCKED if the User is away, never FAIL.
- Replace the spec's `## Verification` (`spec:127-129`) with: probe 4 PASS and its raw input, the four gate
  results, `TC-9.28-01` PASS/FAIL/BLOCKED with its run folder, and drift items 3, 4, 5, 6.
- Do not edit `hooks.md`, `modules.md` or any design file; the design notes (drift 5, 6) go to the
  epic-close correct-course.

## First failing test per AC

| AC | Test (file) | Role |
| --- | --- | --- |
| 1 | `test_should_pause_and_escalate_when_session_626137ce_fails_authentication_and_auth_status_is_logged_out` (`test_handle_rate_limit_usecase.py`) | first, from the run (run `2026-12-08-02`, session `626137ce`) |
| 1 | `test_should_only_log_when_authentication_failed_but_auth_status_is_logged_in` | pin of the passing-glitch branch |
| 1 | `test_should_open_one_escalation_when_the_same_outage_fails_twenty_times` | idempotence (the outage key) |
| 1 | `test_should_write_one_claude_login_health_problem_when_the_login_is_lost` | one health key |
| 1 | `test_should_pause_nothing_when_the_auth_status_does_not_read` / `test_should_pause_again_when_the_factory_is_paused_for_another_reason` | **added**, missing from the spec |
| 1 | `test_should_report_check_claude_login_when_the_claude_login_key_is_open` and `…_not_as_a_health_problem` (`test_health_digest.py`) | one check, not `health-problem` |
| 2 | `test_should_name_the_lost_login_in_the_first_line_when_paused_for_the_login` (`test_status_summary.py`) | pin (green today; drift 3) |
| 2 | the `control.status` assertion inside the app-level AC1 test | the only red AC2 proof (before Task 2) |
| 3 | `test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again` (`test_sum_meters_usecase.py`) | first |
| 3 | `test_should_not_read_auth_status_when_the_pause_is_the_users`, `test_should_keep_the_pause_when_auth_status_is_still_logged_out` | spec pins |
| 3 | `test_should_not_read_auth_status_when_the_factory_runs`, `test_should_keep_the_pause_when_the_auth_status_does_not_read`, `test_should_read_auth_status_once_per_tick_when_paused_for_the_login`, `test_should_resume_without_a_restart_command_when_the_login_is_back` | **added**, missing from the spec |
| 3 | `test_should_close_an_open_runner_escalation_with_a_comment_when_the_cause_cleared` etc. (`test_close_escalation_usecase.py`) | the close path the spec names cannot serve an OPEN record |

## Proof each check can go red

| Check | Today | Red proof |
| --- | --- | --- |
| AC1 pause + escalation | `bus.commands == []`; the warning branch returns | write the test with today's constructor: the assertion fails on the empty list |
| AC1 logged-in glitch | no pause today | pin: mutate the new branch to pause regardless of `status.logged_in` → red |
| AC1 20 failures | no escalation today | seed the paused state and 20 calls; today there is no `OpenEscalationCommand` at all |
| AC1 health problem | `health.added == []` | red on the empty list |
| digest `claude-login` | `Problem(HEALTH_PROBLEM, "claude-login", …)` | red on the check name |
| AC2 unit pin | passes today (mechanism exists) | mutate `_reason_is_new` to `return False` → red |
| AC2 first line | no pause path today | the app-level test's `control.status` line is `"Running. …"` → red |
| AC3 resume | no `ResumeFactoryCommand` from this path today | seed the paused login state; today `bus.commands == []` |
| AC3 close | no `escalation.closed` today | seed the escalation; today the record list has no trailing close |
| AC3 no auth read on a User pause | trivially true today (no auth dependency) | pin: mutate `_paused_for_login` to ignore the reason → `auth.statuses == 1` → red |
| AC3 keep pause while logged out | trivially true today | pin: mutate to resume before reading `status.logged_in` → red |
| close_resolved open record | `CloseEscalationUseCase` has no such method | red at `AttributeError`; after adding the method, the pinned `execute` refusal (`:86`) must stay green |

Structural reds (`TypeError: unexpected keyword 'auth'`, `AttributeError`) are expected when a test is
written against the final constructor before Task 2/4. Each driver has a behaviour-level red in the table.

## Test plan

```bash
# targeted, in the order the tasks land
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest \
  runtime/celestia/modules/metering/usecases/test_handle_rate_limit_usecase.py \
  runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py \
  runtime/celestia/shared/domain/rules/test_health_digest.py \
  runtime/celestia/shared/domain/rules/test_status_summary.py \
  runtime/celestia/modules/help/usecases/test_close_escalation_usecase.py

# the app-level proofs
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest \
  runtime/celestia/apps/test_runner_app.py -k "authentication or login"

# the four gates, after the Story under review settles
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

UAT: `tart-box start`, `TC-9.28-01` scenarios 1-2 (agent), scenario 3 BLOCKED without the User,
`tart-box stop` before the run summary.

## Config and schema impact

None expected, and none found:

- No new `factory.toml` key: the tick is fixed (`RUNNER_TICK_INTERVAL = 5 s`), the Escalation deadline is
  the default 24 h, and the auth pin is the existing `claude_code_version`.
- `P_HEALTH.schema.json:30-38` already lists `claude-login`; `health.digest.md:28` too; the runtime copy
  `shared/files/repositories/schemas/02-factory-records/P_HEALTH.schema.json:37` already carries it.
- `health.json` is a runner file, not a record; no schema renderer run is needed.

## Contract check

| Contract | Verdict |
| --- | --- |
| New record kind | No. `escalation.opened`, `escalation.closed`, `health.digest`, `inbox.item` all exist. |
| New RPC method | No. `hook.stop-failure`, `control.status`, `control.login`, `control.auth` exist. |
| New command | No. Reuses `PauseFactoryCommand`, `ResumeFactoryCommand`, `OpenEscalationCommand`. |
| New event | No. |
| New API interface | No. Reuses `ClaudeAuthApi` and `GitHubApi`. |
| New config key | No. |
| New health check value | No. The design and both schemas already allow `claude-login`. |
| New record field | No. `escalation.closed` keeps `{escalation_id, outcome}`. |
| Agent-facing behaviour change | None. `CloseEscalationUseCase.execute` and `CLOSABLE` are untouched. |

## Risks

1. **One pause slot.** `control.json` has one `paused`/`pause_reason`. The sticky reason means a login
   failure during a User pause does not relabel it, and a login release cannot fire while the reason is not
   the login. A rate limit and a login at the same time keep the first reason; the second release will not
   fire. Pre-existing model; record it, do not redesign the pause.
2. **`claude auth status` every 5 s while paused.** 12 spawns/min during an outage. Bounded (the Factory is
   paused), but measure it in the UAT. If a call is heavy, add a module constant to read at most once a
   minute — do not add a config key now.
3. **GitHub write at release.** A failed comment/close must not hold the work: resume anyway and log. The
   issue stays open; the next failed turn re-escalates only if the login is lost again.
4. **Health problem archived after 24 h** (`HEALTH_PROBLEM_TTL_HOURS = 24`): the status first line still
   names the login from `pause_reason`, and the next failure re-adds the problem. After an archive the key
   is recomputed from `paused_at`; with a sticky non-login reason it would move — a >24 h outage in that
   edge could open a second Escalation. Accepted.
5. **Long Parameter List.** `SumMetersUseCase` reaches 11 parameters. It is the spec's placement, the
   composition root builds every one, and three are the same objects `HandleRateLimitUseCase` takes. Do not
   introduce a `ClaudeLogin` collaborator for one Story; revisit if a third caller appears.
6. **Duplicated `_outage_start`/`_paused_for_login`** in two use cases (four short lines each). The shared
   alternative is a new collaborator class, which Risks 5 rejects; name it in the smell report.
7. **The app-level AC3 test depends on the real `_paused_for_login` reading the seeded control file.** Seed
   it with `JsonSnapshotRepository.replace`, not a fake bus, or the pause is never written (the unit
   `FakeBus` records without executing).

## Open questions

1. **A login failure while the User's pause is active.** Options: (a) send the login pause anyway (the spec's
   wording); the sticky reason keeps "User asked" and `paused_at` moves, so the first line does not name the
   login; (b) do not pause, but write the health problem and the Escalation, and accept the first line in
   that edge. **Recommend (a)** — the spec's order, one code path, and the Escalation still asks. Record the
   edge in the spec's Verification.
2. **A manual `celestia resume` while still logged out.** The pause clears, the Escalation and health problem
   stay, and the next failed turn re-pauses with the same key (the health `since` survives), so
   `OpenEscalationUseCase` returns the existing Escalation and opens no second one. Only a >24 h archive of
   the health problem could change the key. **Recommend accept** — the User overrode the pause; the UAT does
   not exercise it.
3. **The 5 s auth read.** **Recommend accept and measure** (Risk 2). If the measured cost is high, a
   follow-up adds a throttle; no AC depends on the interval.
4. **`hooks.md:38` `[ASSUMPTION]` and `modules.md:143` Writes.** **Recommend a design-owner edit at the
   epic close** (probe 4 settles the field; the Writes cell should name `escalation.opened`/`.closed`). No
   code depends on either.
5. **`obligations.md:87` cause naming.** Out of 9.28's ACs; leave for 9.23/AD-26. **Recommend no action
   here.**
