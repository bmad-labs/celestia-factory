# Story 9.21 — edge-case review (round 1)

Commit under review: `27155907` (`6485271c` is the code commit). Read-only: `git archive 27155907`
into `$TMPDIR/celestia-review-edge-9-21/`, then probes there. No VM, no UAT run, no planning edit, no
product edit, nothing left running.

Lens: forgotten corner cases (edge-case hunter). Scope: the diff hunk boundaries and the call sites the
diff changes: the obligation projection, the sweep's plan read, the dispatch answer, the runner's park,
the spec folder, the sync answer, the plan-tree refresh, the item settle.

Verdict: **FAIL**. 1 high, 1 medium, 3 low. AC 2 is unmet on the reconcile retry path. Every other
hunted case is handled, except three narrow ones listed below.

## Findings

### E1 (high) — the reconcile retry drops the refusal, so the claim never parks

- Location: `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:108-115`
  ```python
  answer = self._bus.execute(DispatchStoryCommand(run.story_id, run.lab_id))
  ...
  if answer is None or not getattr(answer, "dispatched", False):
      # The handler logs its refusal and answers None, or a `done` spec answers False.
      continue
  ```
- Input: a `claimed` run whose own Dev session is gone (a runner restart, or a claim whose first
  dispatch answered `None`), and the Lab's Dev live on another Story. The J3 shape.
- Observed at `27155907`: the handler now answers
  `DispatchPresenter(story_id, False, refused="Lab … holds a live Dev Agent session … on Story X")`
  (`dispatch_story_handler.py:32-38`). Line 113 reads only `dispatched`, so the refusal is dropped: no
  `runner` `claimed → parked` record, no DM `notice`, no wake. The run stays `claimed` until
  `claim_wait_min` rings the DM with "move the run on", which never names the holder.
- Proof: `test_probe_reconcile_drops_the_refusal_and_the_claim_stays` — another Story's live Dev plus a
  bus that answers the new presenter. Result: `{"dispatched": []}`, `records.appended == []`, and the
  only bus command is the `DispatchStoryCommand` (no `ParkStoryCommand`).
- Test: none. The existing `test_should_dispatch_the_story_while_another_storys_dev_lives`
  (`test_reconcile_runs_usecase.py:317`) is exactly this shape, but its `DispatchBus` answers
  `dispatched=True`, so it hides the refusal.
- Fix: read `refused` in the reconcile and park there (the same `runner` move, DM `notice` and wake,
  keyed `runner:park:<story>:<claim record id>`), or move `_park_refused_claim` into one rule both
  callers use. The claim id is the newest `run.state-changed` record's id.

### E2 (medium) — a relaunched owner session loses the outcome mark, so the item rings falsely

- Location: `runtime/celestia/shared/domain/rules/obligations.py:233-241`, with
  `runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:376-391`.
- Input: item acked at `t`; the owner answers with `pr open` at `t+1m` (the transport sets
  `last_outcome_at`); the owner's session is relaunched (or resumed) before `t+10m`.
- Observed: the launch writes a fresh `Session(..., last_outcome_at=None)`, and even a resume
  (`:392-400`) copies only compactions and `holdout_read`. `pr open` writes no record, so the new
  check finds neither a record after the ack nor a mark. The `item:` row reopens and the sweep writes
  `rering` at `t+10m`. AC 6 says "no false ring follows".
- Proof: `test_probe_item_reopens_when_the_owner_session_restarted_after_the_answer` (row reopens with
  a markless entry) against `test_probe_item_stays_closed_when_the_outcome_record_exists` (row closed).
- Test: none.
- Fix: carry `last_outcome_at` into the new entry for the same `agent_id` (and into a resume at
  `:392-400`); keep the `/clear` reset at `register_session_start_usecase.py:99-100`. A carried mark
  cannot settle a newer ack, because the check is `>= acked_at`. The alternative is a
  `session.outcome` record the projection settles on.

### E3 (low) — the park does not re-check the live session, so a stale refusal parks

- Location: `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:218-254`.
- Input: the dispatch is refused `CF602` at `t` because Story X's Dev is live; X's session ends at
  `t+ε`, before `_park_refused_claim` writes the park.
- Observed: the park re-reads only the run (`:226-232`), never the registry. The claim parks with
  `reason` "the dispatch was refused: Lab … holds a live Dev Agent session …", which is now false, and
  the DM is rung with that reason.
- Test: none.
- Fix: re-check `live_lab_dev(sessions, f"{lab}-dev", …)` before the park and return when the Lab is
  free (the claim stands and the next reconcile dispatches it); keep the park when the registry cannot
  be read.

### E4 (low) — the park writes are unguarded inside the claim request

- Location: `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:251` (the park record) and
  `:263` (the DM notice).
- Input: the store raises `FactoryError` or `OSError` when the park record or the DM notice is appended,
  after the claim record landed.
- Observed: the exception escapes `execute`, so `agent.run.set` answers an error for a claim that
  happened. A retry with the same request id answers from the claim record (`_answer_again`, `:116-118`)
  and never parks or rings: the claim waits for the deadline.
- Test: none.
- Fix: wrap both appends in `try/except (FactoryError, OSError)` with a warning, as `_look_ahead` does
  at `:173-177`. The DM ring is already keyed, so a later loop can retry it.

### E5 (low) — a claim record with an unreadable time is skipped in silence

- Location: `runtime/celestia/shared/domain/rules/obligations.py:284-286`.
- Input: a `run.state-changed` `to: claimed` whose `time` is not ISO text (a hand edit, a legacy line).
- Observed: `opened_at is None` → `continue`. No row, no log. The J2 silence returns for that Story,
  while the same module logs the analogous case for a push (`:453-455`) and for a validating move
  without a Lab (`:347-349`).
- Proof: `test_probe_claim_with_a_bad_time_opens_no_row` (empty answer, nothing logged).
- Test: none.
- Fix: `logger.warning("%s: a %s move has no readable time; no obligation row", named, state)` before
  the skip.

## Hunted cases: handled or failure

| # | Input | Result | Test |
| --- | --- | --- | --- |
| 1 | a claim whose `opened_at` is missing | **E5**: skipped in silence | none (probe `…bad_time_opens_no_row`) |
| 2 | a run with two claims | handled: only the newest move opens a row (`obligations.py:283-294`), so one row, deadline from the newest claim; the park is keyed per claim id | none in product; probe `…two_claims_open_one_row_on_the_newest` |
| 3 | a park that races the Dev session ending | **E3** | none |
| 4 | a `CF602` for this Story's own Dev vs another Story | handled: the own-Dev branch raises `FactoryError`, not `DispatchHeld` (`dispatch_story_usecase.py:181-187`), so no park; a `None` `story_id` entry is counted as the own Dev on purpose (`live_session.py:62-71`) | `test_should_not_park_when_the_storys_own_dev_is_live` |
| 5 | a `CF602` from a different Lab | handled: `live_lab_dev` filters `agent_id == f"{lab}-dev"` (`live_session.py:38-45`), so another Lab's Dev never refuses | none (not reachable) |
| 6 | the dispatch throwing a non-`CF602` error | handled: the handler answers `None` (`dispatch_story_handler.py:38-46`), no park; the claim rings at `claim_wait_min`. A non-`FactoryError`/`OSError`/`LookupError` escapes after the claim record (pre-existing `set_run_state_usecase.py:209-213`); the reconcile retries it | `test_should_log_and_answer_none_when_the_dispatch_is_refused`, `test_should_keep_the_claim_and_not_raise_when_the_dispatch_is_refused` |
| 7 | a `done` spec with no session started | handled: `DispatchPresenter(dispatched=False, refused=None)` (`dispatch_story_usecase.py:106-107`, `:133-134`) answers no refusal, so no park | `test_should_not_park_when_the_dispatch_answers_a_done_spec`, `test_should_answer_the_done_spec_with_no_refusal_when_the_use_case_answers_not_dispatched` |
| 8 | a spec folder that does not exist | handled: `spec_folder_hint` names a folder, never a glob (`story_spec.py:46-53`), and no code reads `spec_path` (only the writer, `read_build_result_usecase.py:749`), so absence cannot fail a reader. A project-flow Story gets the shared artifacts folder, which names no Story, by settled decision 2 | `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3` |
| 9 | a sync answer when `staging` does not exist (first sync) | handled: `SyncStagingCommand` runs first and creates `staging` from `main` and pushes it (`sync_staging_handler.py:204-243`), so both refs exist and the answer names both; "no staging head" is a guard | `test_should_name_main_and_staging_heads_when_sync_staging_answers` (absent case: none) |
| 10 | a plan merge refused after the tree refresh | handled: the refresh runs after a landed merge and a refused refresh is logged (`execute_request_usecase.py:1033-1047`); the request still answers accepted, and the sync opens `sync:main-staging` plus its own Escalation, so the stale tree is visible. The first claim after such a refusal still answers `CF411` | `test_should_send_no_plan_tree_refresh_when_the_merge_is_refused` (a refused refresh: none) |
| 11 | a `plan:` row when the PO has never started | handled: no `session.started` answers `[]` (`obligations.py:475-484`) | `test_should_open_no_plan_row_when_no_po_session_started` |
| 12 | a `branch.pushed` on `plan/` before the PO started | handled: `_plan_settled` needs `at >= since` (`:503-516`), so the row opens; the ring text names the window and stays true. Settled decision 1 accepts the re-opened window | none in product; probe `…plan_push_before_the_po_start_opens_the_row` |
| 13 | two `decision.recorded` split rows | handled: one is enough (`:511-515`) | `test_should_settle_the_plan_row_when_a_split_decision_is_recorded` (two rows: none) |
| 14 | an item acked and answered in the same second | handled: `>=` on both sides (`:233-241`) | `test_should_keep_an_item_open_when_the_outcome_mark_is_before_the_ack` is the counter-case; equality has no test |
| 15 | a registry entry for a session that ended | an ended entry keeps its mark (`replace` in `refresh_session_status`) and settles correctly; a relaunched entry loses it: **E2** | none |
| 16 | a git read that hangs (timeout) | handled: `GIT_COMMAND_TIMEOUT` (120 s) in `git_cli_api._call` (`:373-380`) raises `FactoryError`, and `_plan_present` counts a fault as present (`sweep_obligations_usecase.py:126-132`), so the PO is not rung. Cost: one loop can wait up to 120 s | none |

## Deletion check

`DispatchRefusals`, `_action_deadline`, `refused_dispatches` and `spec_hint` have no remaining reference
at `27155907` (`grep -rn` over `runtime/` and `tests/`: empty). The refused-dispatches count had one
reader (`obligations.py:484` before the change), so the count's behaviour is re-established by
`claim_wait_min`. `_stories` in the sweep had one caller. No orphan, no regression found.

## Claims check (the report's own testimony)

| Claim | Result |
| --- | --- |
| "the park's ring is written by `SetRunStateUseCase`" | true (`set_run_state_usecase.py:254-269`) |
| "the park keys on `refused`, never on `dispatched is False`" | true (`:214-216`) |
| "`decisions` and `session.started` are read every loop" | true (`obligation_logs.py:20-22`) |
| "the refusal count has one reader and is gone" | true (grep empty) |
| "Both call sites are idempotent" (the refresh) | true: the sync resets `merge/` to `origin/staging` and pushes only when the head moved (`sync_staging_handler.py:204-243`) |
| "Every other refusal … `ReconcileRunsUseCase` retries the dispatch" | true, but the retry drops the refusal: E1 |
| "no design or schema file" | true (`git diff --stat 37b5ebaf 27155907`) |

## Evidence

Read at `27155907` from `$TMPDIR/celestia-review-edge-9-21/` (`git archive`, not the working tree; the
working tree is another Story's branch).

1. `pytest runtime/celestia/shared/domain/rules/test_obligations.py runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py runtime/celestia/modules/delivery/commands/handlers/test_dispatch_story_handler.py runtime/celestia/shared/domain/entities/test_run.py -q`
   → `143 passed`.
2. `pytest runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py -q`
   → `216 passed`.
3. Probes (scratch copy only, not product code):
   `test_probe_edge_9_21.py` in `shared/domain/rules/` → `7 passed`;
   `test_probe_edge_9_21.py` in `delivery/usecases/` → `1 passed`.
4. `py_compile` on `dispatch_story_usecase.py` → compiles. Its `except FactoryError, OSError:` is PEP
   758 syntax, valid on Python 3.14.

Not verified here: the four full gates on `6485271c` (the report's claim, not re-run), UAT
`TC-9.21-01` (not run, no VM per this review), and the live court behaviour after E1's fix.
