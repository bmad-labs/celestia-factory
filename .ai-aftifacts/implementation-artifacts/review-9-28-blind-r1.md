# Review: Story 9.28 — blind hunter, round 1

Range `37b5ebaf...63fe6f9d` (2 commits: `e8f9d909` feat, `63fe6f9d` docs). Model deepseek-v4.1-flash, high
effort, fresh context. Read-only: no product file edited, no commit, no push, no VM, no `tests/uat/` edit,
no planning edit. All probes ran in a copy at `$TMPDIR/celestia-review-blind-9-28/`.

**Verdict: FAIL.** 11 findings: 1 high, 6 medium, 4 low. AC 1 and AC 2 hold on the main path. AC 3 fails in
the M1 edges, and one User command is silently undone (H1).

| # | Severity | One line |
| --- | --- | --- |
| H1 | High | A User `pause` taken during the login pause stores the login reason, so the next logged-in tick resumes it |
| M1 | Medium | A login restored after a manual resume or a foreign pause never closes the Escalation or removes `claude-login` |
| M2 | Medium | A login failure during a foreign pause re-sends `PauseFactoryCommand` on every failed turn |
| M3 | Medium | The "asks once" test cannot fail: `FakeHealth.add` moves `since`, and `NOW` is frozen |
| M4 | Medium | `SumMetersUseCase` imports another module's use case (dependency rule 2/3); 11 constructor parameters |
| M5 | Medium | The login release resumes while `budget.json` still holds a plan wait |
| M6 | Medium | The Escalation option "Leave the Factory paused" is never honoured |
| L1 | Low | The release catches `FactoryError, OSError` only; a malformed record stops the tick every 5 s |
| L2 | Low | `_outage_start` / `_paused_for_login` duplicated; `"claude-login"` defined twice |
| L3 | Low | AC 2 fails when a User pause is already active (accepted by the leader; still unnamed) |
| L4 | Low | The plan says the 5 s auth read is "measured"; the report and spec say it is not |

## H1 — a User pause during the login pause is resumed by the login tick

- `runtime/celestia/shared/domain/entities/control.py:63`
  `document["pause_reason"] = self.pause_reason or pause_reason`
- `runtime/celestia/modules/control/usecases/pause_factory_usecase.py:68-69`
  `state = replace(read_control(self._snapshots), paused=True, paused_at=now)`
  `write_control(self._snapshots, state, now, terms.reason)`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:402`
  `return state.paused and state.pause_reason == REASON_LOGIN`

**Wrong behaviour.** `control.pause` (`control_controller.py:54-56`, default `PauseTerms`) reads the existing
state, which holds `pause_reason = REASON_LOGIN`. `to_document` keeps the first reason, so the User's pause is
written as a *login* pause. The next tick reads it as the login's own, sees `loggedIn: true`, and sends
`ResumeFactoryCommand` (`sum_meters_usecase.py:389`). Within 5 s the User's pause is gone.

**Input.** Login pause active (`control.json` paused with `REASON_LOGIN`); the User runs `celestia pause`; the
User logs in; one `tick`. Probes A and A2 (both pass): after `PauseFactoryUseCase.execute`,
`pause_reason` is still `REASON_LOGIN`, and the tick sends `ResumeFactoryCommand`.

**Fix.** Do not key recovery on a free-text reason. Add a pause origin to `control.json` (`pause_scope`:
`user` | `rate-limit` | `claude-login`), write `user` from `PauseTerms`, and let `_paused_for_login` read it.
A smaller fix: make the User pause path always write `DEFAULT_PAUSE_REASON` (a User pause wins), and let the
login path refuse to overwrite a `User asked` reason. The second fix loses the login reason while the User
pause holds, so record it as the accepted AC 2 edge (L3).

## M1 — a login that is back does not close the Escalation or remove the health problem

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:365`
  `if not self._paused_for_login(): return False`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:381-385`
  `self._close_escalation.close_resolved(key, f"{key}:closed", LOGIN_RESUMED)`
  `self._health.remove(CLAUDE_LOGIN)`
- `runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py:716` pins the gap:
  `test_should_not_read_auth_status_when_the_pause_is_the_users` opens a `claude-login` problem, answers
  `loggedIn: true`, and asserts `health.removed == []`.

**Wrong behaviour.** The close and the removal run only while `pause_reason == REASON_LOGIN`. Three edges leave
both forever:

1. Manual `celestia resume` while logged out (accepted by plan Q2), then the login returns. No tick resumes
   (nothing is paused), so nothing closes.
2. A login failure while a User pause holds (plan Q1a): the reason stays `User asked`.
3. A login failure while a rate-limit pause holds: the reason stays the rate-limit reason; the rate-limit
   release later clears the pause and the login release never runs.

Result: `celestia status` says "1 health problem … 1 question for you" for a login that is fine; the issue stays
open until the 24 h archive or default. A later outage then reuses the stale health `since`, so
`OpenEscalationUseCase` returns the old issue (`_answer_again`), which may already be closed.

**Input.** `control.json` unpaused (or paused with another reason), one open `claude-login` problem, one
`escalation.opened` by `runner`, auth `loggedIn: true`, 12 ticks. Probe B (passes): `health.removed == []`,
`github.closed == []`.

**Fix.** Gate the reconciliation on the open `claude-login` problem, not on the pause reason: while that key is
open, read auth once per tick; on `loggedIn: true`, close the Escalation and remove the key, and resume only if
the pause is the login's own (H1's scope). One extra `claude auth status` per tick only while the problem is
open.

## M2 — a login failure during a foreign pause re-pauses on every failed turn

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:118`
  `if not self._paused_for_login():`
- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:150`
  `return state is not None and state.paused and state.pause_reason == REASON_LOGIN`

**Wrong behaviour.** The User pause keeps its own reason (H1's `or`, here by design). `_paused_for_login`
then answers false on every failure, so each failed turn sends `PauseFactoryCommand(SCOPE_LOGIN, …)` again:
one `control.json` rewrite, one `caffeinate` release and one notice ring per turn. `paused_at` moves each
time, which moves the fallback outage key after a 24 h archive and can open a second Escalation.

**Input.** `control.json` paused `User asked`; two `authentication_failed` hook calls with `loggedIn: false`.
Probe C/F (pass): two `PauseFactoryCommand` in two calls.

**Fix.** Treat an already-open `claude-login` health problem as "this outage already paused": skip the pause
when `self._outage_start` came from an open problem, or compare `paused_at` against the problem's `since`
instead of the reason.

## M3 — the "asks once" test cannot fail

- `runtime/celestia/modules/metering/usecases/test_handle_rate_limit_usecase.py:248-264`
  `for _ in range(20): target.execute(_request(error="authentication_failed"))`
- `runtime/celestia/modules/control/usecases/fakes.py:177-179`
  `self.added.append(key)` / `self.open[key] = HealthProblem(key, message, now)`

**Wrong behaviour.** `FakeHealth.add` overwrites `since` on every call, against the interface docstring
("keep its `since`", `health_problem_repository.py:13`) and against the real repository. The test uses one
frozen `NOW`, so it cannot tell a key taken from the first failure from a key taken from the clock. A mutant
`_outage_start` that returns `now` passes the test (verified: `1 passed, 12 deselected`). The story's central
promise — one Escalation across a 54-minute outage and a restart — has no test that can fail.

**Input.** The real key is stable across minutes and a new instance; probe E (pass) proves the product is
right, and probe G (pass) proves two composition roots on one home open one issue. No product test proves it.

**Fix.** Make `FakeHealth.add` keep the first `since`; add a test where the first failure is at `09:12:30`
and the next at `09:20:30` (or a second `HandleRateLimitUseCase` instance), and assert one request id.

## M4 — a use case depends on another module's use case

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:8`
  `from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase`
- `runtime/celestia/apps/runner_app.py:716,1179` builds and injects it.
- `designs/01-project-structure/README.md:17-19`: "A use case depends on domain entities, repository
  interfaces, API interfaces and the command bus only." "Commands … carry cross-module calls."

**Wrong behaviour.** `metering` now imports a class from `help`, so the module cannot be read, tested or wired
without the other module's use case. The Story already crosses modules the sanctioned way for the pause and
the Escalation open (`PauseFactoryCommand`, `OpenEscalationCommand`). The close should be a command too
(`CloseEscalationCommand`, runner-only flags), not a direct call. The 11-parameter constructor
(`sum_meters_usecase.py:66-79`) is the same smell: three new collaborators, two of them policy.

**Input.** n/a (structural). Verified by the import graph; `runner_app.py` is the only caller.

**Fix.** Add a `CloseEscalationCommand` (with the runner-only `opened_request_id` / `outcome`) handled by a
new handler on `CloseEscalationUseCase`; send it through the bus. That also removes the 11th constructor
parameter.

## M5 — the login release resumes while a plan wait is still on

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:365-393` never reads `budget.guard`.

**Wrong behaviour.** Two orders break the rate-limit pause:

1. Login pause first; a mid-turn session then fails with `rate_limit` before the tick. The pause command
   keeps the login reason (H1's `or`) and `budget.json` gets `guard: rate-limited` with a future reset. The
   next tick sees the login back, resumes, and the rate-limit pause is gone hours early. `_release_rate_limit`
   can no longer release (the pause is cleared), so nothing restores it.
2. Login pause first, manual timer, then the rate limit — the same outcome.

The status then reads "Running. … Guard on: rate limited." while the plan wait was meant to hold waking and
dispatch.

**Input.** `control.json` paused `REASON_LOGIN`; `budget.json` `guard: rate-limited`,
`rate_limited_until: now + 2 h`; auth `loggedIn: true`; one tick. Probe D (pass): the bus holds
`ResumeFactoryCommand`.

**Fix.** In `_release_claude_login`, close the Escalation and remove the health problem as now, but send
`ResumeFactoryCommand` only when the recomputed guard is not `BudgetGuard.RATE_LIMITED`. Let the rate-limit
release own the pause.

## M6 — "Leave the Factory paused" is an inert option

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:41,129`
  `LOGIN_KEEP = "Leave the Factory paused"` / `options=(LOGIN_OPTION, LOGIN_KEEP)`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:389` resumes on `loggedIn` alone.

**Wrong behaviour.** The second option exists only to satisfy `P_ESCALATION_OPENED.schema.json`
(`options` `minItems: 2`). If the User answers it, nothing reads the answer: the runner resumes as soon as
`claude auth status` says `loggedIn: true`. The DM is woken (`answered_by(RUNNER) = DELIVERY_MANAGER`) but it
cannot close a runner-opened Escalation (`CloseEscalationUseCase.execute` refuses `NOT_OWNER`). The answer is
a promise the product does not keep.

**Input.** User answers "Leave the Factory paused"; then logs in; one tick. No code path reads
`escalation.answered` in metering or control (grep).

**Fix.** Read the latest `escalation.answered` for the login Escalation and skip the resume when it names
`LOGIN_KEEP`; the User then clears the pause with `celestia resume`. Or drop the option and take the schema
question to the design owner (the report already flags it).

## L1 — the release catches too narrow a set

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:382,386`
  `except (FactoryError, OSError) as error:`
- `runtime/celestia/modules/help/usecases/close_escalation_usecase.py:99`
  `escalation = Escalation.of(opened)` (unguarded)

**Wrong behaviour.** `JsonlRecordRepository` turns a JSON line that parses but misses a field into
`Record.from_dict`, which raises `KeyError`/`TypeError`/`ValueError`. The rest of the tick code catches those
(for example `run_health_digest_usecase.py:160`: `except (FactoryError, OSError, KeyError, ValueError)`).
Here they escape: the tick raises every 5 s, the health problem stays and the pause never clears.

**Input.** One `escalations.jsonl` line with `{"kind": "escalation.opened", …}` missing `escalation_id`.

**Fix.** Use the codebase's four-type catch in both blocks, and guard `Escalation.of` in `close_resolved`
(return `None`, or `CF104`, for a record the rule cannot read).

## L2 — duplicated rules and a duplicated key

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:137-150`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:395-417`

**Wrong behaviour.** `_outage_start` and `_paused_for_login` exist twice, with divergent error handling (one
logs through `_control`, one logs inline; one returns `now` on a read failure, the other never reaches it).
`SCOPE_LOGIN = "claude-login"` (`handle_rate_limit_usecase.py:32`) and
`CLAUDE_LOGIN = "claude-login"` (`health_digest.py:41`) are the same value in two modules with no link.

**Fix.** Put the outage-start rule in `shared/domain/rules/` as a pure function
(`outage_start(problems, state, now)`) and alias `SCOPE_LOGIN = CLAUDE_LOGIN`. No new collaborator class, so
the plan's Risk 5 objection does not apply.

## L3 — AC 2 in the already-paused edge

- `runtime/celestia/shared/domain/rules/status_summary.py:70-77` names one reason.

**Wrong behaviour.** With a User pause already active, the login pause keeps `User asked`; the first line says
"Paused. … User asked." and no line names the login (the second only counts a health problem). `epics.md:2864`
says "the first line of `celestia status` names it" with no exception. The leader accepted this (plan Q1a) and
the spec records it; keep it recorded, but note that "a lost login is named on the status" is false in this
edge.

**Fix.** Optional: when the health problem is open and the first line cannot name it, append the login to the
second line ("1 health problem: Claude Code is not logged in."). Do not change `_state_line` without the
leader.

## L4 — "accepted and measured" has no measurement

- `plan-9-28.md:8` (leader decision): "the 5 s auth read is accepted and **measured**."
- `report-9-28.md` "Decisions applied" Q3 and the spec `## Verification` (both at `63fe6f9d`;
  `git show 63fe6f9d:.ai-aftifacts/implementation-artifacts/report-9-28.md`): "**not measured in a run**".
- `tests/uat/test-plan.md:656` `TC-9.28-01`: **NOT RUN**.

**Wrong behaviour.** A leader condition is recorded as met by the plan and as not met by the deliverable. AC 3
has no live run either. The unit gate is fine; the cost claim is not evidence.

**Fix.** Run `TC-9.28-01` on `factory-lab` (scenario 3 with the User), record the folder and the read cost, or
change the plan's word "measured" to "to measure" and add the follow-up.

## Items checked with no finding

| Prompt item | Result |
| --- | --- |
| Outage key across a restart | PASS. Real `JsonHealthProblemRepository` keeps `since`; probe E: one key across `09:12:30` and `09:53:30` and a new instance. Probe G: two `build_runner` roots on one home opened one issue. |
| Two sessions failing at once | PASS. The RPC server runs every write handler on one worker thread (`rpc_server.py:46-48`), so `health.add` and the escalation are serial. |
| Auth read exception / timeout | PASS. `ClaudeAuthProcessApi.status` turns `OSError`/`TimeoutExpired` into `CF999` (`claude_auth_api.py:73-78`); both use cases catch `FactoryError`. |
| `loggedIn: true` glitch | PASS. Logged and returned; pinned by `test_should_only_log_when_authentication_failed_but_auth_status_is_logged_in`. |
| Health problem removed on resume | PASS on the main path (`test_should_resume_and_close_the_escalation…`); FAIL in the edges of M1. |
| Health problem left on stop | No AC covers it. `StopFactoryUseCase` does not touch `health.json` or `control.json`; a later `start` keeps the pause and the first tick reconciles. Low, not counted. |
| Escalation options and default | Two options are needed by the schema; `default_safe=True` and the default words match the plan. The second option is inert (M6). |
| Status line, two reasons | One reason only (L3, M1). |
| Login `--code` fails after verification | No defect. If `_clear` fails after `status.logged_in`, the next tick reconciles on the health problem (M1's fix makes this robust). |
| `SumMetersUseCase` 11 parameters / duplicated helpers | M4, L2. |

## Gates re-run in the copy at `63fe6f9d`

| Command | Result |
| --- | --- |
| `ruff format --check` | 1182 files already formatted |
| `ruff check` | All checks passed |
| `pytest` (metering, help, control, clocks, files/repositories, domain/rules) | 3808 passed in 29.16 s |
| Targeted six files of the Story + `test_runner_app -k "authentication or login"` | 134 + 3 passed |

The full `pytest` (7244) and `node --test` were not re-run here; the report records them and the two ruff
gates plus 3808 related tests reproduce.

## Probes

All probes are in `$TMPDIR/celestia-review-blind-9-28/probes/` (copy only):

- `test_probes_9_28.py` — A: the User pause keeps the login reason. A2: the tick resumes it. B: a manual
  resume never clears the problem or the issue. C: three failures give three pauses. D: the login release
  clears a rate-limit pause. All pass.
- `test_probes_restart_9_28.py` — E: one key across two minutes and a new instance. F: two pauses in the
  User-pause edge. G: two runner roots open one issue. All pass.

No process left running. No file outside the copy changed.
