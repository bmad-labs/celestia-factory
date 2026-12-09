# Review: Story 9.28 — verification gap finder, round 5

Range read: `389764be...8e855762`. Code commit `a5b5a40a`; `8e855762` is docs only. Read at
`8e855762` in a detached copy at `$TMPDIR/celestia-review-gap-9-28-r5/wt`. No product file edited, no
commit, no push, no VM, no `tests/uat/`, no planning edit.

**Verdict: FAIL.** 7 findings: 0 high, 3 medium, 4 low. Every behaviour the request names is pinned by
a failing mutant, except three: table row 7, the four close-comment literals, and the negated
keep-paused answer. Each green mutant below is a gap: the suite passes while the behaviour changes.

Method: one exact-text mutant per table cell and per caller branch, then `pytest` on the five touched
files. Baseline at `8e855762`: **151 passed**. 23 valid mutant runs: 15 red, 8 green. One earlier run
(`B4`) was discarded because the mutant raised `NameError`; `B4b` replaces it. One setup miss (`B5`)
was corrected to `B5b`. After every run `git status --porcelain` was empty; at the end
`git diff 8e855762 --stat` was empty and `HEAD` was `8e855762`.

| # | Severity | One line |
| --- | --- | --- |
| M1 | Medium | Table row 7 (`STEPS_STOPPED`/`CLAIMS_STOPPED`) is untested: it may resume, and it may use the plan words, with 151 passed |
| M2 | Medium | The four close-comment literals are asserted by reference; changing the wording keeps 151 passed |
| M3 | Medium | A negated answer (`do not leave the factory paused`) matches the keep-paused meaning; no test covers it |
| L1 | Low | Row 1 `cleanup=False` is unobservable: a cleanup on an unreadable auth passes |
| L2 | Low | Row 2 `resume=False` is unobservable: the callers make it dead (`sum_meters_usecase.py:370-374`, `:400`) |
| L3 | Low | Row 4 `cleanup=False` is never read by the reset caller; `cleanup=True` passes |
| L4 | Low | The login caller's `state is None` fallback (`sum_meters_usecase.py:405`) has no test; a skipped cleanup passes |

## Rows and callers: mutant results

`control.resume_decision` is at `runtime/celestia/shared/domain/entities/control.py:92-115`.

| Row | Cell (line) | Mutant | Result | Test that fails |
| --- | --- | --- | --- | --- |
| 1 | `auth is None` (`:103-104`) | resume instead of hold | **RED** | `test_sum_meters_usecase.py:882` |
| 2 | `not auth.logged_in` (`:105-106`) | relabel off | **RED** | `test_sum_meters_usecase.py:925`, `:950`; `test_runner_app.py:1782`, `:1871` |
| 3 | other reason / running (`:107-108`) | `cleanup=False` | **RED** | `test_sum_meters_usecase.py:824`, `:854`; `test_runner_app.py:1727` |
| 3 | same | outcome `LOGIN_RESUMED` | **RED** | `test_sum_meters_usecase.py:824`, `:854` |
| 4 | `released_reason != LOGIN` (`:109-110`) | no resume | **RED** | `test_sum_meters_usecase.py:469`, `:518` |
| 5 | guard `NORMAL` (`:111-112`) | no resume | **RED** | `test_sum_meters_usecase.py:698`, `:812`, `:1009`, `:1035`; `test_runner_app.py:1666` |
| 5 | same | outcome `LOGIN_STAYS_PAUSED` | **RED** | `test_sum_meters_usecase.py:698`; `test_runner_app.py:1666` |
| 6 | guard `RATE_LIMITED` (`:113-115`) | resume | **RED** | `test_sum_meters_usecase.py:976`; `test_runner_app.py:1824` |
| 6 | same | outcome `LOGIN_STAYS_PAUSED_BUDGET` | **RED** | `test_sum_meters_usecase.py:976` |
| 7 | guard `STEPS_STOPPED`/`CLAIMS_STOPPED` | resume | **GREEN** | none (`M1`) |
| 7 | same | outcome `LOGIN_STAYS_PAUSED_PLAN` | **GREEN** | none (`M1`) |
| — | literals `:11-14` | resumed wording changed | **GREEN** | none (`M2`) |
| — | literals `:11-14` | stays-paused wording changed | **GREEN** | none (`M2`) |
| Caller | `_release_rate_limit` auth read (`:367-368`) | read off | **RED** | `test_sum_meters_usecase.py:925`; `test_runner_app.py:1871` |
| Caller | `_release_rate_limit` relabel (`:370`) | relabel off | **RED** | same four as row 2 |
| Caller | `_release_rate_limit` refusal (`:375-376`) | refusal off | **RED** | `test_sum_meters_usecase.py:882` |
| Caller | `_release_claude_login` decision (`:402-406`) | old `paused_login` logic | **RED** | `test_sum_meters_usecase.py:698`, `:976`; `test_runner_app.py:1666`, `:1824` |
| Caller | `_release_claude_login` refusal (`:417-418`) | refusal off | **RED** | `test_sum_meters_usecase.py:824`, `:854`, `:976`; `test_runner_app.py:1727`, `:1824` |
| Caller | `_release_claude_login` always resume | **RED** | same seven as `B5b` plus `sum_meters_usecase.py:698` |
| Caller | `_release_claude_login` fallback (`:405`) | cleanup off | **GREEN** | none (`L4`) |
| Paraphrase | `record_decision_usecase.py:116` | old exact-substring match | **RED** | `test_record_decision_usecase.py:396` |

The requested app-level guard proof holds. `test_runner_app.py:1824` fails when the login caller
resumes under a plan wait. It asserts the claim and the status lines:

- `test_runner_app.py:1865` `assert claim_refusal(budget, paused=control["paused"]) is not None`
- `test_runner_app.py:1867` `assert lines[0].endswith(REASON_LOGIN)`
- `test_runner_app.py:1868` `assert "Guard on: rate limited" in lines[1]`

## M1 — row 7 of the table cannot fail a test

- `runtime/celestia/shared/domain/entities/control.py:111`
  `if budget_guard is BudgetGuard.NORMAL:`
- `runtime/celestia/shared/domain/entities/control.py:113-115`
  `LOGIN_STAYS_PAUSED_PLAN if budget_guard is BudgetGuard.RATE_LIMITED else LOGIN_STAYS_PAUSED_BUDGET`

**Untested branch.** A login pause with `budget.json` `guard: claims-stopped` or `steps-stopped`. The
mutant `if budget_guard is not BudgetGuard.RATE_LIMITED:` resumes under a daily guard. It keeps
`RATE_LIMITED` held, so every existing guard test stays green. A second mutant that uses the plan words
for the daily guard is also green. `LOGIN_STAYS_PAUSED_BUDGET` is referenced only by its own
definition, at `control.py:14`.

**Test that closes it.** Add a unit case after `test_sum_meters_usecase.py:976` with
`_budget_document(guard="claims-stopped")` and a login pause; assert no `ResumeFactoryCommand` and
`closed.fields["outcome"] == LOGIN_STAYS_PAUSED_BUDGET`. Add the app-level tick with `guard:
claims-stopped`; assert `control.json` stays paused and `claim_refusal` is set.

## M2 — the close-comment literals are not pinned

- `runtime/celestia/shared/domain/entities/control.py:11-14` — the four outcome texts.

**Untested branch.** The literal wording of every outcome. The unit tests compare against the imported
constant, for example `test_sum_meters_usecase.py:704` `LOGIN_RESUMED in body`, so a mutant that
changes the constant moves both sides. The only literal check is the prefix in
`test_runner_app.py:1718` `assert [(number, "The login is back" in body) ...] == [(57, True)]`. Changing
`"The login is back; the Factory resumed."` to `"The login is back; the Factory continued."` keeps all
151 tests green. Spec AC 3 names the exact sentence
(`spec-9-28-...md:91-92`), so the requirement is not verified.

**Test that closes it.** Assert one hard literal per outcome in `test_sum_meters_usecase.py`, e.g.
`assert closed.fields["outcome"] == "The login is back; the Factory resumed."`, and the plan and budget
sentences once each. Keep the constant import for the code.

## M3 — the negated answer has no test and is matched as a keep

- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:168`
  `_KEEP_VERBS = ("keep", "leave", "stay", "hold")`
- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:180`
  `return "paused" in normalized and any(verb in normalized for verb in _KEEP_VERBS)`

**Untested branch.** A negative answer. Measured on `8e855762`:

```
names_keep_paused("do not leave the factory paused") -> True
names_keep_paused("do not keep it paused")           -> True
```

A User who answers `do not leave the factory paused` gets a User pause, against the answer. Round 4
reported this line; round 5 fixed the paraphrase and left the negation. No test at
`test_record_decision_usecase.py` names a negative answer.

**Test that closes it.** Add a case beside `test_record_decision_usecase.py:396` with
`user_words="do not leave the factory paused"`; assert no `PauseFactoryCommand`. The safe rule from
round 4 is the design fix: carry the option id, not the prose. Until then, match the login option too.

## Lows

- **L1** `control.py:103-104`. Row 1 `cleanup=False` is not asserted. A mutant that closes the
  Escalation and removes the health problem on an unreadable auth passes. The reset test
  (`test_sum_meters_usecase.py:882`) asserts the control commands only.
- **L2** `control.py:105-106`. Row 2 `resume=False` cannot act: `sum_meters_usecase.py:370-374`
  returns at the relabel branch, and `:400` returns before the table when the login is not logged in.
  A mutant with `resume=True` passes. The behaviour is safe; the cell is dead.
- **L3** `control.py:109-110`. Row 4 `cleanup=False` is never read: `_release_rate_limit` reads only
  `decision.relabel_login` (`:370`) and `decision.resume` (`:375`). A mutant with `cleanup=True`
  passes. No harm observed; the cell is dead.
- **L4** `sum_meters_usecase.py:405` `else ResumeDecision(False, True, False, LOGIN_STAYS_PAUSED)`.
  No test seeds a `control.json` that does not read while an outage shows. A mutant with
  `cleanup=False` passes; a corrupt control file then skips the Escalation close and the health
  removal that Z2 requires.

## What is closed

- Guard refusal at the login caller: unit and app level, including `claim_refusal` and both status
  lines (`M1` is the daily-guard sibling, not the plan row).
- Unreadable auth at the reset: `test_sum_meters_usecase.py:882`.
- Non-login reason resumes: `test_sum_meters_usecase.py:469`, `:518`.
- No-pause cleanup and its words: `test_sum_meters_usecase.py:824`, `:854`, `:1051`.
- Paraphrase: `test_record_decision_usecase.py:396`.
- Reset while logged out, with and without an outage record: `test_sum_meters_usecase.py:925`, `:950`;
  `test_runner_app.py:1782`, `:1871`.

## Verification

- Baseline at `8e855762`, five files: 151 passed.
- 23 valid mutants, each restored: 15 red, 8 green. The green ones are `M1` (two), `M2` (two), `L1`,
  `L2`, `L3`, `L4`.
- Restore check: `git status --porcelain` empty after every run; final `git diff 8e855762 --stat`
  empty; `HEAD` `8e855762`.
- Not run: the full repository gates (the report says 7273 passed at `a5b5a40a`), `tests/uat/`, and the
  VM. No UAT claim is made here.
