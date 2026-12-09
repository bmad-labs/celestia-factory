# Review: Story 9.28 — blind hunter, round 6 (final)

Range read: `8e855762...aecbb1f0`. Code commit: `50a315dc` (the three semantic fixes); `aecbb1f0` is
docs only. Story range `37b5ebaf...aecbb1f0`. Model deepseek-v4.1-flash, high effort, fresh context.
Read-only: no product file edited, no commit, no push, no VM, no `tests/uat/` edit, no planning edit.
Own worktree at `$TMPDIR/celestia-review-blind-9-28-r6/wt` (detached at `aecbb1f0`, `git status`
clean); probes in `$TMPDIR/celestia-review-blind-9-28-r6/probe_review_9_28_r6.py`.

**Verdict: FAIL as complete, PASS for two of the three semantic fixes.** 3 findings: 0 high, 2
medium, 1 low. M2 (the guard reason and the close text) and M3 (the login over the plan) are right.
M1 is half right: the same-tick reset now closes as resumed, the manual resume still closes with
"stays paused". The option match fixed the negation and "unpaused" but now ignores an unambiguous
paraphrase, so the tick resumes against the User.

| # | Severity | One line |
| --- | --- | --- |
| M1 | Medium | A manual resume still closes the login Escalation with "The Factory stays paused", now pinned by a test |
| M2 | Medium | Only the exact label keeps the pause; "keep it paused for now" writes no User pause, so the next tick resumes |
| L1 | Low | The budget guard reason says "Today's budget is spent" at 90 % claims-stopped, beside "Budget used today: 90 %" |

## M1 — the manual resume still closes with "stays paused" (repeat of round-5 M1)

- `runtime/celestia/shared/domain/entities/control.py:114`
  `if not self.paused or self.pause_reason != released_reason:`
- `runtime/celestia/shared/domain/entities/control.py:115`
  `return ResumeDecision(False, True, False, None, LOGIN_STAYS_PAUSED)`
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:421-422`
  `resumed = decision.resume or resumed_before` / `outcome = LOGIN_RESUMED if resumed else decision.outcome`
- `runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py:882`
  `assert closed.fields["outcome"] == LOGIN_STAYS_PAUSED` (now pins the wrong words)

**Wrong behaviour.** One branch still covers "running" and "paused for another reason". Round 6
added the `resumed_before` override, which fixes the reset-and-login-back-in-one-tick state; it does
not cover a User who resumed in an earlier tick. `control.json` is unpaused, `resumed_before` is
false, `decision.resume` is false, so the outcome stays `LOGIN_STAYS_PAUSED`. The GitHub comment and
the `escalation.closed` record then say `The login is back; the Factory stays paused.` while the
Factory runs. Probe `test_probe_a_manual_resume_closes_with_the_running_words` fails with that
observed text. Round 5 reported this exact state; the round-6 report says the comment "describes the
state after the tick" (`report-9-28.md:458-462`), which is not true here.

**Fix.** Split the branch on `self.paused` before the reason, as round 5 asked:

```python
if not self.paused:
    return ResumeDecision(False, True, False, None, LOGIN_RUNNING)
if self.pause_reason != released_reason:
    return ResumeDecision(False, True, False, None, LOGIN_STAYS_PAUSED)
```

with `LOGIN_RUNNING = "The login is back; the Factory is running."` beside the other texts. Change
`test_should_remove_the_problem_and_close_the_escalation_when_the_pause_ended_another_way`
(`test_sum_meters_usecase.py:857`) to expect `LOGIN_RUNNING`, and pin the fifth literal in
`test_control.py`. Keep the `resumed_before` override for the same-tick reset. The probe shows the
same-tick reset already passes (`LOGIN_RESUMED`).

## M2 — the exact-label match drops a plain paraphrase (round-5 L1, fixed the other way)

- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:174`
  `return " ".join(words.split()).casefold() == KEEP_PAUSED_OPTION.casefold()`
- `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py:382`
  `"user_words": f"Please {KEEP_PAUSED_OPTION.lower()} for now.",` (now asserts no pause)
- `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py:404`
  `"user_words": "keep it paused for now",` (now asserts no pause)

**Wrong behaviour.** Round 5 fixed the paraphrase and the wrapped label; round 6 reverses both to
kill the negation and "unpaused". The negation is fixed (`do not leave the factory paused` writes no
pause, probe passes), and so is `keep it unpaused`. But `keep it paused for now`, `Leave it paused`,
or the label followed by a period now writes no User pause. The Escalation is still answered, the
pause stays the runner's login pause, and the next tick with the login back calls
`ResumeFactoryCommand`. The User asked to keep the Factory paused and the Factory starts instead.
Probe `test_probe_a_paraphrased_keep_answer_keeps_the_pause` fails (false). The old direction was
safe (a false keep); this one is unsafe (a false resume), and `default_safe` is "The Factory stays
paused."

**Fix.** Match the choice by meaning with the word boundary and a negation guard, which is what round
5 proposed:

```python
normalized = " ".join(words.split()).casefold()
if re.search(r"\b(do not|don't|never)\b[^.]*\b(keep|leave|stay|hold)\b", normalized):
    return False
if KEEP_PAUSED_OPTION.casefold() in normalized:
    return True
return bool(re.search(r"\bpaused\b", normalized)) and any(
    re.search(rf"\b{verb}\b", normalized) for verb in _KEEP_VERBS
)
```

Until the decision contract carries the chosen option id (the open design row), keep the pause on an
ambiguous keep answer, because the safe default is to stay paused. Change the two tests at `:373` and
`:395` back to expecting one `PauseFactoryCommand`; keep the negation test at `:418` as no pause.

## L1 — the budget guard reason overstates the spend at the claims threshold

- `runtime/celestia/shared/domain/entities/control.py:12`
  `BUDGET_PAUSE_REASON = "Today's budget is spent; the Factory waits for the next day or the User."`

**Wrong behaviour.** The claims guard starts at `CLAIM_STOP_SHARE = 0.90` (`limits.py:4`), and the
M2 relabel writes this reason for `CLAIMS_STOPPED` too. A 95 % day then prints a contradiction in
one status block:

```
Paused. No Agent runs yet. Today's budget is spent; the Factory waits for the next day or the User.
Budget used today: 95 %. Guard on: claims stopped. No health problem.
```

The probe `test_probe_a_login_recovered_on_a_spent_day_names_the_budget_everywhere` passes on the
reason and the close text; the words are the defect.

**Fix.** Use words that do not claim a spend that has not happened: `The budget guard holds; the
Factory waits for the next day or the User.` It agrees with `LOGIN_STAYS_PAUSED_BUDGET` ("the budget
guard") and with the second line's `Guard on: claims stopped/steps stopped`. Update the literal in
`test_control.py:163-168` and any status test that pins it.

## The round-6 fixes, verdict

| Fix | Verdict | Evidence |
| --- | --- | --- |
| M2 round 5: a guard that holds takes its own reason; close text from the state the tick leaves | **Right** for plan and budget: reason, first line, close text and `CF410` agree | probes `…_names_the_plan_everywhere`, `…_names_the_budget_everywhere`; app test at `test_runner_app.py:1824` |
| M3 round 5: a login lost under a plan pause takes the login reason | **Right**: reason and first line name the login, the plan guard still refuses `CF409` unpaused, `CF410` paused | probe `…_names_the_login_first`; app test at `:1910` |
| M1 round 5: one resume table selects the close text | **Half**: the same-tick reset is right; the manual resume still says "stays paused" (`M1`) | probes (reset passes, manual resume fails) |
| L1 round 5: the keep answer by meaning | **Wrong in the other direction**: negation and "unpaused" fixed; the paraphrase and the wrapped label are now ignored (`M2`) | probes |

The table itself is sound: both `ResumeFactoryCommand()` call sites still sit behind
`resume_decision` (`sum_meters_usecase.py:384,436`), and no probe resumed with a lost login or a live
plan wait.

## Requested probes

| Probe | Result |
| --- | --- |
| Manual resume (close text) | **FAIL (`M1`)**: `The login is back; the Factory stays paused.` while `control.json` is unpaused |
| Plan reset and login back in one tick (close text) | **PASS**: `LOGIN_RESUMED`, one close |
| Login recovery under a plan pause (reason, text, claim) | **PASS**: reason and first line are the plan sentence, close is `LOGIN_STAYS_PAUSED_PLAN`, `claim_refusal(paused=True)` is `CF410`, the guard stays `rate-limited` |
| Login recovery on a 95 % day (reason, text, claim) | **PASS** for reason and text; `CF410` pauses; the reason's "spent" is wrong (`L1`) |
| Login loss under a plan pause (first line, claim) | **PASS**: reason and first line are the login sentence, `CF410` paused, `CF409` unpaused, plan guard untouched |
| Option: exact label | **PASS**: writes one User pause |
| Option: negation (`do not leave the factory paused`) | **PASS**: no pause |
| Option: "keep it unpaused" | **PASS**: no pause |
| Option: paraphrase (`keep it paused for now`) | **FAIL (`M2`)**: no pause, so the tick resumes against the User |
| Two failures 11 minutes apart | **PASS**: one key `runner:claude-login:2026-11-02T09:12`, one open problem, `since` equal |
| Stop/start mid-outage (new object over the same files) | **PASS**: the same key and the same `since` |

## Verification

- Read at `aecbb1f0` in a separate detached worktree; `git status` clean there.
- Touched suites at that head (`test_control`, `test_record_decision_usecase`,
  `test_sum_meters_usecase`, `test_handle_rate_limit_usecase`, `test_pause_factory_usecase`,
  `test_status_summary`) — **140 passed**.
- App-level 9.28 tests: `pytest runtime/celestia/apps/test_runner_app.py -k "login or plan_pause or
  reset"` — **9 passed**.
- 11 probes: **9 pass, 2 fail**. The two: `M1` (manual resume), `M2` (paraphrase).
- The report's round-6 gates at `50a315dc` (7283 passed, ruff and node green) are not re-run here;
  only the touched files and the probes were run.
- Not verified: UAT `TC-9.28-01` is NOT RUN (needs the User at the browser and the VM); the 5 s auth
  read is unit-gated only.

## Old findings and accepted edges not re-raised

- Round 1 Z7 (`help` import in `SumMetersUseCase`, 11 parameters) stays open with the proposed
  `CloseEscalationCommand` design row.
- Round-1 L3 (AC 2 does not name the login under an active **User** pause) stays the leader-accepted
  edge; the M3 fix is the plan pause only.
- The decision contract still has no option id; `M2` names that as the structural fix.
- The new `budget` notice scope (`sum_meters_usecase.py:63`) is not in any design list. It only forms
  the notice request id, so it is noted, not raised.
- Edge round-1 E5 (a second outage in the same minute reuses a closed Escalation) stays open.
- The design notes queued for the epic close (`hooks.md:38`, `modules.md:143`, `obligations.md:87`)
  are unchanged by this round.
