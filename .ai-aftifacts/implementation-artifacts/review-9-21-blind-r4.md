# Story 9.21 blind hunter review, round 4 (final)

Range: `a98309bd...16bde80f` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`, base
`37b5ebaf`. Read at `16bde80f` in an own copy at `$TMPDIR/celestia-review-blind-9-21-r4/repo`
(`git archive`, not the working tree). Lens: is the PO-session anchor right in every restart shape?
An old finding is repeated only where its fix is wrong.

Method: read the round-4 code diff (`e3bf3366`), the report `## Round 4`, the spec (decision 1,
AC 5 row), the ACs (`epics.md:2712-2739`), `obligations.md:26`, and the changed code. Probes ran in
the copy, never in the tree. Product tests in the copy: `240 passed` over the rule, sweep, reconcile,
set-run-state and probe files. Mutants were applied to the copy and restored (`diff` clean). No VM,
no `tests/uat/`, no planning edit, no product edit, nothing left running.

## Verdict

**FAIL.** 0 high, 1 medium, 1 low.

The M1 anchor (`a98309bd` round-3 finding) is right for a runner-only restart with a live court, a
PO restart with a new session id, a same-id resume, and a stop/start that resumes. It is wrong at
`/clear`: the clear rebinds the registry session id and writes no `session.started`, so the
projection cannot see the new session and never opens a new window.

## Findings

### M1 (medium) — a `/clear` opens no new plan window

Locations:

- `runtime/celestia/shared/domain/rules/obligations.py:502-505`
  ```python
      newest_at = max(moment for moment, _ in starts)
      current = next(record for moment, record in reversed(starts) if moment == newest_at).fields["session_id"]
      window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
      opened_at, opened = min(window, key=lambda pair: pair[0])
  ```
- `runtime/celestia/modules/sessions/usecases/register_session_start_usecase.py:65-78` — the clear
  branch writes the registry only:
  ```python
          if request.source == SOURCE_CLEAR and bound is not None and marker_allows(request.marker, bound):
              # A `/clear` starts a new turn; a `compact` stays in the turn it left, so only this report resets.
              self._registry.save(
                  replace(
                      bound,
                      session_id=request.session_id,
                      ...
                      last_stop_at=self._now(),
  ```
- `runtime/celestia/modules/sessions/usecases/register_session_start_request.py:14`
  ```python
  # A `/clear` starts a new session id inside the same `claude` process.
  ```

Input: the PO's log holds one session `sid-a` that started at `T1` and pushed a `plan/` branch at
`T1+10 min`. The operator runs `/clear`; the hook stores `session_id: sid-b` in the registry and
appends nothing to `agents/po/sessions.jsonl` (only `LaunchSessionHandler._record_start`
(`launch_session_handler.py:276-303`) writes a `session.started`).

Failure: `_plan_rows` still sees `sid-a` as the newest logged session, so the window stays at `T1`.
The push at `T1+10` still settles the row, `_plan_rows` returns `()`, and nothing rings the new
session `sid-b` for the rest of the court's life — even though `staging` still holds no plan. This is
the N6 silence AC 5 closes, and it contradicts spec decision 1 ("a PO restart with a new session id
opens a new one", `spec-9-21-…:143-146`).

Proof (passes because the row is absent):

```
test_probe_a_clear_opens_no_new_window
  assert _rows(records) == ()            # sid-b is current; no plan was pushed in it
  assert saved.session_id == CLEARED     # the registry does hold sid-b
  assert log.records("agents/po/sessions.jsonl") == []   # the clear wrote no start
```

Test: none. Every anchor test appends a `session.started` for the new id; no test models a restart
that changes the id without a log record.

Fix: carry the PO's current session id from the registry into `_plan_rows`. The sweep already reads
it (`sweep_obligations_usecase.py:96` `sessions = tuple(self._registry.sessions())`) and passes it to
`open_obligations` for the item rows (`:101-107`); pass the PO entry to the plan rule too. Use that
id as `current`, and when it has no logged start, open the window at the clear's recorded
`last_stop_at` (`register_session_start_usecase.py:73`, set to the clear time). Keep the newest
logged id as the fallback when the registry has no PO (a runner that launched before any session
registered), so the runner-only restart still keeps the row. Add one case: clear, old push, expect a
row opened at the clear time.

### L1 (low) — a newer dead session can take the anchor from the live one

Location: `runtime/celestia/shared/domain/rules/obligations.py:502-505` (above). The rule reads no
`session.ended` and no liveness, though both are available (`session.ended` is written per launch,
`advance_stop_usecase.py:205-224`) and the sweep holds the live sessions
(`sweep_obligations_usecase.py:96`).

Input: live PO `sid-a` started at `T1`; a newer `sid-b` started at `T2` and ended with no resume; the
live session pushed at `T1+5 min`. `_plan_rows` anchors at `T2`, so the live session's push no longer
settles and a spurious row opens 15 min after `T2`.

Failure: a wrong window and a spurious ring. Not silence, and the Factory's own resume path
(`start_factory_usecase.py:465-475`, `_last_session_id:531-565`) resumes the newest logged id, so a
dead newer session beside a live older one needs a hand-driven `--resume`. Low for that reason. The
opposite order — the dead session pushed, the live one did not — would settle the row and be silent,
but the same hand-driven resume is needed to reach it.

Proof:

```
test_probe_a_stale_newer_dead_session_takes_the_anchor_from_the_live_one
  assert row.opened_at == stale    # the dead session's start, not the live one's
```

Test: none.

Fix: the M1 registry-id choice removes this shape while the PO is registered. When the rule falls
back to the log, ignore an id whose last record is `session.ended` (or prefer the newest id with no
closing end) and add the dead-newer-session case.

## Hunted cases

| # | Input | Result | Test |
| --- | --- | --- | --- |
| 1 | runner-only restart, live PO | handled: the window is the live session's oldest start, deadline unchanged | probe `…a_runner_only_restart_keeps_the_plan_row`; `test_should_keep_the_plan_window_when_a_resume_reports_the_same_session` |
| 2 | PO restart with a new session id | handled: a new window at the new start | `test_should_open_a_new_plan_window_when_the_po_restarts_with_a_new_session_id`; probe |
| 3 | PO restart that reuses the id (resume) | handled by design: the oldest start of the id keeps the window | same-session test; probe |
| 4 | court stop/start (resumes the id, `start_factory_usecase.py:648-651`) | handled: the `session.ended` is ignored, the window is the resumed session's oldest start | probe `…a_same_id_resume_keeps_the_window` |
| 5 | two PO sessions alive, the newer one dead | **L1**: the anchor follows the newer dead session | probe `…a_stale_newer_dead_session_takes_the_anchor_from_the_live_one` |
| 6 | a push before the session start | handled: opens the row | `test_should_open_the_plan_row_when_the_plan_push_is_before_the_current_session` |
| 7 | a push after the session start | handled: settles | `test_should_settle_the_plan_row_when_a_plan_push_comes_after_the_current_session` |
| 8 | `session.started` with no timestamp | dropped in silence; **E5, accepted low in round 3**, unchanged | probe `…a_start_with_no_time_opens_no_row` |
| 9 | empty PO log | handled: no owner, no row | `test_should_open_no_plan_row_when_no_po_session_started` |
| 10 | PO `/clear` (a new id with no logged start) | **M1**: no new window; a pre-clear push still settles | probe `…a_clear_opens_no_new_window` |

Extra checked: a start with no `session_id` is dropped (`obligations.py:495-497`); the schema requires
it (`P_SESSION_STARTED.schema.json:8-19`), so the guard is defensive only. The spec's AC 5 row
(`spec-9-21-…:120-122`) still says "opened at the PO's oldest `session.started`" without "of the
newest id", so a reader implementing from that row takes the round-2 rule; decision 1 is correct.
That is a doc precision point, not a code finding. E4, E6, E7 and the round-3 L1/L3/L4 fixes hold.

## Evidence

Probes in the copy: `shared/domain/rules/test_probe_blind_9_21_r4.py` → 6 passed (two record the
findings above; one records the `/clear` counterfactual).

Mutants, each applied to the copy, tested, restored (`diff` clean against `16bde80f`):

| Mutant | Test | Result |
| --- | --- | --- |
| anchor = oldest start overall (drop the session filter) | `test_obligations.py` | KILLED (`3 failed, 42 passed`) |
| health keeps a problem while the key is open (round-3 code) | `test_sweep_obligations_usecase.py` | KILLED (`1 failed, 34 passed`) |
| reconcile run-log read catches only `FactoryError`/`OSError` | `test_reconcile_runs_usecase.py` | KILLED (`2 failed, 34 passed`) |

Not rerun: the four full gates (`7271 passed` is the report's claim at `e3bf3366`) and UAT
`TC-9.21-01` (no VM).
