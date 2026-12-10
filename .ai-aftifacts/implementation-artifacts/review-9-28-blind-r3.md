# Review: Story 9.28 — blind hunter, round 3 (final)

Range read: `92061a96` (`docs(9-28): record round 3 and the single-reason pause`). Round-3 diff
`dbaa1278...92061a96`; the code commit in it is `a58a90d8`. Story range `37b5ebaf...92061a96`. Model
deepseek-v4.1-flash, high effort, fresh context. Read-only: no product file edited, no commit, no push, no
VM, no `tests/uat/` edit, no planning edit. Probes ran in `$TMPDIR/celestia-review-blind-9-28-r3/`; the probe
file is `probe_review_9_28_r3.py` there.

**Verdict: FAIL.** 5 findings: 1 high, 2 medium, 2 low. The single-reason model meets Z1, Z2, Z3 and Z5 on
the main path and keeps `control.json` inside `control.schema.json`. It regresses Z4 in the mirror case: a
rate-limit pause held while the login is lost resumes the Factory at the reset. The Escalation also records
"the Factory resumed" when another reason keeps it paused.

| # | Severity | One line |
| --- | --- | --- |
| H1 | High | A rate-limit pause plus a lost login: the reset resumes the Factory, so every turn fails with the status "Running" |
| M1 | Medium | The outage key and the health `since` disagree at the first failure, so one outage can open two Escalations |
| M2 | Medium | The Escalation closes with "The login is back; the Factory resumed." while a User pause or a guard keeps it paused |
| L1 | Low | After a guarded recovery the pause reason still says "not logged in" although the login is back |
| L2 | Low | "Leave the Factory paused" is honoured only in the option's exact words; a paraphrase resumes at the next tick |

## H1 — the rate-limit reset resumes a Factory whose login is lost

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:119`
  `if state is None or not state.paused:`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:347`
  `if state is None or not state.paused or state.pause_reason != RATE_LIMIT_REASON:`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:373` `if not status.logged_in:` then
  `return False`

**Wrong behaviour.** The plan limit pauses first with `REASON`. A turn then fails `authentication_failed`
and the login is gone. `_login_lost` sees `state.paused` and takes **no** login pause (`:119`), so the single
`pause_reason` stays the rate-limit sentence. `_record` still marks `rate_limited_until`. At the reset,
`_release_rate_limit` sees the rate-limit reason and sends `ResumeFactoryCommand` (`:347`). The login release
runs after it in the same tick, reads `loggedIn: false`, and returns without pausing (`:373`). The Factory
now runs with every turn failing, and `celestia status` prints `Running.` — the N4 symptom this Story exists
to remove.

Round 2 held this case: `b8bc03b9` added the login reason to the set when it was absent, and the rate-limit
release returned false while another reason was open. The round-3 move to one reason lost that guard, and
`_login_lost` was widened from "not already paused for the login" to "not paused at all".

**Input.** `budget.json` `guard: rate-limited`, `rate_limited_until` past, `control.json` paused with
`REASON`, one open `claude-login` problem, `auth` `loggedIn: false`, one tick. Probe A (fails as predicted):
`AssertionError: ... Left contains one more item: ResumeFactoryCommand`.

**Fix.** Keep the precedence the triage states: User > login > rate limit.
1. `handle_rate_limit_usecase.py:119` pauses when no pause is open **or** the open reason is `REASON`:
   `if state is None or not state.paused or state.pause_reason == REASON:`
2. Let the writer apply the rank. `PauseTerms` carries a rank (User 0, login 1, rate limit 2) and
   `PauseFactoryUseCase` writes `terms.reason` when the Factory runs or `terms.rank` is not greater than the
   open reason's rank. The reasons must move to a shared rule (`shared/domain/rules/pause_reasons.py`) so the
   `control` module can rank the prose without importing `metering`; add the design row at the epic close.
3. Tests: plan pause + `loggedIn: false` at the reset → no `ResumeFactoryCommand`, reason becomes the login;
   plan pause + login back at the reset → one resume; the health problem and Escalation unchanged.

## M1 — one outage can open two Escalations

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:117`
  `started = self._outage_start(now)`
- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:121`
  `self._health.add(CLAUDE_LOGIN, REASON_LOGIN, now)`
- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:126`
  `request_id=f"{OUTAGE_KEY}{started:{DIGEST}}",`

**Wrong behaviour.** The key comes from `started`, but the health problem is stamped `now`. When the health
problem is absent and the pause reason is the login one, `started` is the pause's `paused_at`, while the
problem written this turn carries `now`. The next failure's `_outage_start` reads the **new** `since` and
builds a second key. One outage then opens two issues, against AC 1's "opens one Escalation" and the spec's
"every later failure of the same outage writes nothing".

The state is reachable without a human: a crash between the pause write (`_login_lost:120`, through the bus)
and the health write (`:121`); the real repository rewrites `registry/health.json` when it cannot read it;
or a guarded recovery that removed the problem while the pause stayed (L1).

**Input.** `control.json` paused with the login reason, `paused_at 08:00`, no health problem, `auth`
`loggedIn: false`; two failures at `09:12:30` and `09:13:30`. Probe D (fails as predicted):
`['runner:claude-login:2026-11-02T08:00', 'runner:claude-login:2026-11-02T09:12']`.

**Fix.** Stamp the health problem with the same value the key uses: `self._health.add(CLAUDE_LOGIN,
REASON_LOGIN, started)`. Add a test with no seeded problem and two failures in different minutes, and assert
one key.

## M2 — the Escalation says "resumed" when the Factory stays paused

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:50`
  `LOGIN_RESUMED = "The login is back; the Factory resumed."`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:377`
  `self._close_escalation.close_resolved(key, f"{key}:closed", LOGIN_RESUMED)`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:385`
  `if state is None or not state.paused or state.pause_reason != REASON_LOGIN:`

**Wrong behaviour.** The close runs before the pause decision. With a User pause, or with a budget guard
still on, the tick removes the problem, closes the issue and records `escalation.closed` with
`LOGIN_RESUMED` — then returns without resuming. The issue and the record tell the User the Factory is
running; it is not. `test_should_keep_the_user_pause_when_the_login_comes_back`
(`test_runner_app.py:1721`) checks the pause and the close count but not the outcome or the comment
(`:1773`).

**Input.** `control.json` paused `User asked`, one open `claude-login` problem and Escalation, `auth`
`loggedIn: true`, one tick. The comment body holds `The login is back; the Factory resumed.` while
`control.json` stays paused.

**Fix.** Decide first, close with the matching outcome:
`resumes = state is not None and state.paused and state.pause_reason == REASON_LOGIN and budget.guard is
BudgetGuard.NORMAL`; close with `LOGIN_RESUMED` when `resumes`, else a second constant such as
`LOGIN_BACK = "The login is back; the Factory stays paused."`; remove the problem; resume only when
`resumes`. Assert the outcome and the comment in the User-pause test and in the guard test.

## L1 — the pause reason names a login that is back

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:387`
  `if budget.guard is not BudgetGuard.NORMAL:`
- `runtime/celestia/shared/domain/rules/status_summary.py:70`
  `if _reason_is_new(state, pause_reason):`

**Wrong behaviour.** When the login returns while the daily or plan guard still holds, the tick removes the
problem and closes the Escalation but keeps the login reason. `celestia status` then prints `Paused. … Claude
Code is not logged in; run \`celestia login\`.` for a login that is back. Probe B (fails as predicted) reads
the reason after the tick. The same stale reason feeds `_outage_start` if the problem is later gone (M1).

**Fix.** When the login is back and the guard holds, write the guard's reason through the existing pause path
(a `budget-guard` / `plan-wait` `PauseTerms`) instead of leaving the login sentence. As a second guard, let
the status name the login from the open `claude-login` problem, not from the stored reason.

## L2 — "Leave the Factory paused" only in the option's words

- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:116`
  `if request.user_words.strip().rstrip(".").casefold() != KEEP_PAUSED_OPTION.casefold():`

**Wrong behaviour.** The option's exact words write the User pause; any other wording of the same answer
writes nothing. The Escalation is then answered, and the next tick with the login back resumes — against the
User's answer. The UAT exercises the login only, not this choice.

**Input.** The login Escalation, `user_words: "keep it paused for now"`. Probe C (fails as predicted):
`assert [] != []` — no `PauseFactoryCommand`.

**Fix.** Carry the chosen option (a `choice` field on the decision contract, or the option text in its own
field) and match it, not the prose. Until that row exists, use the safe direction: any answer to the runner's
login Escalation that is not the login option keeps the Factory paused.

## Z1–Z6 against the round-3 head

| Item | Result | Evidence |
| --- | --- | --- |
| Z1 User pause during the login pause, then login back | PASS | `pause_factory_usecase.py:69-71` writes the User reason; `test_sum_meters_usecase.py:811`; `test_runner_app.py:1721` |
| Z1b login pause during a User pause (no overwrite) | PASS | `handle:119`; `test_should_keep_the_user_reason_when_a_runner_pause_comes_second` |
| Z2 cleanup after a manual resume or a foreign release | PASS | `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way` |
| Z3 one pause command per outage | PASS | `test_should_send_no_pause_again_when_the_login_outage_already_paused`; `handle:119` |
| Z4 no resume while another wait holds | PASS for the login release; **FAIL** for the rate-limit release (H1) | `test_should_keep_the_pause_when_the_budget_guard_is_still_on`; probe A |
| Z5 the keep-paused option is real | PASS for the option's words; L2 for a paraphrase | `test_record_decision_usecase.py:355`; probe C |
| Z6 the one-Escalation test can fail | PASS | `FakeHealth` keeps `since`; key pinned to `2026-11-02T09:07`; M1 is a different state |

## Requested probes

| Probe | Result |
| --- | --- |
| User pause during the login pause, then login back | PASS: `control.json` stays paused with `User asked`; the problem is removed and the Escalation closed once |
| Login pause during a User pause | PASS: no reason overwrite; the health problem and the one Escalation are still written |
| Rate-limit pause, then login failure | **FAIL (H1)**: the reset resumes; the status says `Running` |
| Manual resume while logged out | Accepted (Q2): the next failed turn re-pauses with the same key; the tick does not re-pause on its own |
| Two failures in one tick | PASS: one health entry, one key (20-failure test; the RPC server serialises the write handlers) |
| Stop/start mid-outage | PASS by persistence: `control.json`, `registry/health.json` and `escalations.jsonl` survive; no test pins it |
| Status line for each reason | Login: PASS (`Paused. … Claude Code is not logged in…`). The compound User/plan case is the round-1 accepted edge (L3 and edge #5); H1 adds the `Running` case |
| The "keep paused" answer | PASS for the option's words; L2 for a paraphrase |
| Health problem and Escalation closed exactly once | PASS: the close and the removal are idempotent; a failed close or removal self-heals on the next tick (M2 is the comment, not the count) |

## Verification

- Read at `92061a96` in a separate worktree. `git status` clean after the probes.
- Target suite at that head: `test_handle_rate_limit_usecase.py`, `test_sum_meters_usecase.py`,
  `test_pause_factory_usecase.py`, `test_record_decision_usecase.py`, `test_status_summary.py` — **110
  passed**.
- Four probes assert the desired behaviour and fail on the current code: H1, M1, L1, L2. Each failure is
  quoted in its finding. Probe names: A `test_probe_rate_limit_pause_then_lost_login_keeps_the_factory_paused_at_the_reset`,
  B `test_probe_stale_login_reason_is_replaced_when_the_login_is_back_under_a_guard`,
  C `test_probe_a_paraphrased_keep_paused_answer_writes_a_user_pause`,
  D `test_probe_one_outage_keeps_one_escalation_key_when_the_health_was_gone`.
- The report's gates at `a58a90d8` (7262 passed, ruff and node green) are not re-run here; only the touched
  files were re-run.
- Not verified: UAT `TC-9.28-01` is NOT RUN (needs the User at the browser and the VM); the 5 s auth read is
  unit-gated only.

## Old findings and accepted edges not re-raised

- Round-1 L3 (AC 2 does not name the login under an active User pause) is a leader-accepted edge. It is not
  re-raised; H1's `Running` case is the new part.
- Edge round-1 E5 (a second outage in the same minute reuses a closed Escalation) stays open with its
  seconds-granularity fix; not re-raised.
- Z7 (the `help` import in `SumMetersUseCase`, 11 parameters) stays open with the proposed
  `CloseEscalationCommand` row; not re-raised.
- The design notes queued for the epic close (`hooks.md:38`, `modules.md:143`, `obligations.md:87`) are
  unchanged by this round.
