# Review 9.21 — Verification gap, round 5 (final)

Lens: can each round-5 fix fail a test? Revert each fix in a copy and watch for red.

- Range `16bde80f...ff028f84`. Read at `ff028f84`.
- Method: own copy at `$TMPDIR/celestia-review-gap-9-21-r5` from `git archive ff028f84` (no `.git`).
  Each mutant was one exact-string edit, the named tests ran, then the file was restored from its saved
  bytes. Every file's sha256 matched `git show ff028f84:<path>` after restore. `__pycache__` cleared
  after every step. 11 code mutants. The doc row was reverted, run, and restored the same way.
- Baseline before any mutant: `239 passed` over the four touched test files
  (`test_obligations.py`, `test_sweep_obligations_usecase.py`, `test_reconcile_runs_usecase.py`,
  `test_set_run_state_usecase.py`).
- Probes and the driver ran only in the copy and were deleted. No product edit, no UAT, no VM, no
  planning edit, nothing left running.

**Verdict: FAIL.** 0 high, 2 medium, 0 low. Nine of the eleven code mutants die. Two changed lines are
not pinned: the start record that `opened_by` names on the clear path
(`obligations.py:520`), and the clear window once the next restart writes a start for the new id
(`obligations.py:517-520`). The doc row cannot go red at all — no test reads the spec.

## Mutants

| # | Fix | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| 1 | `/clear` window | `obligations.py:509` `current = po_session_id` → `current = None` (old log-newest anchor) | **KILLED** (2 failed, 1 passed) | `test_obligations.py:631`; `test_sweep_obligations_usecase.py:845` |
| 2 | `/clear` window | `obligations.py:518-520` remove the `po_started_at` fallback (return no row) | **KILLED** (2 failed, 1 passed) | same two |
| 3 | `/clear` window | `obligations.py:520` `max(starts, …)` → `min(starts, …)` | **SURVIVED** (239 passed) | none — finding 1 |
| 4 | sweep wiring | `sweep_obligations_usecase.py:109` `po_session_id=…` → `None` | **KILLED** (1 failed) | `test_sweep_obligations_usecase.py:845` |
| 5 | sweep wiring | `sweep_obligations_usecase.py:110` `po.last_stop_at or po.started_at` → `po.started_at` | **KILLED** (1 failed) | `test_sweep_obligations_usecase.py:845` |
| 6 | append-failure return | `reconcile_runs_usecase.py:180` `return` → `pass` | **KILLED** (1 failed) | `test_reconcile_runs_usecase.py:452`, new `assert ParkStoryCommand … not in` at `:463` |
| 7 | append-failure return | `set_run_state_usecase.py:263` `return` → `pass` | **KILLED** (1 failed) | `test_set_run_state_usecase.py:594`, new assert at `:608` |
| 8 | folded notice | `reconcile_runs_usecase.py:203-204` `return True` → `return False` | **KILLED** (1 failed) | `test_reconcile_runs_usecase.py:498`, `:520` |
| 9 | folded notice | `set_run_state_usecase.py:286-287` `return True` → `return False` | **KILLED** (1 failed) | `test_set_run_state_usecase.py:704`, `:727` |
| 10 | folded notice | `reconcile_runs_usecase.py:203-204` delete the early return (falls through to the wake) | **KILLED** (1 failed) | same test, `:522` (wake in `bus.commands`) |
| 11 | folded notice | `set_run_state_usecase.py:286-287` delete the early return | **KILLED** (1 failed) | same test, `:729` (wake in `bus.commands`) |

Mutants 8 and 10 are different reverts of one fix: 8 skips the park, 10 sends the second wake. Both
are red, so the round-5 test pins the branch from both sides. The spec's red-evidence line ("dropping
the early `return True` sent a second wake") matches mutant 10/11: the wake command is in the bus and
the test fails on it.

## Findings

### The start record named on the clear path is untested, and its assertion is a one-element tautology

- **Changed surface:** `runtime/celestia/shared/domain/rules/obligations.py:520`
  ```python
          opened = max(starts, key=lambda pair: pair[0])[1]
  ```
  On the `/clear` fallback this picks the record whose `id` becomes `Obligation.opened_by`.
- **Impacted consumer or site:** `SweepObligationsUseCase._ring` and `_write_overdue`
  (`sweep_obligations_usecase.py:152`, `:168`) copy `row.opened_by` into the DM/PO `notice` `ref`
  and the `obligation.overdue` record; `_escalate` (`:186`) prints "Opened by record …".
- **Existing test evidence:**
  - `test_obligations.py:655`
    ```python
        assert row.opened_by == records["agents/po/sessions.jsonl"][0].id
    ```
    The fixture (`:636`) holds exactly one start record, so both `max` and `min` answer that record.
  - `test_sweep_obligations_usecase.py:872` is the same shape: `records.paths[…][0].id` with one
    seeded start.
  - Mutant 3 (`max` → `min`) passes all four touched files (`239 passed`) and fails only a probe that
    seeds two earlier starts.
- **Missing verification:** a case whose PO log holds two `session.started` records with different
  ids (e.g. `sid-a` at `T1`, `sid-b` at `T2`) and a registry id that has none; assert
  `row.opened_by` is the `T2` record.
- **Demonstration:** probe in the copy. Shipped code with two starts answers
  `opened_by == starts[1].id`; with mutant 3 it answers `starts[0].id`. The shipped suites stay green
  in both.
- **Consequence:** the `obligation.overdue` record and the PO's ring/escalation text point at the
  pre-clear session start. The record a reader would follow to check "since when" is the wrong one,
  and no test observes it.
- **Disposition:** `patch` — add a second earlier start to
  `test_should_open_the_plan_row_at_the_clear_when_the_new_session_has_no_start` and assert
  `opened_by` is the newer record's id; seed a second start in
  `test_should_ring_the_po_when_a_clear_starts_a_new_session_id` and assert the same. That makes
  mutant 3 red.

### The clear window is lost at the next restart that writes a start for the new id

- **Changed surface:** `runtime/celestia/shared/domain/rules/obligations.py:517-520`
  ```python
      window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
      if window:
          opened_at, opened = min(window, key=lambda pair: pair[0])
      elif po_started_at is not None:
          opened_at = po_started_at
  ```
  `po_started_at` is used only when the registry id has **no** logged start.
- **Impacted consumer or site:** the same `open_obligations` call from
  `sweep_obligations_usecase.py:109-110`. After a `/clear`, `LaunchSessionHandler._record_start`
  (`launch_session_handler.py:284-302`) appends `session.started` for the same id on the next runner
  restart, with the restart time. The window then exists and wins over the clear.
- **Existing test evidence:** none of the tests I read cover clear-then-restart.
  `test_should_keep_the_plan_window_when_a_resume_reports_the_same_session`
  (`test_obligations.py:603`) has both starts for `sid-po` and no clear before them, so the oldest
  start is also the clear-shaped anchor. The sweep test (`:845`) has one start, pre-clear, and never
  runs a second pass.
- **Missing verification:** a rule/sweep case with starts `[sid-a@T1, sid-b@T3]`, registry
  `sid-b`, `po_started_at=T2` (the clear), expecting `opened_at == T2`.
- **Demonstration:** probe in the copy against shipped code:
  ```python
  rows = open_obligations({...starts...}, (), SETTINGS, NOW, plan_present=False,
                          repo="acme-shop", po_session_id="sid-b", po_started_at=clear)
  # assert row.opened_at == clear  ->  fails on shipped code
  ```
  Answer: `opened_at = 2026-12-09T11:40Z`, clear = `11:20Z`. This is a defect, not only a missing
  test; it is listed here because no test exists to fail on it.
- **Consequence:** every court restart after a `/clear` re-anchors the plan window at the restart,
  so the deadline and the escalation move later by `restart - clear`. That contradicts the round-5
  report row ("a resume or runner restart with the same id keeps the window") and spec decision 1.
  It is silent: no test, no log line.
- **Disposition:** `patch` and a design decision — either keep the anchor at `po_started_at` when it
  is earlier than the current id's oldest start (a clear marker that survives a restart), or state in
  the spec that a restart after a clear re-anchors, and strike the "keeps the window" claim. Add the
  clear-then-restart case in both forms. Do not close this as a test-only row without choosing which
  behavior is intended.

## Doc row (spec text)

The round-5 spec/decision text cannot fail a test. Searches for `spec-9-21` and `report-9-21` under
`runtime/` and `tests/` return nothing: no test reads the spec. I reverted the round-5 spec hunk in
the copy (bytes from `16bde80f`) and ran the four touched files: `239 passed`, identical to the head.
The file was then restored and its sha256 matched `ff028f84`.

Read against the code, the new text is accurate where it is testable:
`PLAN_SUBJECTS = ("split", "new-epic")` (`shared/domain/rules/decision.py:21`), and the row names
both. Its "registry's id after a `/clear`" precedence describes the effective outcome; the code
prefers the registry id whenever it is present, which is the same id in every non-clear case.

## AC to test, after round 5

| Round-5 row | Test that fails when wrong |
| --- | --- |
| `/clear` opens the window at the clear | `test_obligations.py:631`; `test_sweep_obligations_usecase.py:845` |
| `/clear` window settles on a post-clear push | `test_obligations.py:658` (with the open test; alone it also passes under mutant 2) |
| sweep passes the registry id | `test_sweep_obligations_usecase.py:845` |
| sweep passes the clear time, not `started_at` | `test_sweep_obligations_usecase.py:845` |
| failed move append sends no park, retry sends one | `test_reconcile_runs_usecase.py:452`; `test_set_run_state_usecase.py:594` |
| folded notice parks with no second wake | `test_reconcile_runs_usecase.py:498`; `test_set_run_state_usecase.py:704` |
| **`opened_by` names the newest start** | **none — finding 1** (mutant 3 green over 239 tests) |
| **a restart after a clear keeps the window** | **none — finding 2** (shipped code moves it) |
| spec AC 5 text | no test; read-only check — Doc row above |

## Other findings

- The report's round-5 verification table says the folded-notice mutant "sent a second wake". That is
  true for the delete-the-return revert (mutant 10/11), not for `return True` → `return False`
  (mutants 8/9), which skips the park instead. Both are red, so the row is honest about the outcome
  but names one of two reverts.
- The `else: return []` at `obligations.py:522` is unreachable from the only caller (a PO entry
  always has `started_at`, and no PO entry means no id either). Defensive only; no finding.

## Evidence

Product tests, run in the copy with `uv run --no-project --with pytest==9.2.0 --with
jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q -p no:cacheprovider`:

1. Baseline: `239 passed` over the four touched test files.
2. Mutant rows: the table above. Restores re-hashed the file and matched `git show ff028f84:<path>`.
3. Probes: two rule probes (the two-start clear shape and the clear-then-restart shape), run against
   shipped code and mutant 3. Both probe files, the driver, and `__pycache__` were removed.
4. Cleanup: the review copy holds only the `ff028f84` archive tree; no product file changed.

Not run here: the four full gates (the report's claim at `de84834e`), UAT `TC-9.21-01` (no VM in this
review), and the live court.
