# Story 9.21 verification

Verifier: `verifier-9-21`. Commit `27155907` (code `6485271c`), base `37b5ebaf`. Exported copy
`$TMPDIR/celestia-verify-9-21/tree` from `git archive 27155907`. No product edit. No VM.

**Verdict: FAIL.** Nine of ten required mutants are killed. Mutant (i) survives: the named
split-decision test does not read the logs through `read_obligation_logs`, so the loader change is
not pinned. Product code matches the design. The gap is test coverage, not behaviour.

## Four gates (AGENTS.md 9), at `27155907`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1181 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest -q` | `7239 passed, 6 warnings in 741.84s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The tree was re-extracted and `diff -r` against the mutant copy answered `TREE CLEAN`, so no mutant
was left applied.

## Mutants

Each mutant was applied to the exported copy, the named test run, then the file restored.

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | `CLAIMED` deadline returns `None` | `test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00` | KILLED |
| b | `if False:` on the park | `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live` | KILLED |
| c | park on `dispatched is False` | `test_should_not_park_when_the_dispatch_answers_a_done_spec` | KILLED |
| d | `spec_folder_hint` appends `/*.md` | `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3` | KILLED |
| e | answer `main at <sha>` only | `test_should_name_main_and_staging_heads_when_sync_staging_answers` | KILLED |
| f | drop the `_after_plan_merge` refresh | `test_should_refresh_the_plan_tree_when_a_plan_pr_merges` | KILLED |
| g | `if False:` on the `plan:` row | `test_should_open_a_plan_row_for_the_po_when_no_plan_exists_and_no_plan_branch_was_pushed` | KILLED |
| h | item settles on records only | `test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack` | KILLED (`1 failed`) |
| i | `decisions` read only when an item waits | `test_should_settle_the_plan_row_when_a_split_decision_is_recorded` | **SURVIVED** (`1 passed`) |
| j | git fault returns `False` | `test_should_count_the_plan_as_present_when_the_git_read_fails` | KILLED |

**Mutant (i) evidence.** The mutation restored the old loader shape:
`FACTORY_LOGS = ("pushes", "escalations", "obligations")` and `decisions` in `OUTCOME_LOGS`. The named
test passed, and so did the whole sweep file (`29 passed`). Cause: that test calls `open_obligations`
directly with `decisions.jsonl` already in the mapping; no test drives a split decision through
`read_obligation_logs`. Fix: add one sweep test that seeds a PO session and a `decision.recorded`
`subject: split`, then asserts no `plan:` row opens.

## AC map

| AC | Code (`file:line`, quoted) | Test |
| --- | --- | --- |
| 1 | `obligations.py:378` `return opened_at + timedelta(minutes=settings.claim_wait_min)`; `config.py:50` `claim_wait_min: int = 10` | `test_obligations.py:330`, `:346`; `test_sweep_obligations_usecase.py:589`; `test_load_config.py:781` |
| 2 | `set_run_state_usecase.py:214` `refused = getattr(answer, "refused", None)`; `:218` `_park_refused_claim`; `:239` `move_id = f"runner:park:{request.story_id}:{claim_id}"`; `dispatch_story_handler.py:38` `refused=held.message`; `dispatch_presenter.py:21` `refused: str \| None = None`; `run.py:25` `(RunState.CLAIMED, RunState.PARKED): frozenset({"delivery-manager", RUNNER})` | `test_set_run_state_usecase.py:448`, `:472`, `:487`, `:503`; `test_dispatch_story_handler.py:70`; `test_run.py:62` |
| 3 | `story_spec.py:46-53` `spec_folder_hint` returns `.as_posix()`; `read_build_result_usecase.py:469` `spec_path = paths[0] if paths else spec_folder_hint(story_id)` | `test_read_build_result_usecase.py:2090`, `test_story_spec.py:130` |
| 4 | `execute_request_usecase.py:437` `f"main at {short}, staging at {staging_short}"`; `:1036` merge refresh; `:1038-1047` `_refresh_plan_tree` sends `SyncStagingCommand`; `:880` replay refresh | `test_execute_request_usecase.py:6589`, `:1237`, `:1269` |
| 5 | `obligations.py:90` `if not plan_present:`; `:471-514` `_plan_rows`/`_plan_settled`; `obligation_logs.py:22` `FACTORY_LOGS = ("pushes", "escalations", "obligations", "decisions")`; `sweep_obligations_usecase.py:124-131` `_plan_present` with `return True` on fault | `test_obligations.py:510`, `:532`, `:546`, `:560`; `test_sweep_obligations_usecase.py:618`, `:640`, `:654` |
| 6 | `obligations.py:236-239` `session.last_outcome_at is not None` / `>= acked_at` | `test_obligations.py:582`, `:605` |

## Replay keys

- Park move: `set_run_state_usecase.py:239` `f"runner:park:{request.story_id}:{claim_id}"`, claimed id from
  `execute` (`self._dispatch(request, record.id)`). Matches the contract key.
- Park item: `:258` `f"runner:park-item:{request.story_id}:{claim_id}"`.
- Plan-row ring: `sweep_obligations_usecase.py:146` `request_key(row.key, str(action.attempt))` with
  `row.key = plan:<repo>` and `OBLIGATION_KEY = "runner:obligation:"` (`health_digest.py:42`), so
  `runner:obligation:plan:<repo>:<attempt>`. The `obligation.overdue` record uses the same key.

## Routing (AD-26)

No routing found. The diff adds no code that picks the next Agent. The only Agent-directed writes are:

- `set_run_state_usecase.py:258-259`: one `notice` to `DELIVERY_MANAGER`, then `WakeAgentCommand(DELIVERY_MANAGER, NOTICE)`.
- `sweep_obligations_usecase.py:153`: `WakeAgentCommand(row.owner)` for the row's fixed owner.
- `obligations.py:490`: the `plan:` row owner is the constant `Role.PO.value`.

The DM and the PO decide the next step.

## Config parity

| Where | `claim_wait_min` | `plan_wait_min` | `dispatch_refusal_loops` |
| --- | --- | --- | --- |
| `shared/domain/entities/config.py` | `:50` = 10 | `:51` = 15 | `:44` = 3, kept with a comment |
| `shared/config/load_config.py` | via `TimeoutSettings(**settings.get("timeouts", {}))` at `:242` | same | same |
| `shared/config/schemas/factory-config.schema.json` | `:176` | `:181` | `:141` |

The shipped schema is byte-identical to `designs/06-data-modeling/factory-config.schema.json` (`diff -q`
answered nothing; `IDENTICAL`). `configuration.md:109-110` names both waits.

## UAT `TC-9.21-01`

- Case: `tests/uat/testcases/TC-9.21-01-a-claim-ends-in-a-dispatch-or-a-visible-refusal.md`, committed at
  `c3955cc1`. Status `NOT RUN`. Every GWT line ends with two spaces.
- Tools: `tests/uat/harness/wait_until.sh` present and executable.
- Run folder `tests/uat/run/2026-12-09-04/`: **absent**. No exit capture, no evidence.
- Verdict: **NOT RUN**, consistent with the report and the spec's `## Verification`. Not counted as PASS.

## Findings

1. **Test coverage gap (blocking the verdict).** Mutant (i) survives. The split-decision settle path
   is pinned only on the pure rule; nothing proves the loader reads `decisions` every loop.
2. UAT not run. The Story's own end gate is open.
3. `dispatch_refusal_loops` is now a schema-only key with no reader; Q1 sends the stale
   `configuration.md:102` / `obligations.md:96` rows to the epic-close proposal. Accepted.

## Round 2

Head `0d48ca79` (code `2f14f683`), base `37b5ebaf`. Exported copy
`$TMPDIR/celestia-verify-9-21/r2`. No product edit. No VM. The tree was re-extracted and `diff -r`
answered `TREE CLEAN`, so no mutant stayed applied.

**Verdict: PASS.** Fourteen mutants are killed. The round-1 gap (mutant i) is closed by
`test_should_settle_the_plan_row_when_the_sweep_reads_a_split_decision`. UAT is still NOT RUN.

### Gates at `0d48ca79`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest -q` | `7250 passed in 509.39s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The spec's `## Verification` records the gates at `2f14f683` (`1182`, `7250`, `37`), which match.

### Mutants, round 1 set re-run

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | `CLAIMED` deadline returns `None` | claimed-overdue (20:27:00) | KILLED |
| b | `if False:` on the park | `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live` | KILLED |
| c | park on `dispatched is False` | `test_should_not_park_when_the_dispatch_answers_a_done_spec` | KILLED |
| d | `spec_folder_hint` appends `/*.md` | `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3` | KILLED |
| e | answer `main at <sha>` only | `test_should_name_main_and_staging_heads_when_sync_staging_answers` | KILLED |
| f | drop the `_after_plan_merge` refresh | `test_should_refresh_the_plan_tree_when_a_plan_pr_merges` | KILLED |
| g | `if False:` on the `plan:` row | `test_should_open_a_plan_row_for_the_po_when_no_plan_exists_and_no_plan_branch_was_pushed` | KILLED |
| h | item settles on records only | `test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack` | KILLED |
| i | `decisions` read only when an item waits | `test_should_settle_the_plan_row_when_the_sweep_reads_a_split_decision` | KILLED (round-1 survivor, now covered) |
| j | git fault returns `False` | `test_should_count_the_plan_as_present_when_the_git_read_fails` | KILLED |

### Mutants added in round 2

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| k | plan row opens at `max(starts)` again | `test_should_open_the_plan_row_at_the_oldest_po_session_when_the_po_restarted` | KILLED |
| l | reconcile discards `refused` (`if False:`) | `test_should_park_a_claimed_run_when_the_dispatch_answers_a_refusal` | KILLED |
| m | resume clears `last_outcome_at` | `test_should_reset_the_turn_state_and_keep_the_outcome_mark_when_a_resumed_session_reports_its_start` | KILLED |
| n | park append unguarded | `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails` | KILLED |

Each killed mutant printed `1 failed` for the named test; the file was restored after each.

### Stale spec decision 1

`spec-9-21…md:143` still says: "reads as the PO's **newest** `session.started` record". The code opens
at the oldest (`obligations.py:485`, `opened_at, opened = min(starts, key=lambda pair: pair[0])`).
The AC 5 row at `spec:120` also still says "newest". Both lines are stale after A1.

The spec must say:

> 1. "Since the Factory start" (`obligations.md:26`) reads as the PO's **oldest** `session.started`
>    record in the current sessions log: the earliest start the records hold. A PO restart does not
>    re-open the window. A `plan/` branch push, or a `decision.recorded` whose subject is `split` or
>    `new-epic`, at or after that start settles the row.

The AC 5 row must replace its "newest `session.started`" wording with the same oldest-start wording and
name both settling subjects. The spec was not edited.

### AC map at `0d48ca79`

| AC | Code (`file:line`, quoted) | Test |
| --- | --- | --- |
| 1 | `obligations.py:379` `return opened_at + timedelta(minutes=settings.claim_wait_min)`; `config.py:50` `claim_wait_min: int = 10` | `test_obligations.py:330`, `:346`; `test_sweep_obligations_usecase.py:589`; `test_load_config.py:781` |
| 2 | `set_run_state_usecase.py:215` `refused = getattr(answer, "refused", None)`; `reconcile_runs_usecase.py:122` same; `refused_park.py:25` `f"runner:park:{story_id}:{claim_id}"`; `:29` `f"runner:park-item:{story_id}:{claim_id}"`; `run.py:25` `(RunState.CLAIMED, RunState.PARKED): frozenset({"delivery-manager", RUNNER})` | `test_set_run_state_usecase.py:448`, `:472`, `:487`, `:503`, `:543`; `test_reconcile_runs_usecase.py:368`; `test_dispatch_story_handler.py:70`; `test_run.py:62` |
| 3 | `story_spec.py:46-53` `spec_folder_hint`; `read_build_result_usecase.py:469` `spec_path = paths[0] if paths else spec_folder_hint(story_id)` | `test_read_build_result_usecase.py:2090`; `test_story_spec.py:130` |
| 4 | `execute_request_usecase.py:437` `f"main at {short}, staging at {staging_short}"`; `:1038` `_refresh_plan_tree`; calls at `:880`, `:1036` | `test_execute_request_usecase.py:6686`, `:1239`, `:1311`, `:1269` |
| 5 | `obligations.py:485` `min(starts, …)`; `:513` subject in `PLAN_SUBJECTS`; `decision.py:21` `PLAN_SUBJECTS = ("split", "new-epic")`; `obligation_logs.py:22` `decisions` in `FACTORY_LOGS`; `sweep_obligations_usecase.py:124-127` `ls_tree` presence with `return True` on fault | `test_obligations.py:510`, `:532`, `:546`, `:560`; `test_sweep_obligations_usecase.py:625`, `:645`, `:681` |
| 6 | `obligations.py:240` `session.last_outcome_at >= acked_at`; `register_session_start_usecase.py:60` `keep_outcome=request.source == SOURCE_RESUME`; `launch_session_handler.py:403` `last_outcome_at=registered.last_outcome_at` | `test_obligations.py:636`; `test_register_session_start_usecase.py:153`, `:180`; `test_launch_session_handler.py:534` |

### Replay keys

`runner:park:<story>:<claim>` (`refused_park.py:25`), `runner:park-item:<story>:<claim>` (`:29`), and
the plan ring `runner:obligation:plan:<repo>:<attempt>` (`sweep:146` + `health_digest.py:42`). Both park
writers use the shared builders, so the keys cannot drift.

### Routing and config parity

- No routing. The diff adds no next-Agent pick: one DM notice/wake per park, `WakeAgentCommand(row.owner)`
  for the sweep, `Role.PO.value` as the plan row's fixed owner.
- `claim_wait_min = 10` / `plan_wait_min = 15` at `config.py:50-51`; `load_config.py:242` passes the
  `[timeouts]` table; the shipped schema is byte-identical to the design copy; `dispatch_refusal_loops`
  stays at `config.py:44` and schema `:141`.

### UAT `TC-9.21-01`

Case committed, status `NOT RUN`, every GWT line ends with two spaces, `wait_until.sh` executable. No
`tests/uat/run/2026-12-09-05/` or `-04/` folder exists, so there is no exit capture. Ready to run; not
run here.

## Round 3

Head `a98309bd` (code `df491f35`), base `37b5ebaf`. Exported copy `$TMPDIR/celestia-verify-9-21/r3`.
No product edit. No VM. The tree was re-extracted and `diff -r` answered `TREE CLEAN`.

**Verdict: FAIL on the spec check.** Gates and mutants pass. The anchor is the runner's start.
Decision 1 matches it. The spec's AC 5 row does not: it still says "the Factory start as the records
show it" and names only `subject: split`.

### Gates at `a98309bd`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest -q` | `7264 passed in 511.78s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The spec's `## Verification` records the gates at `df491f35` (`1182`, `7264`, `37`), which match.

### Mutants

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | plan row ignores `factory_start` (first-ever start) | `test_should_open_the_plan_row_at_the_factory_start_when_an_older_run_pushed_a_plan`; `test_should_open_a_new_plan_row_when_a_second_factory_run_starts`; `test_should_open_the_plan_row_when_a_split_decision_is_before_the_factory_start` | KILLED (`3 failed, 1 passed`; the passing one is the positive `settle after the start` case, correct) |
| b | ring/health dedupe ignores `opened_at` | `test_should_ring_a_reopened_plan_row_once_when_a_second_factory_run_starts` | KILLED (`1 failed`) |
| c | notice append not retried | `test_should_leave_the_claim_when_the_park_notice_append_fails` (story side) | KILLED (`1 failed`) |
| c′ | same | `test_should_park_on_the_next_pass_when_the_notice_append_fails` (reconcile side) | **SURVIVED** (`1 passed`) |
| d | reconcile find guards removed | `test_should_leave_the_claim_when_the_park_record_cannot_be_read`; `test_should_leave_the_claim_when_the_park_notice_cannot_be_read` | KILLED (`2 failed`) |
| e | decisions ignore `since` | `test_should_open_the_plan_row_when_a_split_decision_is_before_the_factory_start` | KILLED (`1 failed`) |

**c′ finding.** `WindowRecords.records` returns only the seeded runs (`list(self.runs.get(path, ()))`),
so the second `case.run()` re-reads the claimed run and never sees the appended park move. The test
passes whether or not the notice is written before the move. Fix the fake to return appended records, or
assert the notice/move order on the first pass.

### Anchor wiring (E1)

`runner_app.py:307`:

```
RUNNER_STARTED_AT = datetime.now(UTC)
```

`runner_app.py:673` passes it as the sweep's last argument:

```
        RUNNER_STARTED_AT,
```

`SweepObligationsUseCase.__init__` takes `factory_start: datetime | None = None`
(`sweep_obligations_usecase.py:76`) and passes `factory_start=self._factory_start` to
`open_obligations` (`:110`). The rule filters the PO starts (`obligations.py:497-501`):

```
    if factory_start is not None:
        starts = [(moment, record) for moment, record in starts if moment >= factory_start]
    if not starts:
        return []
    opened_at, opened = min(starts, key=lambda pair: pair[0])
```

So the row anchors at the oldest PO `session.started` at or after the runner's own start.

### Spec conformance

- **Decision 1 (`spec:143-145`) matches.** It names "the Factory start the runner passes", the oldest
  PO start at or after it, and that an earlier run cannot anchor or settle.
- **AC 5 row (`spec:120-122`) does not match.** It says "opened at the PO's oldest `session.started` (the
  Factory start as the records show it)" — the start is the runner's, not one the records show — and it
  settles on `decision.recorded` with `subject: split` only, while the code accepts `split` and
  `new-epic` (`PLAN_SUBJECTS`, `decision.py:21`). Replacement text:

> opened at the oldest PO `session.started` at or after the runner's start (`RUNNER_STARTED_AT`, passed
> to the sweep); settled by a `branch.pushed` on a `plan/` branch, or a `decision.recorded` whose
> subject is `split` or `new-epic`, at or after that start; deadline `plan_wait_min` after it.

The spec was not edited.

### AC map at `a98309bd`

| AC | Code (`file:line`, quoted) | Test |
| --- | --- | --- |
| 1 | `obligations.py:386` `return opened_at + timedelta(minutes=settings.claim_wait_min)`; `config.py:50` | `test_obligations.py:330`, `:346`; `test_sweep_obligations_usecase.py:589`; `test_load_config.py:781` |
| 2 | `set_run_state_usecase.py:215` `refused = getattr(answer, "refused", None)`; `reconcile_runs_usecase.py:127` same; `refused_park.py:24-29` both keys; ring-before-move at `set_run_state:240-252`, `reconcile:157-166`; `run.py:25` | `test_set_run_state_usecase.py:448`, `:487`, `:503`, `:570`, `:606`, `:627`; `test_reconcile_runs_usecase.py:368`, `:430`, `:454`, `:476` |
| 3 | `story_spec.py:46-53`; `read_build_result_usecase.py:469` `spec_path = paths[0] if paths else spec_folder_hint(story_id)` | `test_read_build_result_usecase.py:2090` |
| 4 | `execute_request_usecase.py:437` `f"main at {short}, staging at {staging_short}"`; refresh `:1038`, calls `:880`, `:1036` | `test_execute_request_usecase.py:6686`, `:1239`, `:1311`, `:1269` |
| 5 | `obligations.py:497-501` start filter and `min`; `:529` `PLAN_SUBJECTS`; `decision.py:21` `PLAN_SUBJECTS = ("split", "new-epic")`; `obligation_logs.py:22`; `sweep_obligations_usecase.py:124-127` | `test_obligations.py:550`, `:564`, `:592`, `:615`, `:653`, `:681`; `test_sweep_obligations_usecase.py:625`, `:645`, `:681`, `:739` |
| 6 | `obligations.py:247` `session.last_outcome_at >= acked_at`; `register_session_start_usecase.py:60`, `:104-105`; `launch_session_handler.py:403` | `test_obligations.py:636`; `test_register_session_start_usecase.py:153`, `:180`; `test_launch_session_handler.py:534` |

### Replay and dedupe keys

Park keys unchanged: `runner:park:<story>:<claim>`, `runner:park-item:<story>:<claim>`
(`refused_park.py:24-29`). The plan row's write key now names its opening
(`sweep_obligations_usecase.py:292-300`): `runner:obligation:plan:<repo>:<opened_at>:<suffix>`.

### UAT `TC-9.21-01`

Case committed, status `NOT RUN`, GWT lines hard-broken, `wait_until.sh` executable. Latest run folder is
`tests/uat/run/2026-12-08-02/`; no round-3 folder or exit capture. Ready to run; not run here.

## Round 4

Head `16bde80f` (code `e3bf3366`), base `37b5ebaf`. Exported copy `$TMPDIR/celestia-verify-9-21/r4`.
No product edit. No VM. The tree was re-extracted and `diff -r` answered `TREE CLEAN`.

**Verdict: FAIL on the spec check.** Gates and mutants pass. The code anchors the plan window at the
oldest `session.started` of the PO's newest `session_id`. Decision 1 states that anchor. The spec's
AC 5 row still states neither the PO-session anchor nor `new-epic`.

### Gates at `16bde80f`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest -q` | `7271 passed in 520.83s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The spec's `## Verification` records the gates at `e3bf3366` (`1182`, `7271`, `37`), which match.

### Mutants

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | anchor at `max(starts)` (newest start) | `test_should_open_the_plan_row_at_the_oldest_po_session_when_the_po_restarted`; `test_should_keep_the_plan_window_when_a_resume_reports_the_same_session` | KILLED (`2 failed`) |
| b | drop the session-id window (first-ever start) | `test_should_open_a_new_plan_window_when_the_po_restarts_with_a_new_session_id` | KILLED (`1 failed`) |
| c | anchor at the runner process start (`moment >= datetime.now(UTC)`) | `test_should_ring_the_current_po_session_from_the_registered_sweep` | KILLED (`1 failed`) |
| d | plan Escalation key unanchored (`request_key(row.key, "escalation")`) | `test_should_open_a_second_plan_escalation_when_a_new_session_reopens_the_row` | KILLED (`1 failed`) |
| e | A6 guard masked (`if not known:` → `if True:`) | `test_should_write_one_park_when_the_keyed_park_record_precedes_the_claim` | KILLED (`1 failed`) |

Each killed mutant printed `1 failed` (a: `2 failed`) for the named test; the file was restored after
each.

### Anchor

`obligations.py:501-505`:

```
    newest_at = max(moment for moment, _ in starts)
    current = next(record for moment, record in reversed(starts) if moment == newest_at).fields["session_id"]
    window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
    opened_at, opened = min(window, key=lambda pair: pair[0])
```

`RUNNER_STARTED_AT` and the caller-supplied start are gone from `runner_app.py`; the sweep computes the
window from the records alone. Mutant (c) proves a process-start anchor is not in the code.

### Spec conformance

- **Decision 1 (`spec:143-146`) states the PO-session anchor.** It does not name `new-epic`; that
  clause belongs to the settling path, so this is not a defect by itself.
- **AC 5 row (`spec:120-122`) is stale and was not touched this round.** It still reads "opened at the
  PO's oldest `session.started` (the Factory start as the records show it)" — no `session_id` window —
  and "`decision.recorded` with `subject: split`" — while the code accepts `PLAN_SUBJECTS = ("split",
  "new-epic")` (`decision.py:21`). Replacement text:

> opened at the oldest `session.started` of the PO's newest `session_id` (the current PO session: a
> resume keeps the window, a new session id opens a new one); settled by a `branch.pushed` on a `plan/`
> branch, or a `decision.recorded` whose subject is `split` or `new-epic`, at or after that start;
> deadline `plan_wait_min` after it.

The spec was not edited.

### AC map at `16bde80f`

| AC | Code (`file:line`, quoted) | Test |
| --- | --- | --- |
| 1 | `obligations.py:385` `return opened_at + timedelta(minutes=settings.claim_wait_min)`; `config.py:50` | `test_obligations.py:330`, `:346`; `test_sweep_obligations_usecase.py:589`; `test_load_config.py:781` |
| 2 | `set_run_state_usecase.py:215` `refused = getattr(answer, "refused", None)`; `reconcile_runs_usecase.py:127` same; `refused_park.py:24-29` both keys; ring-before-move `set_run_state:240-252`, `reconcile:157-166`; `run.py:25` | `test_set_run_state_usecase.py:514`, `:570`, `:606`, `:627`; `test_reconcile_runs_usecase.py:368`, `:430`, `:454`, `:476` |
| 3 | `story_spec.py:46-53`; `read_build_result_usecase.py:469` | `test_read_build_result_usecase.py:2090` |
| 4 | `execute_request_usecase.py:437`; refresh `:1038`, calls `:880`, `:1036` | `test_execute_request_usecase.py:6686`, `:1239`, `:1311`, `:1269` |
| 5 | `obligations.py:501-505` session window; `:533` `PLAN_SUBJECTS`; `decision.py:21`; `obligation_logs.py:22`; `sweep_obligations_usecase.py:124-127`; Escalation key `:175` via `_record_key` `:290` | `test_obligations.py:536`, `:568`, `:603`, `:622`; `test_sweep_obligations_usecase.py:696`, `:739`, `:802`; `test_runner_app.py:499` |
| 6 | `obligations.py:246` `session.last_outcome_at >= acked_at`; `register_session_start_usecase.py:60`, `:104-105`; `launch_session_handler.py:403` | `test_obligations.py:636`; `test_register_session_start_usecase.py:153`, `:180`; `test_launch_session_handler.py:534` |

### Keys

Park keys unchanged: `runner:park:<story>:<claim>`, `runner:park-item:<story>:<claim>`
(`refused_park.py:24-29`). Plan row writes name their opening through `_record_key`
(`sweep_obligations_usecase.py:290-300`), and the Escalation uses the same anchored key (`:175`).

### UAT `TC-9.21-01`

Case committed, status `NOT RUN`, GWT lines hard-broken, `wait_until.sh` executable. Latest run folder is
`tests/uat/run/2026-12-08-02/`; no round-4 folder or exit capture. Ready to run; not run here.

## Round 5

Head `ff028f84` (code `de84834e`), base `37b5ebaf`. Exported copy `$TMPDIR/celestia-verify-9-21/r5`.
No product edit. No VM. The tree was re-extracted and `diff -r` answered `TREE CLEAN`.

**Verdict: PASS.** The `/clear` window is in the code and the tests pin it. The spec's AC 5 row now
states the PO-session window, the `/clear` case and `new-epic`; decision 1 states the window and the
`/clear` case.

### Gates at `ff028f84`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest -q` | `7276 passed in 458.08s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The spec's `## Verification` records the gates at `de84834e` (`1182`, `7276`, `37`), which match.

### Mutants

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | `/clear` branch ignores the clear time (opens at the newest logged start) | `test_should_open_the_plan_row_at_the_clear_when_the_new_session_has_no_start`; `test_should_ring_the_po_when_a_clear_starts_a_new_session_id` | KILLED (`2 failed`) |
| b | newest logged id again (`current = None`) | same two `/clear` tests | KILLED (`2 failed`) |
| c | failed move append `return` → `pass` | `test_should_park_on_the_next_pass_when_the_park_move_append_fails`; `test_should_leave_the_claim_for_the_retry_when_the_park_write_fails` | KILLED (`2 failed`) |
| d | folded-notice `return True` removed | `test_should_park_when_the_notice_append_folds_an_existing_item` (story and reconcile) | KILLED (`2 failed`) |

Each file was restored after the probe.

### Anchor and `/clear`

`obligations.py:509-521`:

```
    current = po_session_id
    if not current:
        newest_at = max(moment for moment, _ in starts)
        current = next(record for moment, record in reversed(starts) if moment == newest_at).fields[
            "session_id"
        ]
    window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
    if window:
        opened_at, opened = min(window, key=lambda pair: pair[0])
    elif po_started_at is not None:
        opened_at = po_started_at
        opened = max(starts, key=lambda pair: pair[0])[1]
    else:
        return []
```

The sweep passes the registry id and its stop time (`sweep_obligations_usecase.py:109-110`):

```
            po_session_id=po.session_id if po is not None else None,
            po_started_at=(po.last_stop_at or po.started_at) if po is not None else None,
```

So a `/clear` that rebinds the id without a `session.started` opens the window at the clear, and a
resume or runner restart with the same id keeps it.

### Spec conformance

- **AC 5 row (`spec:120-127`) states the PO-session window.** It names the newest id, the oldest start
  of it, the `/clear` variant with the clear's `last_stop_at`, and both settling subjects `split` and
  `new-epic`.
- **Decision 1 (`spec:143-149`) states the window and the `/clear` case.** `new-epic` is not repeated
  there; it belongs to the settling path and is stated in the AC 5 row and `PLAN_SUBJECTS`
  (`decision.py:21`). No defect.

### AC map at `ff028f84`

| AC | Code (`file:line`, quoted) | Test |
| --- | --- | --- |
| 1 | `obligations.py:388` `return opened_at + timedelta(minutes=settings.claim_wait_min)`; `config.py:50` | `test_obligations.py:330`, `:346`; `test_sweep_obligations_usecase.py:589`; `test_load_config.py:781` |
| 2 | `set_run_state_usecase.py:215` `refused = getattr(answer, "refused", None)`; `reconcile_runs_usecase.py:127` same; `refused_park.py:24-29` both keys; `run.py:25` | `test_set_run_state_usecase.py:514`, `:594`, `:659`, `:704`; `test_reconcile_runs_usecase.py:368`, `:452`, `:498`, `:571` |
| 3 | `story_spec.py:46-53`; `read_build_result_usecase.py:469` | `test_read_build_result_usecase.py:2090` |
| 4 | `execute_request_usecase.py:437`; refresh `:1038`, calls `:880`, `:1036` | `test_execute_request_usecase.py:6686`, `:1239`, `:1311`, `:1269` |
| 5 | `obligations.py:509-521` window; `:550` `PLAN_SUBJECTS`; `decision.py:21`; `obligation_logs.py:22`; `sweep_obligations_usecase.py:109-110`, `:127-130`; Escalation key `:175` via `_record_key` `:293` | `test_obligations.py:631`, `:658`, `:536`, `:568`; `test_sweep_obligations_usecase.py:802`, `:845`; `test_runner_app.py:499` |
| 6 | `obligations.py:249` `session.last_outcome_at >= acked_at`; `register_session_start_usecase.py:60`, `:104-105`; `launch_session_handler.py:403` | `test_obligations.py:636`; `test_register_session_start_usecase.py:153`, `:180`; `test_launch_session_handler.py:534` |

### UAT `TC-9.21-01`

Case committed, status `NOT RUN`, GWT lines hard-broken, `wait_until.sh` executable. Latest run folder is
`tests/uat/run/2026-12-08-02/`; no round-5 folder or exit capture. Ready to run; not run here.

## Round 6

Head `5a1f1379` (code `0b55a1c1`), base `37b5ebaf`. Exported copy `$TMPDIR/celestia-verify-9-21/r6`.
No product edit. No VM. The tree was re-extracted and `diff -r` answered `TREE CLEAN`.

**Verdict: PASS.** The clear writes a `session.started`, the anchor is the oldest start of the newest
PO id, and the four window cases are pinned by real tests.

### Gates at `5a1f1379`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest -q` | `7279 passed in 522.87s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The spec's `## Verification` records the gates at `0b55a1c1` (`1182`, `7279`, `37`), which match.

### Mutants

| # | Mutant | Test | Result |
| --- | --- | --- | --- |
| a | the clear writes no start (`self._record_clear` removed) | `test_should_write_a_session_started_record_for_the_clear_session_id` | KILLED (`1 failed`) |
| b | anchor at the newest start of the id (`min(window)` → `max(window)`) | `test_should_keep_the_clear_window_when_a_stop_and_start_reports_the_same_session` | KILLED (`1 failed`) |
| c | newest-id test is real | `test_should_choose_the_newest_po_session_id_when_the_log_holds_two` | PASSES, and it seeds two starts (`sid-a` at −40 min, `sid-b` at −20 min) and asserts the newer id wins. Not a one-start stub. |

Files restored after each probe.

### The four window cases

| Case | Test | Result |
| --- | --- | --- |
| a pre-clear push opens and rings | `test_should_open_the_plan_row_at_the_clear_start` (`test_obligations.py:622`); `test_should_ring_the_po_when_a_clear_starts_a_new_session_id` (`test_sweep_obligations_usecase.py:845`) | PASS |
| a push in the cleared turn settles | `test_should_settle_the_plan_row_when_a_push_comes_after_the_clear` (`:644`) | PASS |
| a stop/start keeps the window | `test_should_keep_the_clear_window_when_a_stop_and_start_reports_the_same_session` (`:663`) | PASS |
| a new PO id opens a new one | `test_should_open_a_new_plan_window_when_the_po_restarts_with_a_new_session_id` (`:568`); `test_should_choose_the_newest_po_session_id_when_the_log_holds_two` (`:688`) | PASS |

### Code

`register_session_start_usecase.py:86` calls `self._record_clear(bound, request)` after the registry
rebind; `:90` writes the `session.started` for the new id at clear time. The anchor (`obligations.py:502-505`):

```
    newest_at = max(moment for moment, _ in starts)
    current = next(record for moment, record in reversed(starts) if moment == newest_at).fields["session_id"]
    window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
    opened_at, opened = min(window, key=lambda pair: pair[0])
```

`last_stop_at` and the registry PO lookup are gone from `_plan_rows`, `open_obligations` and the sweep.

### Spec conformance

- **AC 5 row (`spec:120-127`)** states the oldest start of the newest PO id, the clear writing its own
  start, and the settling subjects `split` and `new-epic`.
- **Decision 1 (`spec:143-149`)** states the same window, the resume/restart keep, the new-id case and
  the clear start. `new-epic` stays in the AC 5 row and `PLAN_SUBJECTS` (`decision.py:21`), where the
  settling path belongs.

### AC map at `5a1f1379`

| AC | Code (`file:line`, quoted) | Test |
| --- | --- | --- |
| 1 | `obligations.py:385` `return opened_at + timedelta(minutes=settings.claim_wait_min)`; `config.py:50` | `test_obligations.py:330`, `:346`; `test_sweep_obligations_usecase.py:589`; `test_load_config.py:781` |
| 2 | `set_run_state_usecase.py:215`; `reconcile_runs_usecase.py:127`; `refused_park.py:24-29`; `run.py:25` | `test_set_run_state_usecase.py:514`, `:594`, `:659`, `:704`; `test_reconcile_runs_usecase.py:368`, `:452`, `:498`, `:571` |
| 3 | `story_spec.py:46-53`; `read_build_result_usecase.py:469` | `test_read_build_result_usecase.py:2090` |
| 4 | `execute_request_usecase.py:437`; `_refresh_plan_tree` `:1038`, calls `:880`, `:1036` | `test_execute_request_usecase.py:6686`, `:1239`, `:1311`, `:1269` |
| 5 | `obligations.py:502-505`; `:533` `PLAN_SUBJECTS`; `decision.py:21`; `register_session_start_usecase.py:86-90`; `obligation_logs.py:22`; `sweep_obligations_usecase.py:127-130` | `test_obligations.py:568`, `:622`, `:644`, `:663`, `:688`; `test_sweep_obligations_usecase.py:845`; `test_register_session_start_usecase.py:179` |
| 6 | `obligations.py:246`; `register_session_start_usecase.py:60`, `:104-105`; `launch_session_handler.py:403` | `test_obligations.py:636`; `test_register_session_start_usecase.py:153`, `:180`; `test_launch_session_handler.py:534` |

### UAT `TC-9.21-01`

Case committed, status `NOT RUN`, GWT lines hard-broken, `wait_until.sh` executable. Latest run folder is
`tests/uat/run/2026-12-08-02/`; no round-6 folder or exit capture. Ready to run; not run here.
