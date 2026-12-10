# Review: Story 9.28 — blind hunter, round 5 (final)

Range read: `389764be...8e855762`. Code commit: `a5b5a40a` (the one resume table); `8e855762` is docs
only. Story range `37b5ebaf...8e855762`. Model deepseek-v4.1-flash, high effort, fresh context. Read-only:
no product file edited, no commit, no push, no VM, no `tests/uat/` edit, no planning edit. Own worktree at
`$TMPDIR/celestia-review-blind-9-28-r5/wt` (detached at `8e855762`, `git status` clean); probes in
`$TMPDIR/celestia-review-blind-9-28-r5/probe_review_9_28_r5.py`.

**Verdict: FAIL.** 4 findings: 0 high, 3 medium, 1 low. The table does close every resume path: the two
`ResumeFactoryCommand()` call sites both sit behind `resume_decision`, no probe resumed with a lost login or
a live plan wait, and no probe wrote two close comments. The table is wrong at its edges: it cannot tell
"running" from "paused for another reason", so a running Factory closes with "stays paused"; it leaves the
login sentence as the pause reason after the login is back under a guard, so the status lies; and the failure
path that loses the login under a plan pause still names the plan first (AC 2).

| # | Severity | One line |
| --- | --- | --- |
| M1 | Medium | The close comment says "The Factory stays paused." in two states where the Factory runs |
| M2 | Medium | With a plan guard the login pause closes as the plan wait but the status first line still says "not logged in"; a spend guard keeps the login pause at all |
| M3 | Medium | A login lost under a plan pause never takes the pause reason, so AC 2's first status line names the plan, not the login |
| L1 | Low | The keep-paused match also takes a negation and "unpaused" |

## M1 — the close comment says "stays paused" while the Factory runs

- `runtime/celestia/shared/domain/entities/control.py:107`
  `if not self.paused or self.pause_reason != released_reason:`
- `runtime/celestia/shared/domain/entities/control.py:108`
  `return ResumeDecision(False, True, False, LOGIN_STAYS_PAUSED)`
- `runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py:879`
  `assert closed.fields["outcome"] == LOGIN_STAYS_PAUSED` (the never-paused test, pinned this round)

**Wrong behaviour.** One branch covers "running" and "paused for another reason". Two reachable states then
close with false words.

1. **A manual resume.** The User resumed, the login comes back, the outage records still show. The tick
   removes the problem and closes the Escalation with `The login is back; the Factory stays paused.` while
   `control.json` says unpaused. Probe `test_probe_manual_resume_close_text_names_the_running_factory`
   fails: outcome `The login is back; the Factory stays paused.`, expected the running words.
2. **Reset and login back in one tick.** The plan pause holds with an open outage; the reset and the login
   arrive together. `_release_rate_limit` resumes (`:369`), then `_release_claude_login` reads the now
   unpaused state (`:402`) and closes with the same false words. Probe
   `test_probe_reset_logged_in_under_a_plan_pause_close_text` fails on the outcome after its
   `store.read(CONTROL)["paused"] is False` assertion passed.

This is round 4's M1, now pinned instead of fixed. Round 4 asked for a third constant for the never-paused
case; the new test at `:879` locks the wrong one.

**Fix.** Split the branch on `self.paused` before the reason:

```python
if not self.paused:
    return ResumeDecision(False, True, False, LOGIN_RUNNING)
if self.pause_reason != released_reason:
    return ResumeDecision(False, True, False, LOGIN_STAYS_PAUSED)
```

with `LOGIN_RUNNING = "The login is back; the Factory is running."` beside the other texts in `control.py`.
Change `test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way` to assert
`LOGIN_RUNNING`, and add the app-level reset case that asserts the close text, not only the pause.

## M2 — the login pause keeps the login words under a guard

- `runtime/celestia/shared/domain/entities/control.py:113`
  `outcome = (` … `LOGIN_STAYS_PAUSED_PLAN if budget_guard is BudgetGuard.RATE_LIMITED else LOGIN_STAYS_PAUSED_BUDGET`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:407`
  `if decision.cleanup:` (the health problem is removed and the Escalation closed)
- `runtime/celestia/apps/test_runner_app.py:1867`
  `assert lines[0].endswith(REASON_LOGIN)` (the login is back at this point: `FakeAuth(logged_in=True)`)

**Wrong behaviour.** (a) The login returns while a plan guard holds. The tick removes the `claude-login`
problem and closes the Escalation with `The login is back; the Factory stays paused: the plan rate limit.`,
but the pause reason stays the login sentence. `celestia status` then prints
`Paused. … Claude Code is not logged in; run \`celestia login\`.` for a login that is back, until the guard
clears (up to the 7-day window). Probe `test_probe_login_pause_under_a_plan_wait_status_and_close_agree`
fails: health problems empty, outcome `…the plan rate limit.`, first line still the login sentence. The
same-tick reset probe in M1 shows the mirror defect.

(b) A spend guard (`claims-stopped` at 90 %, `steps-stopped` at 100 %) keeps the pause. Round 4's H1 fix said
`claims-stopped`/`steps-stopped` refuse claims themselves, so resuming there is correct. Probe
`test_probe_budget_wait_keeps_the_login_pause` (95 % of the day) stays paused with the budget words, so a
login recovery on a spent day never resumes. `test_should_keep_the_login_pause_when_the_budget_guard_still_holds`
(`test_sum_meters_usecase.py:976`) pins the stay.

This is round 3's L1 again (stale login reason), whose fix round 4's H1 only covered on the reset path.

**Fix.** Plan guard: when the outcome is `LOGIN_STAYS_PAUSED_PLAN`, relabel the pause to the plan reason
through the existing path, `PauseFactoryCommand(RATE_LIMIT_SCOPE, RATE_LIMIT_REASON, RATE_LIMIT_NOTICE,
replace_existing=True)` (import the plan `SCOPE` and `NOTICE` from `handle_rate_limit_usecase` beside the
`REASON as RATE_LIMIT_REASON` at `sum_meters_usecase.py:19`; the same form `_release_rate_limit:372` uses
for the login handover). Then the first line names the plan and agrees
with the close comment. Spend guard: return `ResumeDecision(True, True, False, LOGIN_RESUMED)`; the guard
still refuses claims through `claim_refusal` (`budget_guard.py:19-28`). If the leader keeps the spend stay,
write a guard reason so the status does not name a login that is back, and say so in the spec. Assert the
first line and the outcome together in the app test.

## M3 — a login lost under a plan pause does not name the login first

- `runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py:119`
  `if state is None or not state.paused:`

**Wrong behaviour.** A plan pause holds; a turn already in flight fails with `authentication_failed` and
`loggedIn: false`. `_login_lost` writes the health problem and the Escalation, but sends no login pause
because *any* pause is open. The pause reason stays the plan sentence, so AC 2's first line names the plan,
not the lost login, until the reset relabels it (which can be hours away). The spec says pause when the
Factory "is not already paused **for the login**" (`spec-9-28…md:58-59`), which this line is stricter than.
Probe `test_probe_a_login_lost_under_a_plan_pause_names_the_login_first`: the `claude-login` problem and the
Escalation are written, the first line is
`Paused. No Agent runs yet. The plan rate limit was reached; the Factory waits for the reset.`

This is not round 1 L3 (a User pause, accepted): here the open reason is the runner's own plan pause.

**Fix.** Pause with the login reason over the plan reason:
`if state is None or not state.paused or state.pause_reason == REASON:` and
`PauseFactoryCommand(SCOPE_LOGIN, REASON_LOGIN, NOTICE_LOGIN, replace_existing=True)`. The writer's
precedence keeps `User asked` and the existing login reason untouched. Add a test: plan pause, one
`authentication_failed`, reason and first line become the login.

## L1 — the keep-paused match takes a negation and "unpaused"

- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:178`
  `if KEEP_PAUSED_OPTION.casefold() in normalized:`
- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:180`
  `return "paused" in normalized and any(verb in normalized for verb in _KEEP_VERBS)`

**Wrong behaviour.** Round 5 fixed the requested paraphrase: `keep it paused for now` writes the User pause.
Two answers still go the wrong way. `do not leave the factory paused` contains the option line, so it
writes a User pause against the User's words. `keep it unpaused` contains `paused` as a substring, so it
also writes one. Probes `test_probe_a_negated_keep_paused_answer_writes_no_user_pause` and
`test_probe_keep_unpaused_writes_no_user_pause` both see one `PauseFactoryCommand()`. The direction is safe
(the Factory stays paused), but the User is overruled.

**Fix.** Match the word, not the substring (`re.search(r"\bpaused\b", normalized)`), and treat a negated
keep phrase as no keep answer (`do not`, `don't`, `never` before the verb) until the decision contract
carries the chosen option id, which is the open design row round 4 named. Add both answers as tests.

## The round-5 fixes, verdict

| Fix | Verdict | Evidence |
| --- | --- | --- |
| H1 round 4: no resume under a plan wait | **Right**: the plan guard keeps the pause and `claim_refusal(paused=True)` is `CF410` | `test_should_keep_the_login_pause_when_the_tick_sees_the_login_back_under_a_plan_wait`; probe |
| M1 round 4: one close outcome from the table | **Wrong while running**: `M1` | probes (manual resume, reset) |
| M2 round 4: the keep answer by meaning | **Partly**: the paraphrase passes, the negation and "unpaused" do not (`L1`) | probes |
| L1 round 4: a logged-out reset with no record | **Right**: the pause hands over and the first line names the login | `test_should_pause_for_the_login_when_the_reset_arrives_logged_out_with_no_outage_record`; app test |

The table itself is a real improvement: `test_probe_two_ticks_write_one_close` shows one comment and one
close record, and `grep` finds only two `ResumeFactoryCommand()` calls in product code
(`sum_meters_usecase.py:378,420`), both after `resume_decision`.

## Requested probes

| Probe | Result |
| --- | --- |
| Plan wait + login recovery (status + claim refusal) | **PASS** for the resume and the claim: pause stays, `claim_refusal` `CF410`, first line names the login. **FAIL** for the guard reason (`M2`) |
| Budget wait | **FAIL** against round 4 H1: the login pause stays while only a spend guard holds; claims are refused (`M2`) |
| Rate-limit reset while logged out | **PASS**: the pause hands to the login reason (with and without an outage record) and the first line names it |
| Reset while logged in with a User pause | **PASS**: the User pause and its reason stay; the close text "stays paused" is true here |
| The two close texts | **PASS** in the recovery and the User-pause states; **FAIL** while running (`M1`) |
| A paraphrase of "keep it paused" | **PASS** (`keep it paused for now`); **FAIL** for a negated or "unpaused" answer (`L1`) |
| A manual resume | **FAIL (`M1`)**: the close says "stays paused" while `control.json` is unpaused |
| Two failures 11 minutes apart | **PASS**: one key `runner:claude-login:2026-11-02T09:05`, `health.since` equal |
| Stop/start mid-outage | **PASS**: the same probe builds a second target over the same files; it reads the same key and start |
| One tick, two close paths | **PASS**: one GitHub comment, one `escalation.closed` record across two ticks |

## Verification

- Read at `8e855762` in a separate detached worktree; `git status` clean there.
- Touched suites at that head: `test_sum_meters_usecase.py`, `test_handle_rate_limit_usecase.py`,
  `test_pause_factory_usecase.py`, `test_record_decision_usecase.py`, `test_status_summary.py` —
  **118 passed**.
- App-level 9.28 tests: `pytest runtime/celestia/apps/test_runner_app.py -k "login or plan_pause or reset"` —
  **8 passed**.
- 14 probes: **8 pass, 6 fail**. The six: M1 (two probes), M2 (status/close), M3 (login lost under the
  plan), L1 (two probes). Names are in the findings.
- The report's round-5 gates at `a5b5a40a` (7273 passed, ruff and node green) are not re-run here; only the
  touched files and the probes were run.
- Not verified: UAT `TC-9.28-01` is NOT RUN (needs the User at the browser and the VM); the 5 s auth read
  is unit-gated only.

## Old findings and accepted edges not re-raised

- Round 1 Z7 (`help` import in `SumMetersUseCase`, 11 parameters) stays open with the proposed
  `CloseEscalationCommand` design row.
- The reason values stay prose (`User asked`, the login sentence); the `pause_reasons` removal and
  `control.json` inside `control.schema.json` are unchanged.
- Edge round-1 E5 (a second outage in the same minute reuses a closed Escalation) stays open.
- Round-1 L3 (AC 2 does not name the login under an active **User** pause) is a leader-accepted edge. M3 is
  the plan pause, not this edge.
- The design notes queued for the epic close (`hooks.md:38`, `modules.md:143`, `obligations.md:87`) are
  unchanged by this round.
