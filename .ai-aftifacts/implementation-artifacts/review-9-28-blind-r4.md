# Review: Story 9.28 — blind hunter, round 4 (final)

Range read: `92061a96...389764be`. Code commits: `5ce794b4` (test), `13cc84b8` (fix); `389764be` is docs
only. Story range `37b5ebaf...389764be`. Model deepseek-v4.1-flash, high effort, fresh context. Read-only:
no product file edited, no commit, no push, no VM, no `tests/uat/` edit, no planning edit. Worktree at
`$TMPDIR/celestia-review-blind-9-28-r4/wt` (detached at `389764be`), probes in
`$TMPDIR/celestia-review-blind-9-28-r4/probe_review_9_28_r4.py`.

**Verdict: FAIL.** 4 findings: 1 high, 2 medium, 1 low. Three of the four fixes are right on their
main path: the reset hands a logged-out plan pause to the login reason, the health `since` and the
Escalation key now share one start time, and the close retry uses the recorded key. The fourth fix
(the stale reason) resumes the Factory while the plan wait still holds, so round 2's Z4 regresses;
and the close comment still names the wrong outcome in two reachable states.

| # | Severity | One line |
| --- | --- | --- |
| H1 | High | A login recovery under a plan wait resumes the Factory: `control.json` unpaused, `budget.guard` `rate-limited`, claims allowed |
| M1 | Medium | The close comment says "The Factory stays paused." while the same tick resumed it, and while the Factory was never paused |
| M2 | Medium | "Leave the Factory paused" is still honoured only in the option's words; "keep it paused for now" writes nothing |
| L1 | Low | A reset while the login is lost and no outage record exists still resumes, so the status says `Running.` |

## H1 — the login recovery resumes under a plan wait

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:406`
  `if not paused_login:`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:409`
  `self._bus.execute(ResumeFactoryCommand())`
- `runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py:919`
  `assert _control_commands(bus) == [ResumeFactoryCommand()]` (budget `guard="rate-limited"` at `:908`)

**Wrong behaviour.** Round 3 M2 asked for `resumes = … and budget.guard is BudgetGuard.NORMAL`. Round 4
removed the guard from the release and the test now pins the opposite. Input: `control.json` paused with
`REASON_LOGIN`, one open `claude-login` problem and Escalation, `budget.json` `guard: rate-limited`,
`rate_limited_until` in the future, `auth` `loggedIn: true`, one tick. Probe
`test_probe_login_recovery_under_a_plan_guard_does_not_resume` (fails as predicted):
`assert False is True` — `control.json` is unpaused while the plan wait still holds.

This is round 2's Z4 again ("no resume while another wait holds", triage row) and it breaks AD-13
(pause waking and dispatch until the reset). It is not only a status lie: `claim_refusal`
(`runtime/celestia/shared/domain/rules/budget_guard.py:15-28`) reads the spend and the windows, never
`budget.guard`, so a wait recorded from `StopFailure` alone allows claims. Measured on the seeded
document: `guard: rate-limited`, `claim_refusal(paused=False) == None`. New work can start, hit the
limit and be cut off — the failing-turn class this Story exists to remove.

**Fix.** Pass `budget` back into `_release_claude_login` and resume only when the login pause is the
one that ends and no plan wait holds: `budget.guard is not BudgetGuard.RATE_LIMITED`. When the guard
is `RATE_LIMITED` and the reason is the login, hand the pause to the plan reason instead of leaving
the prose:
`PauseFactoryCommand(RATE_LIMIT_SCOPE, RATE_LIMIT_REASON, RATE_LIMIT_NOTICE, replace_existing=True)`
(the same `replace_existing` this round added). The status then names the plan wait, so round 3 L1's
stale "not logged in" line does not return. A daily guard (`claims-stopped`, `steps-stopped`) does
refuse claims, so resuming there is correct. Change `:919` to assert no resume for `rate-limited` and
add the app-level tick: paused for login, plan wait on, login back → `control.json` stays paused with
the plan reason and the first status line names it.

## M1 — the close comment names the wrong outcome

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:395`
  `paused_login = state is not None and state.paused and state.pause_reason == REASON_LOGIN`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:397`
  `outcome = LOGIN_RESUMED if paused_login else LOGIN_STILL_PAUSED`

**Wrong behaviour.** The comment is chosen from the pause reason *before* the tick acts, not from what
the tick did. Two reachable states give a false comment.

1. **Reset and login return in one tick.** The plan pause holds with an open outage; the login is back
   and the reset arrives. `_release_rate_limit` (`:374-379`) resumes; `_release_claude_login` then reads
   `control.json` (`:394`), which is now unpaused, so `paused_login` is false and the Escalation closes
   with `LOGIN_STILL_PAUSED`. Probe `test_probe_reset_logged_in_comment_says_resumed`: the control file
   is unpaused and the recorded outcome is `The login is back; the Factory stays paused.` The window is
   real: the health problem is written by the hook at failure time, so the state can hold the
   problem while the login returns before the next meter tick.
2. **The Factory was never paused.** After a manual resume, the cleanup still runs (Z2) with no pause
   open. Probe `test_probe_manual_resume_comment_names_the_running_factory`: comment body is
   `The login is back; the Factory stays paused.` while nothing is paused. The existing test at
   `test_sum_meters_usecase.py:851` pins the close count, not the text.

Round 3 M2 fixed "resumed while paused" and introduced "stays paused while running".

**Fix.** Decide the comment from the final state, not the reason. Resume first, then read
`_paused_state()` and close with `LOGIN_STILL_PAUSED` only when the Factory is paused; use
`LOGIN_RESUMED` otherwise (or a third constant such as `The login is back; the Factory is running.` for
the never-paused case). Assert the outcome and the comment in the `real_outside_calls`-free app test for
the reset, and in `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way`.

## M2 — the keep-paused answer is still matched by prose

- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:116`
  `words = " ".join(request.user_words.split()).casefold()`
- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:117`
  `if KEEP_PAUSED_OPTION.casefold() not in words:`

**Wrong behaviour.** Round 3 L2 said the option's exact words were required and proposed "any answer to
the runner's login Escalation that is not the login option keeps the Factory paused". Round 4 widened
the match to a substring of the option text, so `Please leave the factory paused for now.` works but
`keep it paused for now` does not. Probe `test_probe_a_paraphrased_keep_paused_answer_writes_a_user_pause`
(fails as predicted): `[] == [PauseFactoryCommand(scope='pause', reason='User asked', …)]`. The answer is
recorded, then the next tick with the login back resumes — against the User's answer. The same substring
also matches a negation: `do not leave the factory paused` writes a User pause.

**Fix.** Carry the chosen option in the decision contract (a `choice` field or the option index) and
match that, keeping `user_words` as prose. Until that design row exists, use the safe direction for a
runner Escalation that offers the keep option: pause unless the answer names the login option (match
`LOGIN_OPTION` too). Add `keep it paused for now` as a test case.

## L1 — the reset still resumes when the lost login has no record

- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:417-418`
  `if not self._login_outage_open():` `return False, None`

**Wrong behaviour.** The auth is read only while an outage shows (the health problem, the login pause or
the Escalation). The login can be lost while the plan pause holds without any of the three: the pause
stops dispatch, so no turn fails, and an external rewrite of the credential (the N4 cause) leaves no
record. At the reset, `login_known` is false and `_release_rate_limit:374` sends
`ResumeFactoryCommand`. Probe `test_probe_reset_logged_out_without_an_outage_record_pauses` (fails as
predicted): `control.json` is unpaused while `auth` answers `loggedIn: false`; `celestia status` then
says `Running.` until the first failing turn re-pauses. Bounded to the turns already woken, so low, but
it is the N4 sentence from the spec's Story section.

**Fix.** Read the auth once when `_release_rate_limit` is about to resume (the reset tick only, not every
tick), whatever the outage record says, and hand the pause to the login reason on a logged-out answer.
The cost is one `claude` call per plan reset. If the leader keeps Q3 ("no read without an outage"),
record the limit in the spec and the UAT.

## The four round-4 fixes, verdict

| Fix | Verdict | Evidence |
| --- | --- | --- |
| Reset hands a logged-out plan pause to the login reason (high r3) | **Right** on the seeded path: one pause, no resume, status names the login | `test_should_hand_the_plan_pause_to_the_lost_login_when_the_reset_arrives`; app-level reset test; `L1` for the no-record path |
| Health `since` and the Escalation key share one start (medium r3) | **Right**: two failures 11 minutes apart give one key and `since == started` | `test_should_take_the_outage_start_from_the_pause_when_no_problem_is_open`; probe restart test |
| Two close comments (medium r3) | **Wrong in two states**: names "stays paused" while running | `M1` |
| Clear the stale reason and match the keep answer (low r3) | **Wrong**: the stale reason fix is `H1`; the match is `M2` | probes |

## Requested probes

| Probe | Result |
| --- | --- |
| Rate-limit reset while logged out (status first line) | **PASS** with the outage record: the tick hands the pause to `claude-login`, no `ResumeFactoryCommand`, first line `Paused. … Claude Code is not logged in…`. **FAIL** without a record (`L1`) |
| Reset while logged in | **FAIL (M1)**: `control.json` unpaused, outcome `The login is back; the Factory stays paused.` |
| Two failures 11 minutes apart | **PASS**: one key `runner:claude-login:2026-11-02T09:05`, `health.since` equal |
| The two close comments | **FAIL (M1)**: wrong outcome in the reset and manual-resume states; right for a User or plan pause |
| Login recovery under a budget guard | **FAIL (H1)**: the Factory resumes with `guard: rate-limited`; claims are allowed |
| A "keep paused" answer, different wording | **FAIL (M2)**: no `PauseFactoryCommand` |
| Stop/start mid-outage | **PASS**: `control.json`, `registry/health.json` and `escalations.jsonl` survive; a new target reads the same start and key (probe restart test) |

## Verification

- Read at `389764be` in a separate worktree; `git status` clean there.
- Target suite at that head: `test_handle_rate_limit_usecase.py`, `test_sum_meters_usecase.py`,
  `test_pause_factory_usecase.py`, `test_record_decision_usecase.py`, `test_status_summary.py` —
  **113 passed**. The r4 app-level tests: 6 passed (`-k "login or plan_pause or reset"`).
- Four probes assert the desired behaviour and fail on this code: `H1`, `M1` (two probes), `M2`, `L1`.
  The restart probe passes. Probe names are in the findings.
- The report's gates at `13cc84b8` (7266 passed, ruff and node green) are not re-run here; only the
  touched files were re-run.
- Not verified: UAT `TC-9.28-01` is NOT RUN (needs the User at the browser and the VM); the 5 s auth read
  is unit-gated only.

## Old findings and accepted edges not re-raised

- Round 1 Z7 (`help` import in `SumMetersUseCase`, 11 parameters) stays open with the proposed
  `CloseEscalationCommand` design row.
- Round 3's reason-as-prose note and the `pause_reasons` removal are unchanged; `control.json` stays
  inside `control.schema.json`.
- Edge round-1 E5 (a second outage in the same minute reuses a closed Escalation) stays open.
- The design notes queued for the epic close (`hooks.md:38`, `modules.md:143`, `obligations.md:87`) are
  unchanged by this round.
- Round-1 L3 (AC 2 does not name the login under an active User pause) is a leader-accepted edge.
