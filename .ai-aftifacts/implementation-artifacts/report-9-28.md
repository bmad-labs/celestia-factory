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

## Round 2

Base: `63fe6f9d`. Triage: `triage-9-28-r1.md` (Z1–Z8). Head:
`b8bc03b9ec290b57171a0da5e810225d3950aee1` on
`story/9-28-a-lost-claude-login-pauses-the-factory`.

### Z1 — a User pause survives a login recovery

Fixed. `ControlState.pause_reasons` is the set of open reasons; `pause_reason` is the displayed one.
`to_document` writes both, and reads a file that only holds `pause_reason` as a one-reason set.
`PauseFactoryUseCase` adds the reason and orders the display: the User's own, then the login, then a
plan wait. `ResumeFactoryCommand(reason=…)` releases one reason: `ResumeFactoryUseCase` keeps the
pause while another reason remains and returns `Paused. Another reason keeps the Factory paused.`;
no reason means the User's resume and clears everything.

Tests: `test_control.py` set round trip and User display; `test_pause_factory_usecase.py` User plus
login, login over a plan wait, one entry per repeated reason; `test_resume_factory_usecase.py` partial
release keeps the pause and the last release unpauses; `test_factory_commands.py` the handler path;
`test_sum_meters_usecase.py::test_should_keep_the_user_pause_when_the_login_comes_back`; app-level
`test_runner_app.py::test_should_keep_the_user_pause_when_the_login_comes_back` leaves `control.json`
paused with `["User asked"]`.

Red: the reason field was a string, so the partial release could not exist (`TypeError` on
`ResumeFactoryCommand(reason=…)`); the app-level test read `paused: false` when the login returned.

### Z2 — cleanup whatever ended the pause

Fixed. `_release_claude_login` reads the auth state while an outage shows: the `claude-login` problem,
the login reason, or an open login Escalation. When the login is back it closes the Escalation and
removes the problem even when no login pause is open; the resume happens only with the login reason
open. The Escalation is found by its `runner:claude-login:` opening record, so a retry after the
problem is gone still closes the right issue.

Tests: `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way`;
the earlier "no read on a User pause" test now seeds no outage, because an outage must read.

### Z3 — one pause command per reason

Fixed. `_login_lost` sends `PauseFactoryCommand` only when `REASON_LOGIN` is not in the open set.
Test: `test_should_send_no_pause_again_when_the_login_reason_is_already_open`.

### Z4 — no resume while another wait is on

Fixed. The rate-limit release names `RATE_LIMIT_REASON` and returns false while another reason is
open; the login release returns false and keeps its pause while the budget guard is not `NORMAL`.
Tests: `test_should_keep_the_pause_when_the_budget_guard_is_still_on`, and the rate-limit tests now
pin `ResumeFactoryCommand(RATE_LIMIT_REASON)`.

### Z5 — the keep-paused option is real

Fixed. `KEEP_PAUSED_OPTION` lives in `shared/domain/rules/escalation.py`. `RecordDecisionUseCase`
takes the bus; when the answered Escalation is the runner's own and the User's words are that option,
it sends `PauseFactoryCommand()` (the User pause). A User reason outranks the login, so the next tick
does not resume.
Tests: `test_record_decision_usecase.py` keep-paused writes one User pause and another option writes
none; the Z1 tick tests prove the pause survives a logged-in tick.

### Z6 — the one-Escalation test can fail

Fixed. `FakeHealth.add` keeps the open problem's `since`, as the real store does. The 20-failure test
seeds `since = NOW - 5 min` and pins the key `runner:claude-login:2026-11-02T09:07`, so a mutant that
keys by the clock writes `09:12` and dies.

### Z7 — the `help` import (not done; design row reported)

Not fixed, per the triage rule. There is no close command on the bus: `modules.md` lists
`CloseEscalationUseCase` only as a use case behind `agent.escalation.open` with `close: true`, and
`help/commands/` holds `OpenEscalationCommand` alone. Dropping the import therefore needs a new
command, and a new command needs a design row. Proposed row for the help module, for the leader:

| Command | Sent by | Handler | Payload |
| --- | --- | --- | --- |
| `CloseEscalationCommand` | `metering` (the login release) | `CloseEscalationHandler` delegates to `CloseEscalationUseCase.close_resolved` | `{opened_request_id, request_id, outcome}` |

Until that row exists, `SumMetersUseCase` keeps the `help.usecases.close_escalation_usecase` import
and its 11 constructor parameters (unchanged this round).

### Z8 — the pins

Fixed. Added: the scope and reason literals (`test_should_name_the_login_scope_and_reason…`), the
outage-start precedence (health `since` over `paused_at`, `paused_at` when no problem), the close and
remove failure branches (`resume anyway` with a warning, no raise), and `CF104` for a close request id
reused with another outcome. The outage key is pinned by the 20-failure test and the two precedence
tests.

### Round 2 gates

`AGENTS.md` §9, in order, on `b8bc03b9`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1183 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7265 passed in 732.02 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

### Round 2 deviations

1. **`control.json` gains `pause_reasons`.** `designs/06-data-modeling/control.schema.json` has
   `additionalProperties: false` and one `pause_reason` string. The set is what Z1 asks for; the schema
   needs the same field at the epic close. No design file was edited.
2. **The display precedence is written in the control module, not the shared entity.** `PauseTerms`
   carries the scope, so `PauseFactoryUseCase` orders the reasons (User, login, rest); the entity only
   keeps the User reason first as a safeguard. This avoids a `shared/domain` constant for the login
   sentence.
3. **The keep-paused choice is matched by its words.** The decision contract carries free text, not an
   option id. The runner's own Escalation offers the option, and the comparison ignores case, spacing
   and a trailing period.
4. **Z7 stays open** with the design row above.

## Round 3

Base: `dbaa1278`. Contract correction: `control.schema.json` has `additionalProperties: false` and one
`pause_reason`, so `pause_reasons` broke the record shape. Head:
`a58a90d86e4d2504b9993205bc1f5d613b5fa48d` on
`story/9-28-a-lost-claude-login-pauses-the-factory-and-asks-once`.

Fixed: `pause_reasons` is gone from `ControlState` and from `control.json`. The pause is one
`pause_reason`, and the writers keep the precedence:

1. **Login failure** (`handle_rate_limit_usecase.py`): the pause command is sent only when
   `control.json` is not paused. A Factory paused for any other reason stays as it is: no pause, no
   overwrite. The health problem and the one Escalation per outage are still written on every failure.
2. **User pause** (`pause_factory_usecase.py`): the User's terms always write their reason, whatever is
   open, because the User's intent dominates. A runner pause writes only while the Factory runs, so it
   never overwrites the User's words.
3. **Login recovery** (`sum_meters_usecase.py` tick): the cleanup runs while an outage shows. The
   resume happens only when `pause_reason` is the login reason and the budget guard is `NORMAL`;
   another reason leaves the pause and only removes the problem and closes the Escalation with the
   comment.
4. **Manual resume**: `ResumeFactoryCommand` clears the pause (no partial release); the login cleanup
   runs on the next tick because the `claude-login` problem or the open Escalation still shows (Z2).

Round-2 tests kept, adjusted to the single field: the User pause survives a login recovery (unit and
app level), cleanup after a foreign release, no repeated pause, no resume under a plan wait, the
keep-paused answer writes a User pause. Removed: the set round-trip tests, the partial-release tests
and the `ResumeFactoryCommand(reason=…)` payload. New: the writer precedence tests (User over login,
plan reason kept when the login pauses second, User over login at the writer).

Note on the words: the reason field stays plain prose, as `control.jsonc` says and AC 2 needs. The
User reason is `User asked` (`DEFAULT_PAUSE_REASON`) and the login reason is
`Claude Code is not logged in; run \`celestia login\`.` The four rules compare those values; the
leader's `user` and `claude-login` name the two categories, and the login scope is `claude-login`.

### Round 3 gates

`AGENTS.md` §9, in order, on `a58a90d8`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1183 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7262 passed in 907.68 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

### Round 3 open

- Z7 stays open: the `CloseEscalationCommand` design row above.
- The reason values are prose, not the tokens `user` / `claude-login`; see the note above.
- UAT `TC-9.28-01` still NOT RUN.

## Round 4

Base: `92061a96` plus the close-retry pin `5ce794b4`. Head:
`13cc84b8cd478ccd2d9ee3d93c58d355bc9877bf` on
`story/9-28-a-lost-claude-login-pauses-the-factory`.

Fixed, blind r3 rows:

1. **Rate-limit reset while the login is lost (high).** `SumMetersUseCase` reads the auth once per
   tick, before either release, when an outage shows. If the plan wait ends and the login is out, the
   plan pause hands its reason to `claude-login` (`PauseFactoryCommand(..., replace_existing=True)`)
   and nothing resumes; the status first line names the login. An unreadable state also holds the
   pause. Tests:
   `test_should_hand_the_plan_pause_to_the_lost_login_when_the_reset_arrives` and the app-level
   `test_should_keep_the_plan_pause_as_a_login_pause_when_the_reset_arrives_logged_out` (real bus,
   real `control.status`). The old rate-limit release tests now pass `logged_in=True`.
2. **One time source for the key (medium).** `_login_lost` records the health problem at `started`,
   the same moment the Escalation key names. Test:
   `test_should_take_the_outage_start_from_the_pause_when_no_problem_is_open` now runs two failures
   eleven minutes apart and asserts one key and `health.since == started`.
3. **The close comment (medium).** `LOGIN_RESUMED = "The login is back; the Factory resumed."` and
   `LOGIN_STILL_PAUSED = "The login is back; the Factory stays paused."`; the release picks the one
   that happened. Both texts are pinned in `test_sum_meters_usecase.py`.
4. **The stale reason and the keep-paused answer (low).** A login recovery clears the login pause even
   while a budget guard holds, so no stale "not logged in" line survives; the guard still stops
   claims. `RecordDecisionUseCase` matches `KEEP_PAUSED_OPTION` inside the User's words (normalized),
   not only an exact sentence. Tests:
   `test_should_clear_the_login_pause_when_the_budget_guard_still_holds` and
   `test_should_write_a_user_pause_when_the_answer_wraps_the_keep_option`.

Also committed: the close-retry pin `test_should_close_the_escalation_by_its_recorded_key_when_the_first_close_failed`.
It is red with `_open_login_request_id() or` dropped (`([], []) != ([], [57])`) and green with it.

The `pause_reason` model is unchanged: one field, no `pause_reasons`, no schema edit. The new
`replace_existing` field is on `PauseFactoryCommand` only (in-process, not a record).

### Round 4 gates

`AGENTS.md` §9, in order, on `13cc84b8`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1183 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7266 passed in 520.50 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

### Round 4 open

- Z7 still needs the `CloseEscalationCommand` design row.
- The reason values stay prose (`User asked`, the login sentence), not the tokens `user` /
  `claude-login`.
- UAT `TC-9.28-01` still NOT RUN.

## Round 5

Base: `389764be` plus the three round-4 pins. Head:
`a5b5a40ac15f5f39c8976a1de80cff3ece386d15` on
`story/9-28-a-lost-claude-login-pauses-the-factory`.

The resume decision moved to one place: `ControlState.resume_decision(released_reason, budget_guard,
auth)` in `shared/domain/entities/control.py`, with `ResumeDecision` (`resume`, `cleanup`,
`relabel_login`, `outcome`). The table:

| State | Auth | Guard | Decision |
| --- | --- | --- | --- |
| login pause | logged in | `NORMAL` | resume, cleanup, "The login is back; the Factory resumed." |
| login pause | logged in | `RATE_LIMITED` | stay, cleanup, "…stays paused: the plan rate limit." |
| login pause | logged in | `STEPS_STOPPED`/`CLAIMS_STOPPED` | stay, cleanup, "…stays paused: the budget guard." |
| login pause | logged out | any | stay, no cleanup, relabel the plan pause to the login |
| login pause | unreadable (`None`) | any | stay, no cleanup, no relabel |
| another reason, or running | logged in | any | no resume, cleanup only ("…stays paused.") |

Both release paths call it: `_release_rate_limit` (with its own reason) and `_release_claude_login`
(with the login reason). The texts live beside the table in `control.py`; `REASON_LOGIN` is the same
`LOGIN_PAUSE_REASON`.

Rows fixed:

1. **High — resume under a plan wait.** The table keeps the pause when the guard is `RATE_LIMITED` or a
   spend guard. App test:
   `test_should_keep_the_login_pause_when_the_tick_sees_the_login_back_under_a_plan_wait` asserts
   `claim_refusal(budget, paused=True)` is set, the first line names the login and the second names the
   guard.
2. **Medium — the close comment.** The decision carries the one `outcome` the caller uses. Pinned:
   resumed text (recovery test), plan text (guard test), stays-paused text (User pause and the
   never-paused cleanup).
3. **Medium — the keep-paused paraphrase.** `names_keep_paused` matches the option's meaning (a keep
   verb and "paused"), or its own line. Tests: exact, wrapped, and the paraphrase "keep it paused for
   now".
4. **Low — a reset logged out with no outage record.** The reset reads the auth when the tick has not
   read it; logged out, it writes the login pause with `replace_existing`. Test:
   `test_should_pause_for_the_login_when_the_reset_arrives_logged_out_with_no_outage_record` and the
   app-level `test_should_pause_for_the_login_when_the_tick_resets_a_plan_wait_logged_out` (status
   names the login, not `Running.`).

Round-4 pins kept: the unreadable hold at the reset (one auth read now, the reset reuses it), the
`DEFAULT_PAUSE_REASON` guard on `replace_existing`, and the single read on the reset path.

### Round 5 gates

`AGENTS.md` §9, in order, on `a5b5a40a`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1183 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7273 passed in 425.64 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

### Round 5 open

- Z7 still needs the `CloseEscalationCommand` design row.
- The reason values stay prose (`User asked`, the login sentence), not the tokens `user` /
  `claude-login`.
- The keep-paused match is meaning-based because the decision contract has no option id; a future
  option id would make it exact.
- UAT `TC-9.28-01` still NOT RUN.

## Round 6

Base: head `8e855762` (the round-4 pins and the round-5 option work were uncommitted there) plus
this batch's rows. Head: `50a315dc69763529b7336daaac41b733f5ac107b` on
`story/9-28-a-lost-claude-login-pauses-the-factory`.

**Lint at `8e855762`.** The verifier was right: `ruff check` failed with `I001` at
`runtime/celestia/apps/test_runner_app.py:1`. That head was never a gate head (the gate ran at
`a5b5a40a`), and the import block is sorted now; `ruff check runtime/celestia/apps/test_runner_app.py`
passes.

Rows fixed:

1. **M3 — keep-paused matching.** `names_keep_paused` no longer matches meaning: the answer must be
   the option label exactly (case and spacing normalized); anything else is no instruction. Tests:
   exact label, upper case with spaces, a wrapped label (no pause), a paraphrase (no pause) and the
   negation "do not leave the factory paused" (no pause). The decision record still carries no option
   id, so the label is the only stable token; a future option id would make it structural.
2. **M1 — the comment describes the state after the tick.** The login release takes
   `resumed_before` from the rate-limit release and picks `LOGIN_RESUMED` when it or its own resume
   cleared the pause, otherwise the decision's stay text. Test:
   `test_should_say_the_factory_resumed_when_an_earlier_release_resumed_this_tick` (rate reset and
   login cleanup in one tick) asserts the resumed outcome.
3. **M2 — the reason names the actionable blocker.** When the login is back and a guard holds, the
   login release writes a pause with the guard's reason (`PLAN_PAUSE_REASON` or
   `BUDGET_PAUSE_REASON`, `replace_existing=True`), removes the problem and closes with the guard
   text. The app test now expects the plan reason in `control.json` and the plan reason in the first
   status line, with the guard on the second.
4. **M3 (semantic) — the login loss outranks a plan pause in the reason.** On
   `authentication_failed`, a plan-paused Factory takes the login reason
   (`replace_existing=True`); a User pause keeps its words. The plan guard is untouched. Tests:
   `test_should_relabel_a_plan_pause_to_the_login_when_the_login_is_lost`, and the app test
   `test_should_name_the_login_over_a_plan_pause_and_keep_the_plan_guard` asserts the first line
   names the login and `claim_refusal(budget, paused=False) == "CF409"`.

Round-5 rows in this batch: the guard table is pinned for all four values in `test_control.py`
(`normal` resumes with the resumed text; `rate-limited` stays with the plan words; `claims-stopped`
and `steps-stopped` stay with the budget words and the budget reason), and the four close-comment
literals are pinned exactly.

### Round 6 gates

`AGENTS.md` §9, in order, on `50a315dc`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1183 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7283 passed in 437.10 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

### Round 6 open

- Z7 still needs the `CloseEscalationCommand` design row.
- The keep-paused choice is the option label, not an id; the decision contract has no option id.
- UAT `TC-9.28-01` still NOT RUN.

## Round 7

Base: `aecbb1f0`. Head: `bee4b0211667324ecb5a797a5f3dce671a129401` on
`story/9-28-a-lost-claude-login-pauses-the-factory`.

Rows fixed:

1. **M1 — the comment after a manual resume.** The login release now picks:
   `LOGIN_RUNNING` when the state it reads is already unpaused (a manual resume before the tick);
   `LOGIN_RESUMED` when this release or the same tick's rate-limit release resumed it; the decision's
   stay text otherwise. `LOGIN_RUNNING = "The login is back; the Factory is running."`. Test:
   `test_should_say_the_factory_is_running_when_a_manual_resume_preceded_the_tick`; the
   "pause ended another way" cleanup test now pins the running text too.
2. **M2 — the keep-paused match.** There is still no option id in `P_DECISION` (the record carries
   `user_words`), so the match is the known label on word boundaries, plus the keep paraphrase
   (`keep|leave|stay|hold` … `paused`), with a negator before the choice rejected ("do not …",
   "never", "no") and "unpaused" rejected because `unpaused` holds no whole `paused` word. Tests: exact
   label, upper case, wrapped label, paraphrase, negation, "unpaused", and unrelated text.
3. **Low — the budget reason.** `BUDGET_PAUSE_REASON` is now
   `"The budget guard is on; the Factory waits for the next day or the User."`, which is true at a
   90 % claims-stopped guard. Pinned by
   `test_should_name_the_budget_guard_without_claiming_the_budget_is_spent`; the guard table keeps
   using it for `claims-stopped` and `steps-stopped`.

`LOGIN_RUNNING` joins the pinned close-comment literals.

### Round 7 gates

`AGENTS.md` §9, in order, on `bee4b021`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1183 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7286 passed in 435.41 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

### Round 7 open

- Z7 still needs the `CloseEscalationCommand` design row.
- The keep-paused choice is matched from text; an option id in the decision contract would make it
  exact.
- UAT `TC-9.28-01` still NOT RUN.



