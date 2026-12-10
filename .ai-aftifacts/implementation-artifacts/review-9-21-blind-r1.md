# Story 9.21 blind hunter review, round 1

Range: `37b5ebaf...27155907` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`.
Read at `27155907`. Diff: 91901 bytes (91.9 kB).

Finding floor: sqrt(91.9) = 9.59; + 1 = 10.59; floor = 10; min(10, 10) = **10**.
Found 14.

Method: read the diff, the six ACs (`epics.md:2712-2739`), `plan-9-21.md`, `obligations.md:20,26,43-44`,
AD-6/AD-26, and the code at `27155907` around each changed edge. One probe ran in
`$TMPDIR/celestia-review-blind-9-21/` against an own copy (`git archive 27155907`). No VM, no
`tests/uat/`, no planning edit, nothing left running. The full suite was not rerun; the report's gate
numbers are taken as claimed and are not evidence for the findings below.

## Findings

### High

#### H1. The `plan:` row's deadline moves on every PO (re)start, so a restarting PO is never rung

`runtime/celestia/shared/domain/rules/obligations.py:484`

```python
    opened_at, opened = max(starts, key=lambda pair: pair[0])
```

`starts` is every PO `session.started` (`:475-481`). `launch_session_handler._record_start` writes one on
every launch **and every resume** (`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:281-301`,
`request_id = f"runner:session:{launch.session_id}:{resume|start}"`). The row's deadline is
`opened_at + plan_wait_min` (`:493`) and `_overdue` measures awake time from `opened_at` (`:551`), so each
PO (re)start pushes the deadline forward.

What is wrong:

- **A PO that restarts more often than `plan_wait_min` is never rung.** Probe against the code at
  `27155907`: PO starts at T-40, T-30, T-20, T-10 min, `plan_wait_min=15`, `NOW` T:
  `rows: [('plan:acme', '2026-12-06T03:05:00+00:00')]`, `overdue? False`. No plan exists, and the row can
  never be overdue.
- A single resume delays a live ring: starts at T-20 and a resume at T-5 gave
  `opened_at 02:55, deadline 03:10`, where the first launch gave `deadline 02:55`; at `NOW` 03:00 the row is
  already not overdue.
- The design says the row opens on a loop that finds no plan **"since the Factory start"**
  (`designs/09-story-pipeline/obligations.md:26`). The newest `session.started` is not the Factory start,
  and that change did not go through `bmad-correct-course`.
- The key is fixed `plan:<repo>` (`:489`), so `obligation.overdue` and health records from an earlier
  opening outlive a re-open: `_maintain_health` re-adds the health problem for any open row with a health
  record (`sweep_obligations_usecase.py:230-233`) before the new deadline, and rings already spent count
  against the new opening's `rering_cap`.

Fix: anchor the row on a stable record (the oldest `session.started` of the court, or a runner record
written when the court starts), or persist the opening once and read it back. Key the
`obligation.overdue` records by the opening record id, as the `run:` rows do.

#### H2. A refused dispatch after a runner restart never parks and never rings

`runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:113-115`

```python
            if answer is None or not getattr(answer, "dispatched", False):
                # The handler logs its refusal and answers None, or a `done` spec answers False.
                continue
```

`DISPATCHED_STATES = (RunState.CLAIMED, RunState.BUILDING)` (`:36`), so the reconcile re-dispatches a
claim after a runner restart or after a crash between the claim record and the launch — the path its own
docstring describes. Only `SetRunStateUseCase._dispatch` reads `refused` and parks
(`set_run_state_usecase.py:214-216`). The reconcile gets the new `DispatchPresenter(..., refused=...)` and
drops it.

What is wrong: AC 2 says "the runner writes the run `to: parked` with a reason that names the holder and
rings the Delivery Manager". On the restart path it does neither; the only next signal is the claim
deadline, which is exactly the silence the Story exists to remove. The dropped answer also contradicts the
comment, which still describes the pre-9.21 handler.

Fix: read `refused` here and park through one shared step (or move the park into `DispatchStoryHandler`, so
every caller gets it).

#### H3. The AC 6 settle is wiped by the next session start, so the item reopens and rings

`runtime/celestia/modules/sessions/usecases/register_session_start_usecase.py:99-100`

```python
        if reset_turn and (entry.turn_blocks or entry.last_stop_at or entry.last_outcome_at):
            changes |= {"last_stop_at": self._now(), "last_outcome_at": None, "turn_blocks": 0}
```

`RESET_SOURCES = ("startup", "resume")` (`models/requests/register_session_start_request.py:9`), so every
launch or resume clears `last_outcome_at`. AC 6 (`epics.md:2737-2739`) settles an item on "the owner's
registry outcome mark after the ack", and `obligations.py:236-241` reads exactly that field. `pr open`,
`comment` and `issue open` leave no `.factory` record (`open_pr_usecase.py` writes none), so the mark is the
only evidence.

What is wrong: `open_obligations` recomputes rows from the records each loop and stores no "settled" fact.
After a restart, an item already closed by a mark reopens; its deadline is the item time plus
`item_outcome_wait_min`, already in the past, so the sweep rings the owner at once — the false ring AC 6
forbids. AD-1 restarts sessions as routine maintenance.

Fix: write a durable outcome record for those three writes (a `session.outcome` line, or a
`request`-style line the projection already reads), and settle on that. A turn field that is cleared at
every turn boundary cannot carry a 10-minute obligation.

#### H4. The park's writes are not failure-isolated, so a store fault loses the park for good

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:251` and `:263`

```python
            self._records.append(path, Record.create(RUNNER, STATE_CHANGED, move_id, fields, self._now()))
```

```python
        written = self._records.append(log, item)
```

The claim record is already written at `:121`. `_dispatch` calls `_park_refused_claim` outside its `try`
(`:214-216`), so an `OSError`/`FactoryError` from either append raises out of `execute`. A retry with the
same request id returns `_answer_again` at `:116-118`, so `_park_refused_claim` never runs again: the run
stays `claimed`, the DM gets no notice, and another Story's Dev still holds the Lab.

What is wrong: the sibling writes in this file isolate exactly this fault — `_look_ahead` wraps its append
and logs "the claim is a fact" (`:173-177`), and `_park` catches (`:278-281`). The park does not, although
its docstring says the record is a fact and the loop handles the rest.

Fix: wrap the park's append and the item append like `_look_ahead`, log, and leave the deadline to ring.
Optionally, retry the park from the sweep while the run is still `claimed` and the claim is recent.

### Medium

#### M1. A plan read fault silences the `plan:` row forever, with only a log line

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:127-132`

```python
            return PLAN_INDEX in self._git.ls_tree(self._gate, REMOTE_STAGING_BRANCH)
        except (FactoryError, OSError) as error:
            ...
            return True
```

`GitCliApi.ls_tree` raises through `_local` for a missing ref (`git_cli_api.py:323-339`), and the gate path
that is not a repository raises `FileNotFoundError`. Both read as "plan present", so AC 5's row never opens
in the state it targets — a repo whose `origin/staging` cannot be read and holds no plan. A persistent fault
(gate corrupted, ref pruned) leaves the PO un-rung for the life of the court, and the only trace is one
warning per loop.

Fix: read `ref_sha(gate, REMOTE_STAGING_BRANCH)` first; a missing ref is an empty tree (no plan), not a
fault. For a real read fault, open a health problem so the silence is visible, or keep the row and mark it
unread.

#### M2. The rewritten AC 3 test stopped checking the blocked reason

`runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py:2102-2105`

```python
    assert (result.fields["status"], result.fields["spec_path"]) == (
        "blocked",
        ".ai-aftifacts/specs/spec-todo-cli/stories",
    )
```

The old test also asserted `result.fields["reason"] == f"Story {STORY} has no spec at HEAD {HEAD[:12]}: the build wrote none"`.
That assertion is gone. AC 2's "no Agent writes a made-up `blocked` result" and AC 3's record both depend on
the result still carrying its reason; nothing checks it now.

Fix: assert the reason beside the path (and that it names no glob).

#### M3. The "replayed claim writes one park" test never reaches the park

`runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:495-496`

```python
    world.target.execute(_request())
    world.target.execute(_request())
```

Both calls use the same request id, so the second returns at `set_run_state_usecase.py:116-118`. The park's
own guards (`:240` `find_by_request_id(path, move_id)`, `:260` `find_by_request_id(log, request_id)`) are
never exercised. Each claim record id is unique, and the park key is derived from it, so those guards can
never fire: the docstring's "a replay writes nothing twice" is the caller's request-id dedupe, not the park's.

Fix: drop the guards as dead code, or call `_park_refused_claim` directly in a test. Rename the test to what
it proves.

#### M4. A refused plan-tree refresh is swallowed, and no test takes a claim after the merge

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1044-1046`

```python
        try:
            self._bus.execute(SyncStagingCommand())
        except (FactoryError, OSError, LookupError) as error:
```

AC 4 (`epics.md:2731-2733`) is "the first claim after the merge is not refused `CF411`". The refresh is the
only mechanism. If the sync refuses — a product-file conflict (`STAGING_CONFLICT`), a rejected push, a
missing handler — the merge still answers accepted, the tree stays stale, and the next claim refuses
`CF411`. The new test (`test_execute_request_usecase.py:864-893`) asserts the worktree file only; no test
takes a claim after a Plan merge.

Fix: add the claim-after-merge test (a `SetRunStateUseCase` claim on the refreshed tree). Surface a refused
refresh through the existing health channel instead of a warning log alone.

#### M5. The `plan:` settle table names one of the two plan-approval subjects, and duplicates canonical names

`runtime/celestia/shared/domain/rules/obligations.py:511-513`

```python
        if record.kind == DECISION and record.fields.get("subject") == SPLIT:
```

`rules/decision.py` owns `DECISIONS_LOG`, `DECISION` and `PLAN_SUBJECTS = ("split", "new-epic")`. The row
settles on `split` only; a plan approval recorded as `new-epic` does not. In practice a Plan approval also
pushes its `plan/` branch, so the push usually covers it, but the two subjects are one approval class and
the settle table should name both. Also `DECISIONS`, `DECISION` and `SPLIT` (`:47-49`) duplicate the
canonical names; a catalog path change stops the settle with no error.

Fix: import `DECISIONS_LOG`, `DECISION` and `PLAN_SUBJECTS`, and settle on `subject in PLAN_SUBJECTS`.

#### M6. `Obligation(deadline=None)` survives in a test against a non-optional field

`runtime/celestia/shared/domain/rules/test_turn_outcome.py:72`

```python
        deadline=None,
```

`Obligation.deadline` is `datetime` now (`entities/obligation.py:26`); the fixture was not updated. The
entity contract is contradicted, and any rule in those tests that reads `deadline` would raise `TypeError`.
No gate catches it because no type checker runs.

Fix: pass a real deadline (`NOW + timedelta(minutes=10)`).

### Low

#### L1. A `done` Story whose Lab hosts another live Dev parks the claim

`runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:105-107`

```python
        self._refuse_while_live(command)
        if story.status == DONE:
            return DispatchPresenter(command.story_id, False)
```

`_refuse_while_live` runs first, so a `done` Story with another Story's live Dev in its Lab raises
`DispatchHeld` and the claim parks with a holder reason, although a `done` spec is not a refusal. The new
test (`test_set_run_state_usecase.py:503-510`) uses a stub presenter and never reaches `_refuse_while_live`.

Fix: check `DONE` before `_refuse_while_live`, and test the real use case for both orders.

#### L2. The runner's park skips the retro ring the ordinary park sends

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:254` vs `:135-138`

```python
        self._ring_park(request.story_id, claim_id, reason)
```

The DM's own park branch calls `self._retro(request.story_id, str(PARKED))` after `_park` (`:138`); the
runner's park does not. A park of a unit's last Story therefore never rings the DM for the retro that the
same state move otherwise owes. Decide whether a claim that never built owes a retro; then either send it
or say why not.

#### L3. The own-Dev refusal test raises through a bus path production never takes

`runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:474-475`

```python
    refused = FactoryError(ErrorCode.SESSION_RUNNING, "a live Dev Agent session sid-1 holds Story 4-2")
    world = _world(tmp_path, bus=RaisingDispatchBus(refused))
```

Production's handler catches a plain `FactoryError` and answers `None` (`dispatch_story_handler.py:39-45`);
`_dispatch`'s `except` is not the path the own-Dev refusal takes. The test does not exercise the handler
answer that keeps the claim open.

Fix: use `AnsweringBus(None)` for the own-Dev case and keep a handler-level test for the message.

#### L4. The report miscounts the footprint

`.ai-aftifacts/implementation-artifacts/report-9-21.md:21`

```text
Footprint: 15 product files (1 new `dispatch_held.py`, 2 deleted) and 12 test files; no design or schema
```

The range changes 16 product files (15 changed or new, plus `dispatch_refusals.py` deleted) and 12 test
files. The "2 deleted" counts the deleted test file.

Fix: say 16 product files (1 new, 1 deleted) and 12 test files.

## Acceptance check, as read

| AC | Verdict | Why |
| --- | --- | --- |
| 1 claimed deadline | PASS (code) | `opened_at` is the claim record; two reads agree; `_action_deadline` gone |
| 2 park | **FAIL** | H2 (no park from the reconcile), H4 (a store fault loses it) |
| 3 `spec_path` | PASS (with M2) | folder, never a glob; the reason assertion was dropped |
| 4 sync answer + tree | PASS (with M4) | both heads named; refresh on both merge paths; no claim test |
| 5 `plan:` row | **FAIL** | H1 (deadline moves on a PO restart), M1 (a fault silences it) |
| 6 item settle | **FAIL** | H3 (the mark is cleared by the next session start) |

Not verified here: the full gate numbers (report claim), UAT `TC-9.21-01` (NOT RUN, per the report; out of
scope for this lens).

## Verdict

**FAIL** — 4 high, 6 medium, 4 low. AC 2, 5 and 6 are not met on the paths named. No routing (AD-26) and no
new error code or record kind were introduced, as the report claims.
