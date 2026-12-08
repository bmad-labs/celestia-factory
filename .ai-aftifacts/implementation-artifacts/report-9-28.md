# Report: Story 9.28 — A lost Claude login pauses the Factory and asks once

Builder session `builder-9-28`, round 1. Implement phase only; reviewers are the leader's.

Branch: `story/9-28-a-lost-claude-login-pauses-the-factory`, cut from `feat/epic-9-reliability` @
`37b5ebaf`.
Implementation commit: `e8f9d909`.
Verification record commit: this file's commit.

## What changed

Edited:

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py` — the
  `authentication_failed` branch: reads `claude auth status` (one call, the config pin), pauses with
  scope and reason `claude-login`, writes the one `claude-login` health problem, and sends one
  `OpenEscalationCommand` keyed `runner:claude-login:<outage start>`. The outage start is the health
  problem's `since`, else the login pause's `paused_at`, else `now`. A logged-in answer is logged and
  pauses nothing; an unreadable login state pauses nothing.
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py` — `_release_claude_login` on the
  meter pass: the auth read runs only while `control.json` says paused with the login reason; a
  logged-in answer closes the Escalation with the comment, removes the health problem and sends
  `ResumeFactoryCommand`. A failed close or removal logs and the resume still happens.
- `runtime/celestia/modules/help/usecases/close_escalation_usecase.py` — `close_resolved`, the
  runner-only close-by-opening-request-id path. It comments through `comment_once`, closes the issue
  and appends `escalation.closed`; it does not reuse `CLOSABLE`, so `execute` still refuses an `OPEN`
  record. `execute`, `CLOSABLE` and `_answer_again` are untouched.
- `runtime/celestia/shared/domain/rules/health_digest.py` — `CLAUDE_LOGIN = "claude-login"`;
  `recorded_problems` names the check `claude-login` for that key and `health-problem` for the rest.
- `runtime/celestia/apps/runner_app.py` — one `CloseEscalationUseCase` shared by the meter pass and
  `HelpController`; `_metering_controller` takes `health` and that use case, and passes `outside.auth`
  to both metering use cases.
- Tests: `test_handle_rate_limit_usecase.py` (6), `test_sum_meters_usecase.py` (7),
  `test_close_escalation_usecase.py` (4), `test_health_digest.py` (2), `test_status_summary.py` (1),
  `test_runner_app.py` (2).

No new record kind, RPC method, command, event, API interface, config key or error code.

## TDD evidence

Every test was written before its code. Where the test names the final constructor, the first red is
structural (`ImportError`, `TypeError`, `AttributeError`); the behaviour-level red is quoted below.

### AC 1 — pause, health problem and Escalation

Written first with the new constructor. Red (before the branch existed), then the branch removed again
after the suite was green to capture the behaviour red:

```
$ pytest runtime/celestia/modules/metering/usecases/test_handle_rate_limit_usecase.py \
    -k "pause_and_escalate" -q
E   AssertionError: ...
WARNING ...: 6f1c2d3e: the turn failed with 'authentication_failed'; not a plan limit, so nothing pauses
1 failed, 12 deselected in 0.13s
```

`assert [...] == [(SCOPE_LOGIN, REASON_LOGIN)]` saw `[]`. Green with the branch: 13 passed.

Health digest, red on the check name:

```
E   At index 0 diff: Problem(check='health-problem', subject='claude-login', ...) !=
    Problem(check='claude-login', subject='claude-login', ...)
2 failed, 48 deselected
```

Green: `test_health_digest.py` 50 passed.

### AC 2 — the status first line

The unit test is a **pin**: `_state_line` and `_reason_is_new` already append a non-default pause
reason, so `test_should_name_the_lost_login_in_the_first_line_when_paused_for_the_login` is green on
its first run (25 passed). It reddens if `_reason_is_new` is changed to ignore the reason.

The red AC2 proof is the app-level assertion inside the AC1 test: before Task 2 the first line read
`Running. …`, not `Paused. … <REASON_LOGIN>`.

### AC 3 — resume, close with a comment, no restart

Written first with the new constructor. Red (before Task 4), then the release removed again after the
suite was green to capture the behaviour red:

```
$ pytest runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py \
    -k "resume_and_close" -q
E   Right contains one more item: ResumeFactoryCommand()
1 failed, 35 deselected in 0.18s
```

Green with the release: 36 passed.

`test_close_escalation_usecase.py` was red at `AttributeError` before `close_resolved` existed; green
10 passed. The pinned `execute` refusal of an `OPEN` record
(`test_should_keep_an_escalation_open_when_nobody_answered_and_the_opener_closes_it`) stays green, so
an Agent still cannot close its own unanswered Escalation.

The app-level AC3 test proves no restart: `registry/sessions.json` holds the same `session_id`s before
and after the tick.

## Gates

`AGENTS.md` §9, in order, on `e8f9d909`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1182 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7244 passed, 6 warnings in 691.10 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

Targeted run before the gates: 193 passed across the six touched test files.

## Decisions applied

- **Q1 (a) / leader decision.** A login failure during a User pause sends the login pause anyway. The
  sticky `pause_reason` keeps `User asked`, so AC2's first line does not name the login in that edge;
  the health problem and the Escalation are still written and the Escalation key is stable.
- **Q2 (b) / leader decision.** A manual resume while still logged out is accepted. The next failed
  turn re-pauses with the same key because the health `since` survives, so no second Escalation opens.
- **Q3 / leader decision.** The 5 s auth read while paused for the login is accepted. One read per
  tick, gated by `_paused_for_login`; a User pause, a rate-limit pause and a running Factory read it
  zero times (pinned by three tests). Not measured in a run: no VM this round.
- The Escalation is `rescue`, `agent_id=runner`, `role=operations-director`, `default_safe=True`,
  `deadline_hours=None` (24 h), option `` I ran `celestia login` `` plus the keep-paused alternative.

## Deviations and findings

1. **The plan's one-option Escalation cannot be recorded.** `P_ESCALATION_OPENED.schema.json:32-38`
   requires `options` `minItems: 2`; the runtime copy is the same. The plan asked for one option
   (``I ran `celestia login` ``). I added a second, safe option: `Leave the Factory paused`. The
   recommendation is unchanged and the default is unchanged. No design edit; the schema wins over the
   plan. A leader who wants a one-option schema change should raise it with the design owner instead.
2. **`_outage_start` and `_paused_for_login` are duplicated** in the two metering use cases (plan Risk
   6). Extracting them needs the `ClaudeLogin` collaborator the plan's Risk 5 rejects; accepted.
3. **`SumMetersUseCase` now takes 11 constructor parameters** (plan Risk 5). Accepted with the reason
   in the plan.
4. **The app-level AC1 test serves twice.** `control.*` is User-only (`rpc_server.py:218-233`), and
   the hook caller must be a registered Agent, so the test calls `hook.stop-failure` as `review-lead`,
   removes that registry entry, then calls `control.status` as the User. This is test setup, not a
   product change.
5. **UAT `TC-9.28-01` is NOT RUN.** No VM this round; scenario 3 needs the User at the browser
   (`celestia login --code`). The case and the test-plan row already exist and need no edit.
6. Design notes unchanged and queued for the epic close (plan Tasks 7 and the drift table):
   `hooks.md:38` still marks `error` `[ASSUMPTION]` though probe 4 measured it; `modules.md:143` omits
   `escalation.opened`/`escalation.closed` from metering Writes; `obligations.md:87` names
   `claude-login` as a sweep cause that `sweep_obligations_usecase.py` does not implement (9.23/AD-26).

## Smell check

Fowler's twelve, on this diff. Fixed: none. Accepted with the reason:

- **Duplicated Code** — `_outage_start` / `_paused_for_login` in `handle_rate_limit_usecase.py` and
  `sum_meters_usecase.py` (finding 2).
- **Long Parameter List** — `SumMetersUseCase.__init__` has 11 parameters (finding 3).

## Open questions

None for the build. One schema/plan conflict is reported in finding 1.
