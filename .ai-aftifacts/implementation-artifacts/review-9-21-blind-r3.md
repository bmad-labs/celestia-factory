# Story 9.21 blind hunter review, round 3 (final)

Range: `0d48ca79...a98309bd` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`.
Read at `a98309bd` in an own copy at `$TMPDIR/celestia-review-blind-9-21-r3/repo` (`git archive`,
not the working tree). Lens: are the round-3 fixes right? An old finding is repeated only where its
fix is wrong.

Method: read the round-3 diff (`700cf01b`, `df491f35`), the report `## Round 3`, the spec
(decision 1), the ACs (`epics.md:2712-2739`), `obligations.md:26`, and the changed code. Probes ran
in the copy, never in the tree. Product tests in the copy: `315 passed` over the eight touched
files plus the probes; the two probes that document the findings below fail by design. The report's
full gate (`7264 passed`) was not rerun. No VM, no `tests/uat/`, no planning edit, no product edit.

## Verdict

**FAIL.** 0 high, 1 medium, 4 low.

E2, E3, E6, E7 and M3's ring/health time filter are right. E1 is fixed for the case it named and
wrong at its boundary: the window is the runner *process* start, so a runner-only restart with a
live court silently drops the `plan:` row (AC 5 silence), which is the inverse of the defect E1
closed.

## Findings

### M1 (medium) — the `plan:` window is the runner process, so a runner-only restart drops the row

Locations:

- `runtime/celestia/apps/runner_app.py:307`
  ```python
  RUNNER_STARTED_AT = datetime.now(UTC)
  ```
- `runtime/celestia/shared/domain/rules/obligations.py:497-498`
  ```python
      if factory_start is not None:
          starts = [(moment, record) for moment, record in starts if moment >= factory_start]
  ```

Input: the runner restarts; the PO court keeps running. `celestia start` after a deploy keeps a
live session without a launch (`start_factory_usecase.py:410-417`: `running.append(...); continue`),
so it writes no `session.started`. `RestartRunnerUseCase` reloads the launchd job when
`registry/runtime.json` names another tree (`restart_runner_usecase.py:63-86`), and `KeepAlive` is
`True` (`macos_launchd_api.py:56`), so a crash also starts a new process. `launchd` starts the runner
before any session and no boot path writes `session.started`, so every PO start in the log is older
than the new `RUNNER_STARTED_AT`.

Failure: the filter drops every start, `_plan_rows` returns `()` (`obligations.py:499-500`), and the
row does not exist for the rest of that court's life. No ring, no health, no Escalation: the N6
silence AC 5 closes. The previous run's health problem for the key is also removed, because the key
is no longer open (`sweep_obligations_usecase.py:238-243`).

Proof (fails against the code):

```
test_probe_a_runner_restart_with_a_live_court_opens_no_plan_row
  assert _row(rows) is not None
E  assert None is not None  where None = _row(())
test_probe_the_live_court_start_before_a_runner_restart_is_filtered_out → passes, `rows == ()`
```

Test: none. `test_should_open_the_plan_row_at_the_factory_start_when_an_older_run_pushed_a_plan`
(`test_obligations.py:564`) seeds a start *after* `factory_start`; no test seeds a live start before
it.

Fix: anchor the row at the **current PO session**, not the runner process. The records carry
`session_id` on `session.started` and the runner writes `session.ended` per launch
(`refresh_session_status_usecase.py:196-216`), so take the newest start, then the oldest start whose
`session_id` matches it, and use that instant for `opened_at` and `_plan_settled`. That keeps A1's
intent (a resume keeps its `session_id`, so the deadline does not move), keeps E1 closed (a previous
run's session has ended), opens a fresh window on a court restart, and keeps the row alive across a
runner-only restart. Drop `factory_start` from the rule, or keep it only as a floor. Alternative,
lower fidelity for the crash case: pass a recorded Factory start (`grade.readiness` with
`trigger: start`, `start_factory_usecase.py:161`) instead of the import-time constant.

### L1 (low) — a previous run's plan health problem survives into the new opening

Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:241-243`
```python
            key = problem.key.removeprefix(OBLIGATION_KEY)
            if key not in open_keys:
                self._health.remove(problem.key)
```

Input: run 1 reached health, run 2 opens the same `plan:<repo>` key 5 min ago (deadline 15 min away).
`health_keys` drops run 1's record by time (`:228-237`), but the removal loop keeps the problem
because the key is in `open_keys`.

Failure: the digest reports the plan as a health problem before the new deadline, with the previous
run's `since`, until the new opening reaches its own health record or settles.

Proof (fails against the code):

```
test_probe_a_previous_run_health_problem_survives_into_the_new_opening
assert 'runner:obligation:plan:acme-shop' not in {'runner:obligation:plan:acme-shop': HealthProblem(…)}
```

Test: none.

Fix: remove the problem also when its key is open but has no health record at or after its opening:

```python
if key not in open_keys or (key in opened and key not in health_keys):
    self._health.remove(problem.key)
```

Then the existing add loop re-adds it when this opening's health record lands.

### L2 (low) — dropping the `factory_start` wiring leaves every test green

Location: `runtime/celestia/apps/runner_app.py:673`
```python
        RUNNER_STARTED_AT,
```

Input: delete that line, so the sweep takes the default `None` (`sweep_obligations_usecase.py:76`).

Failure: the rule falls back to the oldest PO start ever, which is the round-2 defect E1 closed, and
no test fails. Mutant run in the copy, `__pycache__` cleared: `135 passed` over
`test_runner_app.py`, `test_sweep_obligations_usecase.py` and `test_obligations.py`. The runner test
(`test_runner_app.py:485`) seeds no PO session, and `RUNNER_STARTED_AT` is import time, so no runner
test can place a start on the right side of it.

Fix: M1's rule removes the need for the argument. If it stays, take the value from an injected clock
inside `build_runner` so the runner test can seed a start around it, and add the case that fails when
the argument is dropped.

### L3 (low) — the reconcile run-log guard accepts fewer faults than the reader raises

Location: `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:101-106`
```python
            try:
                records = self._records.records(path)
            except (FactoryError, OSError) as error:
```

Input: a `run.state-changed` line that is valid JSON but lacks an envelope key, so
`Record.from_dict` raises `KeyError` (`record.py:33-36`). `_read_records` skips only `ValueError`
(`jsonl_record_repository.py:223-227`); the other readers in this Story guard `KeyError` and
`ValueError` (`sweep_obligations_usecase.py:225`).

Failure: the `KeyError` leaves `execute`, so no later Story dispatches and `_replay()` is skipped,
which is the E2 shape the guard was added to close.

Proof (passes because the raise escapes):

```
test_probe_a_record_with_no_envelope_key_aborts_the_whole_pass
    with pytest.raises(KeyError): act()
```

Test: none.

Fix: widen the tuple to `(FactoryError, OSError, KeyError, ValueError)`, as `_maintain_health` does,
and seed a `KeyError` in `test_should_keep_the_next_story_when_a_run_log_does_not_read`.

### L4 (low) — the reconcile park-move append guard still has no fault test

Location: `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:171-180`
```python
        if not known:
            try:
                self._records.append(path, move)
            except (FactoryError, OSError) as error:
```

Input: the state-log append raises `OSError` on the reconcile park.

Failure: none today; the guard is right. The gap is the test. Removing the guard leaves
`test_reconcile_runs_usecase.py` green: mutant run in the copy, `33 passed`. This is the leftover of
`review-9-21-gap-r2.md` finding 1, whose fix added the notice append and the lookups but not this
append. Round 3's `test_should_park_on_the_next_pass_when_the_notice_append_fails` faults the inbox
path only.

Fix: one test with `case.records.failures[f"runs/{STORY}/state.jsonl"] = [OSError(...)]`, asserting
the run stays claimed, the notice is kept, and the next pass writes the move.

## Hunted cases

| # | Input | Result | Test |
| --- | --- | --- | --- |
| 1 | plan push from an earlier run, then a restart | handled: the push is before the opening, the row opens at the current start | `test_should_open_the_plan_row_at_the_factory_start_when_an_older_run_pushed_a_plan` |
| 2 | plan push after the start | handled: settles the row | `test_should_settle_the_plan_row_when_a_plan_push_comes_after_the_factory_start` |
| 3 | push between the runner start and the PO start | handled and defensible: the row opens, because the push precedes this court's opening | probe `…a_plan_push_between_the_runner_start_and_the_po_start_opens_the_row` |
| 4 | split decision before the start | handled: settles nothing, the row opens | `test_should_open_the_plan_row_when_a_split_decision_is_before_the_factory_start` |
| 5 | other decision subject | handled: the row stays open | `test_should_keep_the_plan_row_open_when_another_decision_subject_is_recorded` |
| 6 | court restart inside one runner (the builder's caveat) | **not a defect.** The anchor stays at the first start of the current runner. The reachable cause is a session-health or crash-window relaunch (same session), where keeping the clock is right: a restart must not reset an overdue row, or a stuck court dodges its Escalation. A user court restart always restarts the runner (`celestia stop` boots the job out), so the old anchor cannot follow it. Low only because it depends on this; no code change asked | probes `…a_court_restart_inside_one_runner_keeps_the_old_anchor_and_rings_again`, `…a_runner_restart_with_a_live_court_opens_no_plan_row` (M1) |
| 7 | reopened row's ring | handled: `overdue_actions` drops the previous run's rings and the sweep's key names the opening, so attempt 1 rings again | `test_should_ring_a_reopened_plan_row_once_when_a_second_factory_run_starts`; probe `…a_reopened_row_rings_again_though_old_rings_exist` |
| 8 | reopened row's health records | handled: the new opening writes its own health record | same sweep test |
| 9 | reopened row's health *problem* | **L1**: the previous problem stays and reads as overdue before the new deadline | probe `…a_previous_run_health_problem_survives_into_the_new_opening` |
| 10 | failed DM notice append, then the next loop (claim path) | handled: the claim stays, the notice is absent, the next attempt writes one notice and one move | `test_should_leave_the_claim_when_the_park_notice_append_fails` |
| 11 | failed DM notice append, then the next loop (reconcile) | handled: same, one move one item | `test_should_park_on_the_next_pass_when_the_notice_append_fails` |
| 12 | notice written, move write fails | handled: the notice is kept and the retry writes only the move; the DM may act on a notice that names `parked` while the run is `claimed` for one loop — accepted, the DM reads the state | `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails` |
| 13 | notice written, move lookup fails | handled: one move, one notice on the retry | `test_should_leave_the_claim_when_the_park_record_cannot_be_read` |
| 14 | run log unreadable (`OSError`/`FactoryError`) | handled: the Story is skipped, the rest of the pass continues | `test_should_keep_the_next_story_when_a_run_log_does_not_read` |
| 15 | run log unreadable with `KeyError` | **L3**: aborts the pass | probe `…a_record_with_no_envelope_key_aborts_the_whole_pass` |
| 16 | reconcile park-move append fault | **L4**: guard right, untested | mutant above |

Extra checked: `overdue_actions`' `at >= row.opened_at` filter does not change `item:` or `run:` rows,
whose keys already name their opening; `_record_key` changes only `plan:` ids, so `_row_state`,
`obligation_problems` and `addressed_to_operations` still read the row key; the plan row's escalation
id also names the opening, so a reopened row escalates again (intended).

## Evidence

Probes in the copy:

- `runtime/celestia/shared/domain/rules/test_probe_blind_9_21_r3.py`: 5 passed, 1 failed
  (`test_probe_a_runner_restart_with_a_live_court_opens_no_plan_row`, M1).
- `runtime/celestia/modules/clocks/usecases/test_probe_blind_9_21_r3.py`: 1 passed, 1 failed
  (L1).
- `runtime/celestia/modules/delivery/usecases/test_probe_blind_9_21_r3.py`: 1 passed (L3).

Product tests in the copy: `315 passed` over the eight touched files. Mutants, each applied to the
copy, tested, and restored (`diff` clean against `a98309bd`): drop `RUNNER_STARTED_AT` from
`build_runner` → `135 passed` (L2); remove the reconcile move-append guard → `33 passed` (L4).

Not rerun: the four full gates, UAT `TC-9.21-01` (no VM), and the live court.
