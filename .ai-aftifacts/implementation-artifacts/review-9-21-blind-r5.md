# Story 9.21 blind hunter review, round 5 (final)

Range: `16bde80f...ff028f84` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`, base
`37b5ebaf`. Read at `ff028f84` in an own copy at `$TMPDIR/celestia-review-blind-9-21-r5/repo`
(`git archive`, not the working tree). Lens: is the `/clear` window right, and does the anchor hold
for every session shape? An old finding is repeated only where its fix is wrong.

Method: read the round-5 code diff (`de84834e`), the report `## Round 5`, the spec (decision 1, AC 5
row, AC 5 test row), the ACs (`epics.md:2712-2739`), `obligations.md:26`, and the changed code.
Probes ran in the copy, never in the tree. Product tests in the copy: `83 passed` over the rule and
sweep files. One mutant was applied to the copy and restored (`shasum` matches `ff028f84`). No VM,
no `tests/uat/`, no planning edit, no product edit, nothing left running.

Only product change in the range: the plan anchor (`obligations.py`, `sweep_obligations_usecase.py`).
The rest is tests and docs.

## Verdict

**FAIL.** 0 high, 1 medium, 2 low.

The round-4 M1 fix is right for the shape it named: a `/clear` that rebinds the registry id with no
`session.started` now opens a window at the clear, and a pre-clear push no longer settles it. The
mechanism it chose is wrong: it reads `last_stop_at`, and the registry rewrites that field on every
allowed Stop. So the window keeps moving after the clear.

## Findings

### M1 (medium) — an allowed Stop after the clear moves the window past a push made in the cleared turn

Locations:

- `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:110`
  ```python
              po_started_at=(po.last_stop_at or po.started_at) if po is not None else None,
  ```
- `runtime/celestia/modules/sessions/usecases/check_turn_outcome_usecase.py:113-114` — every allowed
  turn end rewrites the same field:
  ```python
      def _allow(self, entry: Session) -> None:
          self._registry.save(replace(entry, last_stop_at=self._now(), turn_blocks=0))
  ```
  It is called on both the settled and the unsettled end (`:80`, `:84`, `:96`).
- `runtime/celestia/shared/domain/rules/obligations.py:515-521`
  ```python
      window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
      if window:
          opened_at, opened = min(window, key=lambda pair: pair[0])
      elif po_started_at is not None:
          opened_at = po_started_at
  ```
- `runtime/celestia/shared/domain/entities/session.py:38` — the field means the last Stop, not the
  clear: `# The last allowed `Stop`; None reads as `started_at` (AD-26).`

Input: `/clear` at `T0` (registry id `sid-b`, `last_stop_at = T0`). The PO's first cleared turn runs,
pushes `plan/<unit>` at `T0+2 min`, and ends at `T0+3 min`; the Stop writes
`last_stop_at = T0+3`. The plan PR is still open at `T0+16`, so `plan_present` is false.

Failure: `sid-b` has no logged start, so the window opens at `T0+3`. `_plan_settled(since=T0+3)`
(`obligations.py:541-547`) sees the push at `T0+2 < T0+3` and does not settle. The row opens with a
deadline at `T0+18`, the sweep rings the PO and writes `obligation.overdue rering`
(`sweep_obligations_usecase.py:148-158`), and after the ring cap one health record and one Escalation
to the Operations Director follow. The PO is rung for the plan it pushed in that same session. This
fails AC 5 (`epics.md:2735-2736`, "no push to a `plan/` branch since the start"), and it contradicts
spec decision 1 ("the window opens at the clear", `spec-9-21-…:145-149`).

Second effect, same cause: every later turn end that has no plan push moves the window again, so a
PO that ends a turn more often than `plan_wait_min` is never rung. That is a slow silence, not noise.

Proof, at the rule and at the sweep (both pass only while the anchor is the Stop time):

```
test_probe_a_clear_then_a_push_in_the_turn_still_opens_a_row
  assert rows == ()   # FAILED: row(opened_at=02:43, deadline=02:58), the push was at 02:42
test_probe_should_not_ring_the_po_when_the_plan_push_lands_in_the_cleared_turn
  assert plan_rows == []   # FAILED: rering written, {"woken": ["po"]}
```

Test: the new `test_should_settle_the_plan_row_when_a_push_comes_after_the_clear`
(`test_obligations.py:658-680`) passes `po_started_at=clear`, a registry state that no sweep can see:
the Stop that follows the push has already overwritten it. No test models the Stop.

Fix: anchor a cleared session on a mark that only the clear writes. Smallest change that stays inside
decision 1: add `cleared_at: datetime | None = None` to `Session`, set it in the `/clear` branch
(`register_session_start_usecase.py:65-79`) next to `last_stop_at`, and pass it from the sweep instead
of `last_stop_at`; `_plan_rows` uses it as the window start for the registry id and never reads
`last_stop_at`. Then add two cases: clear, push in the turn, Stop after the push → no row; clear, Stop,
no push → the row opens at the clear. Better, and it also fixes L2: write the clear as a record, so the
anchor survives a relaunch, the ledger stays record-only as `obligations.py:1-5` claims, and
`po_started_at` disappears. `session.started` is runner-written (`_catalog.json:296-303`), so a
record needs a new kind or a writer note in the catalog. That is a design change: propose it with
`bmad-correct-course` and correct decision 1, which names `last_stop_at` as the clear time.

### L2 (low) — a stop/start after the clear moves the window to the resume

Locations: `obligations.py:510-517` (above) and `start_factory_usecase.py:649-651`, which resumes the
registry's id when its transcript exists:

```python
        elif session is not None:
            if self._claude_config.has_transcript(cwd, session.session_id):
                resume_session_id = session.session_id
```

Input: clear at `T0`; the court stops and starts at `T5`; the resume writes `session.started` for
`sid-b` at `T5`. `window` is now non-empty, so `po_started_at` is ignored and the window opens at `T5`.

Failure: the clear's window is dropped and a new `plan_wait_min` starts at every restart, so a court
restarted more often than `plan_wait_min` never rings the plan row. Decision 1 says "a resume or runner
restart keeps the window".

Proof:

```
test_probe_a_resume_after_the_clear_moves_the_window_to_the_resume
  assert row.opened_at == CLEAR   # FAILED: 02:55, the resume time
```

Test: none. `test_should_keep_the_plan_window_when_a_resume_reports_the_same_session` covers only a
session that has its own logged start.

Fix: the clear record from M1 covers this case with no extra code, because the window of the cleared
id is then its own start at the clear. Without a record, carry `cleared_at` across the resume: the
resume builds a fresh `Session` from the launch, so `cleared_at` would be lost there too.

### L3 (low) — with no registry PO the fallback still follows the newest logged id, dead or not

Location: `obligations.py:510-514`

```python
    if not current:
        newest_at = max(moment for moment, _ in starts)
        current = next(record for moment, record in reversed(starts) if moment == newest_at).fields[
            "session_id"
        ]
```

Nobody reads `session.ended` or a liveness mark, so the fallback takes the newest start whatever its
state. Round 4 raised this as L1 and said the registry-id choice removes the shape "while the PO is
registered" — true, but two routes reach the fallback:

- A fresh court start: `start_factory` launches the PO after the runner is up, so one loop tick can run
  with `sessions.json` holding no `po` entry and anchor on the previous run's ended session. If that
  run pushed no plan, the new row opens hours in the past and rings at once.
- A PO session that just ended: `advance_stop_usecase.py:139` removes the registry entry before the
  relaunch, so the window sits at the dead session's start until the new launch writes its own start.

Failure: a false ring, then an Escalation, for a court that has no PO session yet. It self-heals when
the new start lands, because the old `obligation.overdue` records fall behind the new window
(`obligations.py:116-120`).

Proof:

```
test_probe_no_registry_po_anchors_the_row_on_a_dead_prior_run_session
  assert row.opened_at == NOW - 3h   # passed: the row opens at the dead session's start
```

Test: none.

Fix: when the fallback has to choose, skip an id whose last record is `session.ended` (round 4's own
fix), and cover it with the dead-newer-session case. Alternatively return no row when the registry has
no PO entry, since the plan row is defined on the PO's current session; then the DM learns nothing
while the PO is missing, so the first option is safer.

## Hunted cases

| # | Input | Result | Test |
| --- | --- | --- | --- |
| 1 | `/clear` with a pre-clear push | handled: the row opens at the clear; the pre-clear push does not settle | `test_should_open_the_plan_row_at_the_clear_when_the_new_session_has_no_start`; probe |
| 2 | `/clear` then a push in the cleared turn, Stop after | **M1**: the Stop moves the window past the push; false ring | probe `…a_clear_then_a_push_in_the_turn_still_opens_a_row`; probe at the sweep |
| 3 | `/clear` on a session that never started (no PO start at all) | no row: `if not starts: return []`, though the registry now holds the id and a time. Only a damaged or rotated sessions log reaches it; `start_factory._last_session_id` treats that log as "start fresh" and raises health | probe `…a_clear_on_a_session_that_never_started_opens_no_row` |
| 4 | runner-only restart, live PO | handled: the id is in the log, `min` keeps the oldest start | probe `…a_runner_only_restart_keeps_the_window` |
| 5 | PO restart with a new id | handled: a new window at the new start | `test_should_open_a_new_plan_window_when_the_po_restarts_with_a_new_session_id`; probe |
| 6 | court stop/start, same id | handled: the oldest start of the id keeps the window | `test_should_keep_the_plan_window_when_a_resume_reports_the_same_session`; probe |
| 6b | court stop/start after a `/clear` | **L2**: the window jumps to the resume | probe `…a_resume_after_the_clear_moves_the_window_to_the_resume` |
| 7 | empty log | no row, as in round 4 | `test_should_open_no_plan_row_when_no_po_session_started`; probe |
| 8 | `last_stop_at` missing | handled: `started_at` anchors earlier, the safe direction | probe `…a_missing_stop_after_a_clear_falls_back_to_the_registry_start` |
| 9 | two clears in a row | handled: the second clear anchors | probe `…two_clears_in_a_row_open_at_the_second_clear` |
| 10 | a newer dead session beside the live registered one | handled while the PO is registered: the registry id wins | probe `…a_registered_po_keeps_the_window_when_a_newer_session_is_dead` |
| 11 | no registry PO (fresh start, or a PO that just ended) | **L3**: the fallback anchors on the dead session | probe `…no_registry_po_anchors_the_row_on_a_dead_prior_run_session` |

Extra checked: the row opens with `opened_by` = the newest start record, so the notice cites the
pre-clear session's start record (`obligations.py:520`); that is the docstring's stated choice and
harmless, the ring text names the time. `open_obligations` now takes eight inputs with two loose
"PO facts" — a data clump; passing the PO `Session` (or the clear record) removes it, and it is the
same change M1 asks for. `check_turn_outcome_usecase.py:136` still calls `open_obligations` without the
plan inputs, so a turn reason never names the plan row; that predates this round and AC 5 does not ask
for it.

## Evidence

Probes in the copy: `shared/domain/rules/test_probe_blind_9_21_r5.py` → 11 passed, 2 failed;
`modules/clocks/usecases/test_probe_blind_9_21_r5_sweep.py` → 1 passed, 1 failed. Each failure records
M1 or L2.

Mutation, applied to the copy, tested, restored (`shasum` of `obligations.py` matches `ff028f84`):

| Mutant | Test | Result |
| --- | --- | --- |
| drop the `po_started_at` branch (`elif False and …`) | `test_obligations.py` + `test_sweep_obligations_usecase.py` | KILLED (`2 failed, 81 passed`) |

Not rerun: the four full gates (`7276 passed` is the report's claim at `de84834e`) and UAT
`TC-9.21-01` (no VM).
