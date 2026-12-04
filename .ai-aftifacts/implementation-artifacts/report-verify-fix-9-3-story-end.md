# Verify report — fix for TC-9.3-01, the `story-end` stop recorded `window-closed`

Verifier subagent `verifier-9-3`, independent of the builder. Story 9.3 UAT defect fix.

**Object.** Branch `fix/9-3-story-end-reason`, head `8316d74`, base `main` at `37d4320`. Report:
`.ai-aftifacts/implementation-artifacts/report-fix-9-3-story-end.md`.

**Method.** Gates, the red-before reproduction and the mutation ran in exported copies of `8316d74`
(`git archive 8316d74 | tar -x -C …`), never in the builder tree. A third export of `8683f34` (the 9-11
branch) measured the merged count. The mutated file was restored and its SHA-256 re-checked against
`8316d74` (`f02530c0…`).

## Verdict

**PASS. Safe to merge and rerun the court.** The fix is correct, its new test is red when the deferral is
removed, the branch's four gates are green, and no side effect regresses the tick. Two Low report-accuracy
findings and one observation. The expected 6108 is not the count on this branch; see Gap 1.

## The fix

`refresh_session_status_usecase.py:117-121` (at `8316d74`):

```python
step = shutdown.session(entry.agent_id) if shutdown is not None else None
if shutdown is not None and shutdown.stopping and step is not None:
    continue
```

`_holds_the_tick` (`:326-328`) already keeps the whole tick off a `stop` or `restart` record; the new guard
is therefore the `session`-mode case (Lab destroy, `story-end`). The stop's `AdvanceStopUseCase._end`
records the end from the step (`story-end`, `final_save` from `step.final_save`), removes the registry
entry, then marks the step DONE (`advance_stop_usecase.py:127-130`), so the stop is the only writer of that
session's end.

## Gates (in the gate export of `8316d74`)

| # | Command | Count | Result |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted | PASS |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! | PASS |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6082 passed, 0 failed** (386.86 s) | PASS |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail | PASS |

Sessions + delivery modules: **847 passed**, matching the report.

**Gap 1 — the 6108 is not this branch's count.** `8316d74` collects 6082 tests: 6081 at `b1a51a9` plus the
one new test. 6108 is the collect count of the fix applied on the 9-11 branch: `8683f34` collects 6107,
and with the fix applied it collects 6108 — but that tree still has one pre-existing failure,
`utils/test_error_codes.py::test_should_match_every_row_of_the_design_when_codes_are_listed`, which
reproduces on `8683f34` **without** the fix (`1 failed, 2 passed`). So the report's "6108 passed" is not
reproducible from its stated base; the fix branch itself is 6082 passed.

## Red-before and mutation

The new test is `test_should_keep_the_story_end_and_its_save_when_the_window_closed_tick_falls_in_the_stop_grace`
(`test_refresh_session_status_usecase.py:711`). It passed on `8316d74` (`1 passed`). With the five deferral
lines removed from the export:

```text
E       AssertionError: assert ('window-closed', False) == ('story-end', True)
E         At index 0 diff: 'window-closed' != 'story-end'
FAILED …::test_should_keep_the_story_end_and_its_save_when_the_window_closed_tick_falls_in_the_stop_grace
1 failed
```

The assertion is `test_refresh_session_status_usecase.py:732`; the pair is the run's exact
`('window-closed', False)`. The file was restored byte-equal.

## Side effects

| Case | Result | Evidence |
| --- | --- | --- |
| A window closes during `NOTICE` | Waits for the step: the end is recorded after `final-save` or `FINAL_SAVE_TIMEOUT` 180 s + `SHUTDOWN_GRACE` 10 s | Ad-hoc test in the export: stop `story-end`, no save, window gone, tick at +6 s writes nothing; `advance` at +179 s writes nothing; +181 s sends TERM; +191 s records `('story-end', False)`. `AdvanceStopUseCase._advance` NOTICE branch (`advance_stop_usecase.py:104-116`) |
| No stop step exists | The tick ends the session as before → `window-closed` | `test_should_end_and_resume_a_session_when_its_window_is_gone` (`:178`) passes; the guard needs `shutdown.stopping` and a step |
| The step is DONE | The tick does not see the entry: `_end` removes it before DONE (`:129`), and a session-mode record is cleared when all steps are DONE (`:182`) | Code invariant; a fabricated DONE step with a live entry is skipped (ad-hoc), so the guard is broader than "not DONE" — see Gap 2 |
| Crash or window close outside a stop | Still records `window-closed` | `:178` and `:205` (`test_should_record_a_crash_and_resume_when_the_pane_is_dead`) pass in both suites |

A session stop never runs: the normal paths are bounded (NOTICE ≤ 180 s + 10 s, TERM 10 s), and a dead pid
needs no signal (`posix_process_api.py:78-87` swallows `ProcessLookupError`). If `AdvanceStopUseCase` itself
fails every tick, the record stays and the tick defers each time: that is the stop's ownership and a health
problem, not a reason for the tick to steal the end back. Observation 1.

## UAT case

`tests/uat/testcases/TC-9.3-01-a-build-reaches-the-validator-with-no-nudge.md:95` now requires the session
log to hold one `session.ended` with `end_reason: story-end` **and** `final_save: true`; the plan row
(`tests/uat/test-plan.md:630`) says the same. The case PASS now matches the fix's assertion pair. This
correction is in the working tree, not in `8316d74` (which touches only the two code files).

## Findings

1. **Low — the report's full-suite count is not its branch's.** `8316d74` is 6082 passed; 6108 is the
   collect count after the fix is merged onto 9-11, where 9-11's `test_error_codes` already fails. Quote
   6082 for the branch, or name the tree that gives 6108.
2. **Low — "the step is not DONE" overstates the guard.** The code defers to any step of a stopping
   `session`-mode record. The real path removes the registry entry at DONE, so the outcome is the same; a
   fabricated DONE step with a live entry is skipped. No behaviour defect today.
3. **Observation — the deferral has no age fallback.** A `session`-mode stop that never advances leaves the
   session unended (its entry stays in the registry), whereas the tick would have ended it before this fix.
   The normal bound is 190 s; a wedged `advance_stop` is a health defect for the stop path to report.

## Limits

No court ran. The fix's live proof is the next `factory-lab` run of `TC-9.3-01`, which also covers the
`window-closed`-during-`NOTICE` path only if a window actually closes then. The merged tree's error-codes
failure is 9-11's, reproduced without this fix.
