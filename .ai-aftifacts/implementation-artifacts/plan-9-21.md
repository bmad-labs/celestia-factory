# Build plan: Story 9.21 — A claim ends in a dispatch or a visible refusal

**Approved by the build leader, 2026-12-08.** Plan checks pass against `epics.md:2712-2739`, AD-6, AD-26,
`obligations.md:20,26,43-44` and D1/D3/D31.

Leader decisions on the open questions (all four follow the recommendation):

- **Q1 → (a).** Keep `dispatch_refusal_loops` in `TimeoutSettings` and in the schema; delete only the code
  (`DispatchRefusals`, the parameter, the wiring). One comment in `config.py` says why the key stays. The
  stale `configuration.md:102` / `obligations.md:96` rows go to the epic-close correct-course proposal.
- **Q2 → (a).** Open the `plan:` row at the PO's newest `session.started` record.
- **Q3 → (a).** Reuse `SyncStagingCommand` in `_after_plan_merge`; no new command, no new design row.
- **Q4 → (a).** Report the `P_BUILD_RESULT.schema.json` `spec_path` description; do not edit it here.
- The plan's seven contradictions stand: the park's ring is written by `SetRunStateUseCase`; the park keys on
  a new `refused` field, never on `dispatched is False`; plan presence is read with `ls_tree` on the gate;
  `decisions` and `session.started` are read every loop; `_action_deadline` is deleted.

Source: `spec-9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal.md` (status `ready-for-dev`).
ACs: `epics.md:2712-2739`. Branch: `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`,
cut from `feat/epic-9-reliability` @ `c3955cc1`.

Baseline: every product file below was read at `c3955cc1` with `git show`. The working tree holds
another agent's edits (`.ai-aftifacts/implementation-artifacts/current-situation-epic-9-reliability.md`,
`tests/uat/run/2026-11-10-01/{product,product19}`, `plan-9-26.md`); no product file is dirty. Do not run
the full suite until 9.26's builder has committed.

Design at `c3955cc1` is already amended for this Story: `obligations.md:20,26,43-44`, `README.md:187`
(canon row) and `README.md:248` (D31), `configuration.md:109-110`, `factory-config.schema.json:176,181`,
and AD-6's writer table already says "the runner parks a claim whose dispatch a live session refused,
naming the holder" (`ARCHITECTURE-SPINE.md:340`). **No design edit is needed for the six ACs.** One row
goes stale (Q1).

## Drift check

Every `file:line` the spec cites, against the code at `c3955cc1`.

| Spec cites | Current | Symbol, or the quoted line | Verdict |
| --- | --- | --- | --- |
| `epics.md:2712-2739` | 2712-2739 | Story 9.21, six ACs 2720-2739 | OK |
| `ARCHITECTURE-SPINE.md:340` | 340 | `Run state claimed, parked` writer row: "the runner parks a claim whose dispatch a live session refused, naming the holder (J3, D3)" | OK |
| `obligations.md:20` | 20 | `claimed` row, deadline `claim_wait_min` | OK |
| `obligations.md:26` | 26 | `plan:<repo>` row | OK |
| `obligations.md:43-44` | 43-44 | an `item:` row settles on the registry outcome mark | OK |
| `designs/README.md:187` | 187 | canon row `claimed` → `parked` by the runner | OK |
| `README.md` D31 | 248 | D31 names the deadline, the park and `plan_wait_min` | OK |
| `configuration.md` `claim_wait_min`, `plan_wait_min` | 109, 110 | both rows, 10 and 15 min | OK |
| `factory-config.schema.json` both keys | 176, 181 | both present, `minimum: 1`, defaults 10 and 15 | OK |
| `reconcile_runs_usecase.py:100-106` | 100-106 | `live_dev_session(...) is not None: continue` | OK |
| `obligations.py:357-358` | 357-358 | `if state == RunState.CLAIMED: return None` | OK |
| `obligations.py:482-484` | 483-484 | `return row.refusals >= settings.dispatch_refusal_loops` at **484** | **DRIFT** (1 line) |
| `dispatch_story_usecase.py:168-193` | 168-195 | `_refuse_while_live`; lab-held raise ends at 195 | **DRIFT** (end +2) |
| `dispatch_story_usecase.py:181-185` | 183-187 | the own-Story `CF602` (`session = live_dev_session(...)` at 180) | **DRIFT** (2 lines) |
| `dispatch_story_handler.py:30-44` | 30-45 | `execute`, `return answer` at 45 | **DRIFT** (end +1) |
| `story_spec.py:46` | 46 | `def spec_hint(story_id)` | OK |
| `read_build_result_usecase.py:469` | 469 | `spec_path = paths[0] if paths else spec_hint(story_id)` | OK |
| `execute_request_usecase.py:422-433` / `:429-433` | 422-433 | `_sync_staging`; head read 429, answer 431-433 | OK |
| `sync_board_handler.py:198-206` | 198-206 | `_refresh_staging_tree` | OK |
| `obligations.py:202-218` | 202-218 | `_item_settled` | OK |
| `session.py:40` | 40 | `last_outcome_at: datetime \| None = None` | OK |
| `dispatch_refusals.py:13` | 13 | `self._counts: dict[str, int] = {}` | OK |
| `config.py:33-47` | 32-47 | `@dataclass` at 32, fields 36-47 | OK (inside) |
| `load_config.py:242` | 242 | `settings["timeouts"] = TimeoutSettings(**settings.get("timeouts", {}))` | OK |
| `obligations.py:353` | 353 | `"""The deadline of a state row … None for the claimed row."""` | OK |
| `obligations.py:482-485` | 482-485 | `_overdue` | OK |
| `obligations.py:488-497` | 488-496 | `_action_deadline` | OK (end -1) |
| `obligations.py:63-84` | 63-83 | `open_obligations`; `sessions` parameter at 65 | **DRIFT** (end -1) |
| `obligations.py:272` | 272 | `refusals_for_story = refusals.get(named, 0) if state == RunState.CLAIMED else 0` | OK |
| `obligations.py:159-194` | 159-194 | `_item_rows` | OK |
| `test_sweep_obligations_usecase.py:572` | 572 | `test_should_not_ring_a_claimed_row_when_a_restart_cleared_its_refusal_count` | OK |
| `run.py:24` | 25 | `(RunState.CLAIMED, RunState.PARKED): frozenset({"delivery-manager"})` | **DRIFT** (1 line) |
| `set_run_state_usecase.py:201-210` / `_park :212-222` | 201-210, 212-222 | `_dispatch`, `_park` | OK |
| `sweep_obligations_usecase.py:82-97` | 82-97 | `execute`; `open_obligations(...)` at 97 | OK |
| `obligation_logs.py:21` | 21 | `FACTORY_LOGS = ("pushes", "escalations", "obligations")` | OK |
| `check_turn_outcome_usecase.py:136` | 136 | `rows = open_obligations(logs, sessions, settings, self._now())` | OK |

### Claims the code contradicts, or cannot support

1. **"The ring to the DM is the park's own `notice` item through the existing wake path" — false.**
   `ParkStoryUseCase.execute` (`park_story_usecase.py:40-44`) stops the Dev session and sets
   `parked: true` in `worktrees.json`; it writes no item and wakes nobody. The park's ring must be
   written by `SetRunStateUseCase` (Task 4). Without it AC 2's "rings the Delivery Manager" is unmet and
   the only next ring is the `parked` row at `parked_wait_min` (30 min).

2. **`DispatchRefusals` also folds a `done` spec into the same "refused" answer.** `execute` answers
   `DispatchPresenter(story_id, False)` at `dispatch_story_usecase.py:106` and `:133` (a `done` spec, no
   session started), and the handler counts it as a refusal at `dispatch_story_handler.py:41-43`. So the
   park must key on a new `refused` field, never on `dispatched is False`; otherwise a `done` spec parks
   the run.

3. **"one `git` read … at the fetched `origin/staging` of the work clone" — wrong clone and an
   unreadable-fault hole.** The claim reads the plan *content* from `home.gate/merge`
   (`runner_app.py:565-567`) and the SHA from the **gate** (`set_run_state_usecase.py:467-474`); the work
   clone holds no `origin/staging` read here. And `GitCliApi.file_at` answers `None` for **both** a
   missing file and a failed `git show` (`git_cli_api.py:257-259`), so a fault would read as "no plan"
   and ring the PO. Read presence with `ls_tree(gate, origin/staging)`, which raises through
   `_local` (`git_cli_api.py:264-275`).

4. **`decision.recorded` is not read every loop.** `read_obligation_logs` loads `decisions` only when an
   acked item may still wait for an outcome (`obligation_logs.py:22-23,33-35`). The plan row's second
   settle path needs it always (Task 8).

5. **`session.started` is not read at all.** `AGENT_LOGS = ("inbox", "turns")`
   (`obligation_logs.py:19`). The plan row's opening time needs the PO's `session.started` records
   (Task 8); the registry's `started_at` is the alternative (Q2).

6. **`_action_deadline` becomes dead, not just smaller.** Once every row carries a deadline,
   `_action_deadline` (`obligations.py:488-496`) has no caller path left. Delete it (section 3: remove
   what this change orphans); do not keep a guarded stub.

7. **`DispatchRefusals` is safe to delete — the count has one reader.** Readers: `runner_app.py:224,510,
   596,672,925,982`; `sweep_obligations_usecase.py:15,72,96`; `dispatch_story_handler.py:6,26,34,42,44`;
   `obligations.py:68,77,80,242,272`; tests `test_dispatch_refusals.py`, `test_dispatch_story_handler.py`,
   `test_publish_wiki_handler.py:625`, `test_sweep_obligations_usecase.py:12,309,578,778`,
   `test_obligations.py:315`. Only `obligations.py:484` reads the **count**; nothing reads it after AC 1.
   Delete the class, the parameter and the wiring. **Keep `dispatch_refusal_loops` in
   `TimeoutSettings`** while the schema keeps the key — `load_config.py:242` passes the `[timeouts]`
   table as keyword arguments, so an unknown key is a `TypeError`, and
   `shared/config/test_schemas.py:27` byte-compares the shipped schema with the design. Q1 owns the
   orphan.

## Tasks

Ordered; each names its AC and its contract.

### 1. AC 1 + AC 5 — the two waits in `TimeoutSettings`

- `runtime/celestia/shared/domain/entities/config.py:36-47`: append `claim_wait_min: int = 10` and
  `plan_wait_min: int = 15` after `escalate_after_min`. Leave `dispatch_refusal_loops: int = 3` (line 42)
  in place, with the comment that the schema still names it (Q1) — a comment, not a new field.
  Contract: `obligations.md:20,26`, `configuration.md:109-110`.
- `runtime/celestia/shared/config/load_config.py`: **no change**; `TimeoutSettings(**timeouts)` at :242
  picks both up.
- `runtime/celestia/shared/domain/entities/test_config.py:335-360`: extend `_obligation_waits` with the
  two fields so the default case (`10`, `15`) and the partial case are both asserted.
- `runtime/celestia/shared/config/test_load_config.py`: add
  `test_should_read_claim_wait_min_and_plan_wait_min_when_timeouts_set_them`, appending
  `claim_wait_min = 12` and `plan_wait_min = 18` to the `[timeouts]` table and asserting `(12, 18)`.

### 2. AC 1 — the claimed row gets a time deadline

- `runtime/celestia/shared/domain/rules/obligations.py:357-358`: replace `return None` with
  `return opened_at + timedelta(minutes=settings.claim_wait_min)`; rewrite the docstring at :353.
- `:482-485`: `_overdue` keeps the time branch alone:
  `return clock.awake_since(row.opened_at).total_seconds >= (row.deadline - row.opened_at).total_seconds()`.
- `:488-496`: delete `_action_deadline`; `overdue_actions` (`:105`) sets `deadline = row.deadline`.
- `:68,77,80,242,272`: drop `refused_dispatches`, the local `refusals`, the `_run_rows` parameter and
  `refusals_for_story`; the `Obligation(...)` call at :274-285 loses `refusals=`.
- `runtime/celestia/shared/domain/entities/obligation.py:17,25`: `deadline: datetime` (drop `| None`), and
  drop the "None only for the claimed row" sentence from the docstring.
- Contract: AD-26 (`ARCHITECTURE-SPINE.md:620`, "every record that asks for work opens an obligation with
  one owner, one deadline"), D1 (`proposal:419`), `obligations.md:20`.

### 3. AC 1, A4 — delete the in-memory refusal counter

- Delete `runtime/celestia/shared/common/utils/dispatch_refusals.py` and
  `runtime/celestia/shared/common/utils/test_dispatch_refusals.py`.
- `runtime/celestia/modules/delivery/commands/handlers/dispatch_story_handler.py`: `__init__` keeps only
  the use case (line 26); drop the `refused`/`dispatched` calls at :34,42,44.
- `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py`: drop the import (:15), the
  constructor argument (:72), the local `refusals` mapping (:96), `_stories` (:266-271) and the
  docstring's last sentence (:59-61). `PurePosixPath` (:6) becomes unused with `_stories`; remove it.
- `runtime/celestia/apps/runner_app.py`: drop the import (:224), `refusals = DispatchRefusals()` (:510),
  the two pass-throughs (:596, :672) and the `_command_handlers` parameter (:925) with its argument
  (:982).
- Tests: `test_dispatch_story_handler.py` constructor calls (:31,44,58,70,85,99),
  `test_publish_wiki_handler.py:625`, `test_sweep_obligations_usecase.py:12,309,578,778`,
  `test_obligations.py:315`.
- Contract: D1/A4 (`proposal:602`, "the time deadline replaces the in-memory count"); AGENTS.md 3 (delete
  what the change orphans).

### 4. AC 2 — the dispatch answers the holder; the runner parks the claim

- `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:168-195`: add
  `class DispatchHeld(FactoryError)` above the class ("`CF602` while another Story's live Dev holds the
  Lab"). Raise it at :191-195 with the existing message (Lab, session, holder). Keep
  `FactoryError(ErrorCode.SESSION_RUNNING, …)` at :183-187 for this Story's own Dev. No new error code:
  the subclass carries `CF602`.
- `runtime/celestia/modules/delivery/models/presenters/dispatch_presenter.py:15-19`: add
  `refused: str | None = None` after `message`; leave `to_data` unchanged.
- `runtime/celestia/modules/delivery/commands/handlers/dispatch_story_handler.py:30-45`: catch
  `DispatchHeld` **before** `(FactoryError, OSError)` and answer
  `DispatchPresenter(command.story_id, False, refused=error.message)`; the other errors keep `None`.
- `runtime/celestia/shared/domain/entities/run.py:25`: add `RUNNER` to
  `(RunState.CLAIMED, RunState.PARKED)`.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py`:
  - `execute` (:132-134) passes the claim record's id: `self._dispatch(request, record.id)`.
  - `_dispatch` (:201-210) keeps the existing `except`, then reads the answer: a non-empty
    `getattr(answer, "refused", None)` calls a new `_park_refused_claim(request, claim_id, refused)`
    (the `getattr` matches `reconcile_runs_usecase.py:113`; no `delivery` presenter import).
  - `_park_refused_claim` re-reads the run (`Run.from_records`), returns unless it is still
    `RunState.CLAIMED`, then `after = run.move(RunState.PARKED, RUNNER)` (a `RunMoveRefused` is logged),
    appends the move keyed `runner:park:<story_id>:<claim id>` with
    `reason = f"the dispatch was refused: {refused}"`, calls the existing `_park(story_id, lab)`
    (:212-222), writes one `notice` to the DM inbox keyed
    `runner:park-item:<story_id>:<claim id>` whose `summary` is the reason, and wakes the DM
    (`WakeAgentCommand`, already imported). A wake fault is logged, never raised. No cost record: the
    claim already wrote one and a park spends nothing.
- Contract: AD-6 (`spine:340`), `README.md:187` (canon row), `obligations.md:20` ("also the runner's
  park of a claim whose dispatch a live session refused; the park names the holder"), D3 (`proposal:421`).

### 5. AC 3 — `spec_path` is a real folder, never a glob

- `runtime/celestia/shared/domain/rules/story_spec.py:46-54`: replace `spec_hint` with
  `spec_folder_hint(story_id) -> str`, answering
  `spec_folder(QUICK_FLOW, quick_unit(story_id)).as_posix()` for an id with a dot and
  `spec_folder(PROJECT_FLOW, story_id).as_posix()` otherwise. The glob producer disappears at its source.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:53,469`: import and use it;
  `spec_path = paths[0] if paths else spec_folder_hint(story_id)`.
- `runtime/celestia/shared/domain/rules/test_story_spec.py:130-145`: rename and re-assert the folder
  (`".ai-aftifacts/implementation-artifacts"`, `".ai-aftifacts/specs/spec-add-login/stories"`).
- Contract: `epics.md:2728-2729`; `P_BUILD_RESULT.schema.json:25-28` (`minLength: 1` is why "empty" is
  met by the folder, settled decision 2).

### 6. AC 4a — the sync answer names both heads

- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:429-433`: read
  `refs/remotes/main` and `refs/remotes/staging` from the gate; answer
  `f"main at {main_short}, staging at {staging_short}"` (12 chars each, `"no main head"` /
  `"no staging head"` when absent). Keep `outside_key = f"sync-staging:{main_head}"`.
- `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:6501-6518`: the three
  `startswith("main and staging agree at ")` assertions become the new text, including the staging head.
- Contract: `epics.md:2731-2733`; `git.md:22` (`sync-staging` exits with both refs read); D31.

### 7. AC 4b — a Plan merge leaves a fresh plan tree

- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py`: add
  `_refresh_plan_tree()` that sends `SyncStagingCommand()` (already imported at :15) and catches
  `(FactoryError, OSError, LookupError)` with a warning — `LookupError` is the unregistered-handler
  answer (`command_bus.py:20-22`), which is why the existing Plan-merge tests stay green. Call it at the
  end of `_after_plan_merge` (:1019-1028), which covers both merge paths (`_merge_plan` :906,
  `_merge_inside` :1010), **and** in the already-merged replay branch (:869-874), before its `_done`, so a
  crash between the merge and the refresh heals on the retry. Both call sites are idempotent.
- Reuse, do not add: `SyncStagingCommand` is a `delivery` command (`modules.md:53`), it resets
  `gate/merge` to `origin/staging` as its first step (`sync_staging_handler.py:203-214`), and it is a
  no-op merge when `main` has not moved. No new command, no `modules.md` row, no `publishing` import; the
  merge path already sends `delivery` commands after a merge. D18: a bus command is the module contract;
  no internals cross.
- Contract: `epics.md:2731-2733`; AD-7 (`spine:261`); `modules.md:178,195`; the comment at
  `runner_app.py:565-567` that names this freeze.

### 8. AC 5 — the `plan:` row

- `runtime/celestia/shared/files/repositories/obligation_logs.py:19-23`: add `"sessions"` to
  `AGENT_LOGS` and move `"decisions"` into `FACTORY_LOGS`. Update the docstring ("the same eleven
  families" -> the new count).
- `runtime/celestia/shared/domain/rules/obligations.py`:
  - `PLAN_PREFIX = PLAN_BRANCH_PREFIX` (import it from `shared/domain/constants/branches.py`; the module
    imports only `constants.timings` today) and `DECISION = "decision.recorded"`, `SPLIT = "split"`
    beside the other kinds (:46-51). A `PLAN_INDEX` import is **not** needed: presence is the sweep's
    read, not the rule's.
  - `SETTLED_BY["plan"] = ("a branch.pushed on a plan/ branch", "a decision.recorded with subject split")`.
  - `_plan_rows(records_by_log, settings) -> list[Obligation]`: take the PO's newest `session.started`
    from the `agents/po/sessions.jsonl` log (`_agent_of(path, "sessions.jsonl") == "po"`); return `[]`
    when there is none. Return `[]` when a `branch.pushed` whose `branch` starts with `plan/` is at or
    after that time, or a `decision.recorded` with `subject: split` is. Otherwise one row:
    key `plan:<repo>`, owner `Role.PO.value`, `opened_by` the session record's id, `opened_at` its time,
    `deadline = opened_at + timedelta(minutes=settings.plan_wait_min)`, and the summary
    `No plan exists at staging's head and no Plan branch was pushed since <opened_at, %Y-%m-%dT%H:%MZ>.`
    spelled with the backticks the design uses around `staging`.
  - `open_obligations(..., plan_present: bool = True)`: add the rows only when `plan_present` is False.
    The default keeps `check_turn_outcome_usecase.py:136` correct and keeps `git` out of the hook
    process.
- `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py`: constructor gains
  `git: GitApi, gate: Path, repo_slug: str`; `_plan_present()` answers
  `PLAN_INDEX in ls_tree(gate, REMOTE_STAGING_BRANCH)` and `True` on `(FactoryError, OSError)` — a fault
  never rings the PO; pass `plan_present=` to `open_obligations` (:97).
- `_row_state` (:247-252): return `"plan"` for a key starting `plan:` (today it answers `""`, because the
  key has two segments); `SETTLES["plan"] = "open the Plan PR for the next unit"` (:41-47).
- `runtime/celestia/apps/runner_app.py:665-673`: pass `outside.git`, `home.gate`, `repo.slug`; drop
  `refusals` (Task 3).
- Contract: `obligations.md:26`; AD-26; D1/D31; `configuration.md:110`.

### 9. AC 6 — the registry outcome mark settles an item

- `obligations.py:78-80,159-194`: `_item_rows(records_by_log, settings, sessions)`.
- `:202-218`: `_item_settled(item, ack, owner, records, sessions)` adds
  `any(session.agent_id == owner and session.last_outcome_at is not None and session.last_outcome_at >= acked_at for session in sessions)`.
- `open_obligations` already holds `entries = tuple(sessions)` (:76); pass it.
- Contract: `obligations.md:43-44`; AD-26 (`spine:618`, the registry mark); D31.

### 10. Gates, UAT and records

- Four commands in order (AGENTS.md 9), then `TC-9.21-01` on `factory-lab` (AGENTS.md 15), then write the
  result into the spec's `## Verification` and the Story report. Do not edit this plan.

## First failing test per AC

Verbatim from the spec's map, plus what this plan adds.

| AC | Test | File |
| --- | --- | --- |
| 1 | `test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00` | `shared/domain/rules/test_obligations.py` |
| 1 | `test_should_build_the_same_claimed_deadline_when_the_records_are_read_twice` | same |
| 1 | `test_should_ring_the_dm_when_a_claimed_row_passes_claim_wait_min` (replaces `:572`) | `modules/clocks/usecases/test_sweep_obligations_usecase.py` |
| 1 | `test_should_read_claim_wait_min_and_plan_wait_min_when_timeouts_set_them` | `shared/config/test_load_config.py` |
| 2 | `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live` | `modules/story/usecases/test_set_run_state_usecase.py` |
| 2 | `test_should_not_park_when_the_storys_own_dev_is_live` | same |
| 2 | `test_should_write_one_park_when_the_claim_is_replayed` | same |
| 2 | `test_should_return_the_refusal_naming_the_holder_when_the_dispatch_answers_cf602` | `modules/delivery/commands/handlers/test_dispatch_story_handler.py` |
| 2 | `test_should_allow_the_runner_to_park_a_claimed_run` | `shared/domain/entities/test_run.py` |
| 3 | `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3` | `modules/delivery/usecases/test_read_build_result_usecase.py` |
| 4 | `test_should_name_main_and_staging_heads_when_sync_staging_answers` | `modules/delivery/usecases/test_execute_request_usecase.py` |
| 4 | `test_should_refresh_the_plan_tree_when_a_plan_pr_merges` | same |
| 5 | `test_should_open_a_plan_row_for_the_po_when_no_plan_exists_and_no_plan_branch_was_pushed` | `shared/domain/rules/test_obligations.py` |
| 5 | `test_should_settle_the_plan_row_when_a_plan_branch_is_pushed` | same |
| 5 | `test_should_open_no_plan_row_when_the_plan_is_present` | same |
| 5 | `test_should_count_the_plan_as_present_when_the_git_read_fails` | `modules/clocks/usecases/test_sweep_obligations_usecase.py` |
| 6 | `test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack` | `shared/domain/rules/test_obligations.py` |
| 6 | `test_should_keep_an_item_open_when_the_outcome_mark_is_before_the_ack` | same |

Tests the spec misses, added by this plan:

| Test | File | Why |
| --- | --- | --- |
| update `test_should_reuse_the_claimed_rows_first_deadline_when_it_escalates` (`:772-797`) | `test_sweep_obligations_usecase.py` | it drops the refusal fixture; its `deadline` assertion moves from `02:51:00Z` to `02:31:00Z` (claim `02:21` + `claim_wait_min` 10) |
| delete/replace `test_should_mark_the_claimed_row_overdue_when_the_refusals_reach_the_cap` (`:309`) | `test_obligations.py` | the refusal path is gone |
| update `test_should_run_the_sync_again_when_the_delivery_manager_requests_sync_staging` (`:6516-6518`) | `test_execute_request_usecase.py` | the answer text changes |
| `test_should_not_park_when_the_dispatch_answers_a_done_spec` | `test_set_run_state_usecase.py` | a `dispatched=False` answer is not a refusal (contradiction 2) |
| `test_should_send_no_plan_tree_refresh_when_the_merge_is_refused` | `test_execute_request_usecase.py` | a refused merge must not touch the tree |
| `test_should_count_the_plan_as_absent_when_the_tree_holds_the_file` | `test_sweep_obligations_usecase.py` | the positive read, so the fault test is not the only one |
| `test_should_settle_the_plan_row_when_a_split_decision_is_recorded` | `test_obligations.py` | the design names this settle path; the spec's map does not |
| `test_should_open_no_plan_row_when_no_po_session_started` | `test_obligations.py` | the boundary, so a missing registry never opens a row without an opening time |

## Proof each check can go red

- **Claimed deadline.** `test_should_mark_the_claimed_row_overdue_when_todo_cli_1_waited_claim_wait_min_after_20_27_00`
  fails today: `_deadline_of` answers `None` for `CLAIMED` (`obligations.py:357-358`) and `_overdue`
  then needs `refusals >= 3` (:484); with no refusal count the row is not overdue and the test gets `[]`.
- **Park.** `test_should_park_todo_cli_3_naming_todo_cli_2_when_the_lab_dev_is_live` fails today:
  `_dispatch` (`:201-210`) discards the answer and the handler answers `None`, so zero
  `run.state-changed to: parked` records exist and zero DM items.
- **Glob `spec_path`.** `test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3`
  fails today: `read_build_result_usecase.py:469` writes `spec_hint("todo-cli.3")` =
  `.ai-aftifacts/specs/spec-todo-cli/stories/3-*.md`, a glob.
- **Sync answer.** `test_should_name_main_and_staging_heads_when_sync_staging_answers` fails today:
  `:431-433` answers `"main and staging agree at <main>"` and never reads `staging`.
- **Fresh plan tree.** `test_should_refresh_the_plan_tree_when_a_plan_pr_merges` fails today: no command
  is sent from `_after_plan_merge` and `gate/merge` does not exist, so it cannot hold the merged Story.
- **`plan:` row.** `test_should_open_a_plan_row_for_the_po_when_no_plan_exists_and_no_plan_branch_was_pushed`
  fails today: `open_obligations` builds only item, run and building rows, so the answer is `[]`.
  `test_should_settle_…` and `test_should_open_no_plan_row_when_the_plan_is_present` **pass vacuously
  today** (there is never a row); they only bite after the open test is green, which is why the open test
  is first.
- **Registry settle.** `test_should_settle_an_item_when_the_owner_marked_an_outcome_after_the_ack` fails
  today: `_item_settled` reads only records, so the row is still open. The before-ack variant
  **passes today** (the row is open for the same wrong reason); it is the counter-test against a settle
  with no time comparison.
- **Cannot be made red today, on purpose:** `test_should_not_park_when_the_storys_own_dev_is_live` and
  `test_should_not_park_when_the_dispatch_answers_a_done_spec` pass today because nothing parks. They are
  the guards that go red if the implementation parks on any `CF602` or on `dispatched=False`.

## Runner records

Every write below is keyed, so a replayed loop or request writes nothing twice.

| Write | Key |
| --- | --- |
| the park move, `run.state-changed` `to: parked` | `runner:park:<story_id>:<claim record id>` |
| the park's DM `notice` item | `runner:park-item:<story_id>:<claim record id>` |
| the `plan:<repo>` ring item and its `obligation.overdue` `rering` | `runner:obligation:plan:<repo>:<attempt>` (from `request_key`, `health_digest.py`) |
| the `plan:<repo>` health and escalation records | `runner:obligation:plan:<repo>:health` / `:escalation` |
| the claim's own move and cost | `request.request_id`, unchanged |
| the sync answer | `runner:request-done:<submitted id>`, `outside_key sync-staging:<main head>`, unchanged |
| the plan-tree refresh | no record; a command, and a second run merges nothing and pushes nothing |

A second claim request is answered from the first record before `_dispatch` (`_answer_again`,
:116-118), so a replay writes no second park; `_park_refused_claim` also returns unless the run is still
`claimed`.

## Config and schema parity

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/entities/config.py` | **changes**: `claim_wait_min = 10`, `plan_wait_min = 15` |
| `runtime/celestia/shared/config/load_config.py` | **no change** (`TimeoutSettings(**timeouts)` at :242) |
| `designs/01-project-structure/configuration.md` | **no change**: rows at 109 and 110 already name both |
| `designs/06-data-modeling/factory-config.schema.json` | **no change**: both keys at :176 and :181 |
| `runtime/celestia/shared/config/schemas/factory-config.schema.json` | **no change**: byte-identical to the design at `c3955cc1`; `test_schemas.py:27` keeps them so |
| `runtime/config/factory.toml` | **no change**: it holds no `[timeouts]` table, so every install takes the defaults |
| `shared/domain/entities/test_config.py` | **changes**: `_obligation_waits` names both |

No other config key. `dispatch_refusal_loops` is **not** removed from `TimeoutSettings` or the schema
(Q1): `load_config` would raise `TypeError` on a `factory.toml` that still sets it, and the parity test
pins the schema copy.

## Test plan

| AC | Level | Command |
| --- | --- | --- |
| 1 | unit (rules) + unit (sweep) + unit (config) | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/domain/rules/test_obligations.py runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py runtime/celestia/shared/config/test_load_config.py runtime/celestia/shared/domain/entities/test_config.py -q` |
| 2 | unit (story, delivery handler, entity) | `… pytest runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py runtime/celestia/modules/delivery/commands/handlers/test_dispatch_story_handler.py runtime/celestia/modules/delivery/usecases/test_dispatch_story_usecase.py runtime/celestia/shared/domain/entities/test_run.py -q` |
| 3 | unit (delivery) + unit (rules) | `… pytest runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py runtime/celestia/shared/domain/rules/test_story_spec.py -q` |
| 4a | unit (delivery, fake git) | `… pytest runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py -q` |
| 4b | integration (real git, real `SyncStagingHandler` on the bus) | same file |
| 5 | unit (rules) + unit (sweep, fake git) | `… pytest runtime/celestia/shared/domain/rules/test_obligations.py runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py -q` |
| 6 | unit (rules) | `… pytest runtime/celestia/shared/domain/rules/test_obligations.py -q` |
| all | four gates (AGENTS.md 9) | `ruff format --check`; `ruff check`; `pytest`; `node --test "installer/**/test_*.mjs"` |
| UAT | live court on `factory-lab` | `tests/uat/testcases/TC-9.21-01-a-claim-ends-in-a-dispatch-or-a-visible-refusal.md` |

For 4b, wire the real handler the way `test_should_write_the_setup_done_when_the_delivery_manager_requests_sync_staging`
does (`test_execute_request_usecase.py:6753-6765`) and assert the Story the PR added is readable from
`gate/merge` after the merge.

## Contract check

- **No routing (AD-26).** The park records a fact AD-6 already gives the runner; the DM decides the next
  step. The `plan:` ring is a reminder; the PO decides. The plan-tree refresh is runner maintenance, not
  a handoff.
- **No new record kind.** The park writes `run.state-changed` and `inbox.item`; the plan row writes
  `obligation.overdue` and `inbox.item`. All four are in the catalog.
- **No new error code.** `DispatchHeld` subclasses `FactoryError` with `CF602`.
- **No new config key** beyond the two the design already names.
- **No new RPC method**: `agent.run.set` keeps its inputs and its answer.
- **No cross-module internals (D18).** `obligations.py` and `story_spec.py` stay pure; `git` and the
  registry are read in the use cases. `story` reads the dispatch answer duck-typed, as
  `reconcile_runs_usecase.py:113` already does, so no `delivery` presenter import is added. The refresh
  is a `delivery` command on the bus.

## Risks

- **Intent gap Q1: the `dispatch_refusal_loops` orphan.** After AC 1 nothing reads the setting;
  `configuration.md:102` and `factory-config.schema.json:141` still document it.
- **Irreversibles:** none. No migration, no schema or record change, no deploy trigger. The behaviour
  change (a refused claim parks instead of waiting) is reverted by reverting the code. The UAT lowers
  `[timeouts]` in the scratch repo and must restore it and stop the VM.
- **Footprint:** 15 product files (1 deleted: `shared/common/utils/dispatch_refusals.py`); the other 14
  are `config.py`, `obligation.py`, `obligations.py`, `story_spec.py`, `run.py`,
  `dispatch_story_usecase.py`, `dispatch_presenter.py`, `dispatch_story_handler.py`,
  `execute_request_usecase.py`, `read_build_result_usecase.py`, `set_run_state_usecase.py`,
  `sweep_obligations_usecase.py`, `obligation_logs.py`, `runner_app.py`. 12 test files change and
  `test_dispatch_refusals.py` is deleted. No design and no schema file.
- **Merge-time sync cost:** one fetch plus a no-op merge per Plan merge, on the DM's request thread. A
  Plan merge is rare; the alternative (a new command) needs a design row.
- **`ls_tree` per loop:** one full `git ls-tree -r` of `origin/staging` per 60 s loop for the plan
  presence. Accepted; `file_at` cannot tell a fault from absence.
- **Plan row after a PO restart:** the row re-opens at the new `session.started`; a ring already at
  attempt 2 continues from 2. Accepted by settled decision 1.
- **Item settle breadth:** an outcome for another item after the ack settles this item, as
  `obligations.md:43-44` says ("the owner's registry outcome mark after the ack").

## Open questions

**Q1. May this Story delete the `dispatch_refusal_loops` row, or keep an orphan setting?**
The time deadline replaces the count (A4), so nothing reads it.

- (a) **Keep the field and the schema key; delete only the code.** One comment in `config.py` says why.
  No design edit, no `test_schemas` risk, and a `factory.toml` that still sets the key keeps loading.
  The stale row is reported for the next design pass.
- (b) Remove the key from `TimeoutSettings`, the schema (both copies) and `configuration.md:102` /
  `obligations.md:96` in this Story. Needs a design edit and a correct-course approval.
- (c) Leave the code wiring in place and keep counting. Contradicts A4 and keeps a mutable global.

**Recommendation: (a).** It meets the AC, keeps the contract stable, and the removal is one correct-course
line, not a build decision.

**Q2. Which start time opens the `plan:` row?**
The design says "the PO's newest `session.started` (the Factory start as the records show it)".

- (a) **The `agents/po/sessions.jsonl` records** — the design's words; survives the PO being down or
  restarted, at the cost of one extra log read per loop.
- (b) The registry entry's `started_at` — no extra read; the row disappears while the PO has no registry
  entry, which is silence exactly when the PO is down.

**Recommendation: (a).**

**Q3. How does the plan tree get fresh after a Plan merge?**
- (a) **Reuse `SyncStagingCommand`** in `_after_plan_merge` — already imported, already owned by
  `delivery`, resets `gate/merge` as its documented first step, no design row, no new cross-module edge.
  Cost: a fetch and a no-op merge on the merge thread.
- (b) A new `RefreshPlanTreeCommand` in `publishing` — smaller operation, but `modules.md` gains a row
  (a design edit) and `delivery` sends a `publishing` command.

**Recommendation: (a).**

**Q4. Should `P_BUILD_RESULT.schema.json:25-28` gain "a real path, never a glob"?**
The field has no description today; the fix is code-side, so nothing fails without it.

- (a) **Report it for the epic-close correct-course** and change no design file now.
- (b) Edit the schema in this Story — needs the same edit mirrored in the generated record docs.

**Recommendation: (a).**

## Deferred items this Story unlocks

- `deferred-work.md` (spec-4-2): "A claim reads the plan from `gate/merge`, which only the board-sync and
  the `main`→`staging` timers refresh, so a fresh gate with no `merge/` worktree answers `CF411` until
  the first sync." AC 4's refresh closes the *after a Plan merge* half. The fresh-gate half stays open
  (report the partial close; do not delete the entry).
- Nothing else in `deferred-work.md` names a claim, plan or obligation item this Story closes.
  `deferred-work.md` holds no 9.21 entry, and the spec's `deferred: []` stays empty.
