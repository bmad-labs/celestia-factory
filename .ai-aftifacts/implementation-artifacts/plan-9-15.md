# Plan 9.15 — Every handoff has an owner the runner checks

Story: `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md` (status `ready-for-dev`).
Baseline `8f6a00d2`; branch `feat/epic-9-reliability` (head `01d4dc64` when this plan was written).
Plan only: no product code, no commit, no edit to intent, PRD, spine or `designs/`.

Requirements FR-8 (Lab loops), FR-12 (an approved PR merges), FR-27 (Delivery Manager health check).
Spine AD-6 run result (`ARCHITECTURE-SPINE.md:236`, already amended with the R21 clause), AD-11
(`:328`), AD-23 Setup row (`:571`), AD-26 (`:610-618`, "a PR assignment … not routing" at `:615`).
Designs `README.md:169` (`claimed → building`, writer "Dev Agent, runner"), `01-project-structure/modules.md:182`
(the announce row), `09-story-pipeline/obligations.md:20-22` (9.20's rows). Epics `epics.md:2549-2564`.
Evidence `tests/uat/run/2026-12-06-03` (R21, R8). Decisions: RD-10 replaced, RD-14/RD-15 not this Story.

## 1. Contract check

| Check | Answer |
| --- | --- |
| Who may write `claimed → building`? | The canon row `designs/README.md:169` names **Dev Agent and runner**, and AD-6 `:236` says the runner writes the move for a fix-loop head. `RUN_STATE_MOVES` (`run.py:23`) allows only `"dev"` today, so the table is the code that disagrees. |
| New record kind? | **No.** The move is `run.state-changed` (`P_RUN_STATE.schema.json` requires `story_id`, `from`, `to`; `sha`, `lab_id`, `lab_loop`, `review_cycle` optional). The announce loop writes no record. |
| New schema field or migration? | **No.** |
| New design edit? | **No edit made.** §7.1 is a spec correction; §7.2-§7.4 are three design gaps. |
| New API method? | `GitHubApi.assign(number, login)`. The protocol and its `gh` implementation fill a gap the design has not written yet (§7.2). |
| Routing? | None. AD-26 `:615` names "a PR assignment" as a fact, not routing. The announce loop rings no Agent. |
| Does 9.20's building row change? | **No.** `obligations.py:394-448` opens the row on `branch.pushed` and settles it on `run.build-result` at that sha (`obligations.md:21`). The runner's move is a fact inside that row. |
| Obligation, sweep or digest work? | **None.** The three waits and the ledger belong to 9.20. |

## 2. Order and the first failing test

Order: **T1 AC1 read** → **T2 AC1 move** → **T3 AC2 rule** → **T4 `assign`** → **T5 AC2 loop** → **T6 close**.
T1 first: it holds the Story's first red test, from the run. T2 after T1: the move must not be the only
reason the read passes, so the widening is proved on its own. T4 before T5: the loop calls `assign`.

**First red test, from run `2026-12-06-03`:**
`test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a`
in `runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py`.

Run facts (`tests/uat/run/2026-12-06-03/evidence/final/runs/todo-cli.1.state.jsonl`):
`:18` the DM redispatch `reviewing → claimed` at 03:26:28 with `sha: 9ce1277…`; the Dev pushed
`2fde47a…` at 03:27:41 and wrote no `building` move; `:19` the move arrived only at 03:51:54, after the
operator nudge (`log.md` 03:51:19). Cost 24 minutes.

Arrange: run log = the `:18` claim record + one `branch.pushed` (`story_id: todo-cli.1`, `sha: 2fde47a…`,
time 03:27:41); registry holds a live `lab-1-dev` for `todo-cli.1`; the worktree commit `2fde47a…` holds a
spec with `status: 'in-review'`; the PR is open at `2fde47a…`. Act: `target.execute_loop()`.
Assert: one `run.build-result` with `head == 2fde47a…` and `baseline_revision == 9ce1277…`, and one DM
inbox item. Today `read_build_result_usecase.py:195` answers no: state is `claimed`, so no result and no
ring.

## 3. Tasks

### T1 — AC 1: read a `claimed` run whose live Dev pushed a new head

**Files:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py` (+ its test).

**Change**
1. `_pass` (`:185-200`): `live` is computed at `:191`. The state test at `:195` becomes
   `run.state is RunState.BUILDING or (run.state is RunState.CLAIMED and live)`; every other state keeps
   `self._forget_story(run.story_id)`.
2. `_read` (`:206-218`): same widening, so the `Stop` hook (`:140-163`) reads it too. Add
   `live: bool = False`; `execute` passes `live=True` (the caller is that Dev's turn ending) and
   `execute_loop` passes the value `_pass` computed. A `claimed` run with no live Dev answers `None`,
   because `ReconcileRunsUseCase` re-dispatches it.
3. The head of a `claimed` run comes from the records, not from `git`: `_claimed_head(records, pushes,
   story_id)` answers the `sha` of the newest `branch.pushed` for that Story whose `time` is after the
   newest `run.state-changed` `to: claimed`. No such push → `None` → `_forget_story` and return.
   `_head(run)` (`:202-204`) stays for a `building` run. Reason: the AC is about a **pushed** head, and
   `git` HEAD can name a commit the Dev never pushed, which would then wait on `build_pr_wait_min` for a
   PR that cannot exist.
   The claim-time guard matters: at 03:26:28 the newest push for `todo-cli.1` was still `3f5ea07…` from the
   attempt before. Without it the runner would move the run for a stale head.
4. Read `pushes.jsonl` once per pass: `record_source("pushes")` (`record_catalog.py:156-160`). `execute`
   reads it for its one Story; `execute_loop` reads it once and hands it to `_pass`. A read fault logs and
   answers `()`; the `building` path is unchanged.
5. The lost-stop retry at `:192` uses the same head, so a claimed run whose result is recorded is still
   stopped.

**Tests (first red, then green)**
- `test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a`
- `test_should_ring_the_dm_when_a_claimed_runs_head_is_read`
- `test_should_write_nothing_when_a_claimed_run_has_no_live_dev`
- `test_should_write_nothing_when_the_claimed_head_already_has_a_result` — the fixture keeps the run in
  `claimed` **after** a result at the same head (the move append failed). That is the one shape where
  `has_result` (`:226`, `build_result.py:53-68`) carries the load: the claim is before the result, so the
  result counts and nothing is written.
- `test_should_read_the_baseline_of_the_newest_claim_when_the_story_was_redispatched` — asserts the
  written record's `baseline_revision` is the second claim's sha (`9ce1277…`, not the first `0496f85…`).
  The rule half is already proved by `shared/domain/rules/test_build_result.py:235`
  (`test_should_answer_the_next_claim_when_a_story_is_claimed_twice`); `baseline_revision`
  (`build_result.py:39-50`) reads the last claim, so it does **not** change.
- `test_should_write_nothing_when_the_newest_push_is_not_after_the_claim` (added; the 03:26 stale
  `3f5ea07…` push, no move and no result).

**Fakes:** `WindowRecords` (`test_read_build_result_usecase.py:131-143`) stubs `log_paths` to its run
logs, so it needs a separate `pushes` store that `records("pushes.jsonl")` answers.

**Proof each check can fail**
- Revert `:195`/`:217` to `is not RunState.BUILDING` → the first test writes no result (the run's defect).
- Drop the `live` half of the state test → the "no live Dev" test writes a result for a dead Dev.
- Drop the claim-time guard → the stale-push test moves and reads `3f5ea07…`.
- Keep `git` HEAD for a claimed run → the first test reads a head the push record does not name.
- Delete the `has_result` early return at `:226` → the "already has a result" test writes a second record
  or rings twice.

### T2 — AC 1: the runner writes the `building` move for that head

**Files:** `runtime/celestia/shared/domain/entities/run.py:19-47,110-124`;
`runtime/celestia/shared/domain/entities/test_run.py:28-98`;
`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py` (+ its test).

**Change**
1. `RUN_STATE_MOVES` values become writer **sets**: `dict[tuple[RunState | None, RunState], frozenset[str]]`,
   with `(RunState.CLAIMED, RunState.BUILDING): frozenset({"dev", RUNNER})`. `move` (`:110-124`):
   `writers is None → CF302`; `str(role) not in writers → CF303`. No other code reads the values (grep:
   `run.py:112`, `test_run.py:66` only).
2. `test_run.py`: `CANON_MOVES` rows carry the writer tuple, the canon equality builds
   `{(before, to): frozenset(writers)}`, and the comment at `:92` names both writers for `building`.
3. `_pass`, once `live` is known: when `run.state is CLAIMED and live` and `_claimed_head(...)` is not
   `None`, write the move **before** the read. `_write_building(run, head, claim)`:
   `moved = run.move(RunState.BUILDING, RUNNER, lab_id=run.lab_id)` (the canon table decides; a
   `RunMoveRefused` is logged and the read continues), then
   `Record.create(RUNNER, "run.state-changed", f"runner:building:{run.story_id}:{head}:{claim.id}", fields, now)`
   with `story_id`, `from: "claimed"`, `to: "building"`, `lab_id`, `sha: head`, `lab_loop`, `review_cycle`
   — the shape `SetRunStateUseCase._fields` writes (`set_run_state_usecase.py:430-455`). Then re-read the
   log and continue; a failed append logs and the read still runs, because a missing move must not hide a
   result.
4. Key `runner:building:<story_id>:<head>:<claim id>` makes a replayed loop write once: `append` answers
   the first record when the content matches, and the second pass sees state `BUILDING`. The claim id, not
   the counters, separates two attempts at one head (`parked → claimed` and `merging → claimed` raise no
   counter).
5. The `Stop` hook does not write the move. It fires inside the 2 s budget (`hooks.md:14`), and the loop
   owns the record. A hook-only read leaves the run `claimed` with a result; the next loop writes the move
   and the Validator's `building → validating` edge stays legal.

**Tests**
- `test_should_write_the_building_move_keyed_on_the_head_when_a_live_dev_pushed_from_claimed` — the
  record's `agent`, `from`, `to`, `sha`, `lab_id` and `request_id`, and that it comes **before** the result.
- `test_should_write_one_building_move_when_the_loop_runs_again`
- `test_should_not_write_a_building_move_when_the_run_is_already_building`
- `test_should_keep_the_read_when_the_building_move_cannot_write` (append raises; the result is still
  written)
- `shared/domain/entities/test_run.py::test_should_allow_the_runner_to_move_a_claimed_run_to_building`
- `shared/domain/entities/test_run.py::test_should_refuse_a_delivery_manager_move_to_building` (the
  existing `:94` case stays `NOT_OWNER`)

**Proof:** remove `RUNNER` from the set → `CF303` at `run.py:116` (the new move test). Write the move after
the read → the order assertion fails. Drop `sha: head` → `Run.sha` keeps the claim and the record names no
head. Drop `lab_id` → the record holds no Lab for the Validator. Remove the key's head → a new push
collides with the first move (`CF104` logged, no second move for a genuinely new head).

### T3 — AC 2: the `validation_passed` rule

**Files:** `runtime/celestia/shared/domain/rules/validation_passed.py` (new) + `test_validation_passed.py`
(new).

**Change:** one pure rule, exactly
`def validation_passed(run: Run, holdouts: Sequence[Record], validator: Session | None) -> bool`:

1. `run.state is RunState.VALIDATING` and `run.validated_sha` is not `None` (`run.py:93-97` keeps only the
   sha a `validating` move itself recorded).
2. `results = holdout_results(holdouts, sha)` — the keyed reader from `review_packet.py:166-187`, so a
   Scenario and a criterion that share an id stay apart. Empty → `False`.
3. Every `outcome.result == PASS` (`"pass"`; the schema allows only `pass`/`fail`,
   `P_HOLDOUT_RESULT.schema.json`).
4. `validator is not None and validator.status is SessionStatus.IDLE` (`session_status.py:4-12`).

Imports: standard library and `shared/domain/` only (D18).

**Tests**
- `test_should_pass_when_every_result_at_the_validated_sha_passes_and_the_validator_is_idle`
- `test_should_not_pass_when_one_result_at_the_sha_fails`
- `test_should_not_pass_when_the_validator_is_busy`
- `test_should_not_pass_when_no_result_names_the_validated_sha`
- `test_should_keep_a_scenario_and_a_criterion_with_one_id_apart_when_only_one_fails` (added)

**Proof:** drop the state or sha check → the no-result test passes. Drop the fail check → the fail test
passes. Drop the idle check → the busy test passes. Replace `holdout_results` with a raw `sha` filter →
the id-collision test lets a failing criterion hide behind a passing Scenario.

### T4 — AC 2: `GitHubApi.assign`

**Files:** `runtime/celestia/shared/domain/apis/github_api.py` (beside `comment` at `:46`);
`runtime/celestia/shared/api/impl/github_gh_api.py` (beside `ready_pr` at `:317`);
`runtime/celestia/shared/api/impl/test_github_gh_api.py`.

**Change:** `def assign(self, number: int, login: str) -> None` with the docstring
"`gh pr edit <n> --add-assignee <login>`: adding the same assignee twice is harmless". Implementation:
`self._call(["pr", "edit", str(number), "--add-assignee", login], None, write=True)` — the same write path
`comment` (`:141-144`) and `ready_pr` use.

**Test:** `test_should_call_gh_pr_edit_add_assignee_when_assign_is_called`; asserts
`mock_run.argvs[0] == ["gh", "pr", "edit", "42", "--add-assignee", "tannt", "--repo", "acme/shop"]`.
**Proof:** a wrong subcommand or flag fails the argv; `write=False` shows in the fake's options.

### T5 — AC 2: `AnnounceSetupReadyUseCase` in the delivery loop

**Files:** `runtime/celestia/modules/delivery/usecases/announce_setup_ready_usecase.py` (new) + its test;
`delivery_controller.py:53`; `delivery_module.py:19-31`; `apps/runner_app.py:786-803`;
`modules/delivery/test_delivery_module.py:43-81`; `modules/delivery/test_delivery_controller.py:96`.

**Change**
1. `execute_loop() -> None` (gap §7.3). Constructor: `records`, `registry`, `plan`, `config`, `github`.
2. Read the registry once; a fault logs and the pass returns (`read_build_result_usecase.py:582-588` is
   the pattern). Read the plan once: `units, stories = self._plan.index()`, map `story.id -> story.kind`
   (`announce_release_usecase.py:65-72`); a plan that does not read logs and returns, so no GitHub write
   follows a fact nobody read.
3. For each `self._records.log_paths(RUN_STATES)` (`RUN_STATES = "runs/*/state.jsonl"`, as `:177`):
   `run = Run.from_records(...)`; skip unless the Story is `kind: setup`; find
   `validator = next((s for s in sessions if s.agent_id == f"{run.lab_id}-validator"), None)`; skip unless
   `validation_passed(run, holdouts, validator)` with
   `holdouts = self._records.records(record_source("holdouts", story_id=run.story_id))`.
4. Find the PR: the newest `branch.pushed` for the Story whose `sha == run.validated_sha` names `branch`;
   `number = self._github.find_pr(branch)` (`github_api.py:36`). No push record or no PR → log and skip
   (the next loop retries). Then `read_pr(number)`: require `state == "OPEN"` and
   `head_sha == run.validated_sha`, else log and skip — a newer push needs its own validation, and the
   comment must not call an unvalidated head ready.
   **This replaces the spec's `pull_for_commit(sha)`: see §7.1 and Open Question 1.**
5. `key = f"setup-ready:{run.story_id}:{run.validated_sha}"` (full sha; the UAT greps
   `key=setup-ready:$SETUP_STORY:$SETUP_SHA`, `TC-9.15-01:101,108`).
   `find_comment(number, key, review_thread=False)` present → skip. Else, in this order:
   `self._github.assign(number, self._config.load().factory.user_github_login)`
   (`config.py:56`), then
   `self._github.comment(number, f"Validated at {sha[:12]} by the App Validator. Ready for you to merge into main.\n\n{agent_marker(RUNNER, key)}")`
   (`github_writes.py:60-62`). Assign first: a failed assign logs and returns before the comment, so the
   next loop retries both. Each Story sits in its own `except (FactoryError, OSError)` so one network
   fault never stops the pass.
6. Controller `setup_ready()` beside `build_result` (`:53-55`); module entry
   `"delivery.setup-ready": controller.setup_ready` directly after `"delivery.build-result"`; the
   composition root passes the use case as the controller's seventh argument.

**Tests**
- `test_should_assign_the_user_and_comment_once_when_setup_readme_passed_at_42452415` — run: `validating`
  at `42452415…`, one passing holdout at that sha, validator idle, `pushes.jsonl` record names
  `setup/add-readme`, `find_pr` answers 80, `read_pr` answers open at `42452415…`. Assert one `assign`
  with `user_github_login`, one `comment` whose body names `4245241` and carries the marker, and no second
  call on a second `execute_loop()`.
- `test_should_do_nothing_when_the_story_is_not_setup`
- `test_should_post_no_second_comment_when_the_marker_is_on_the_pr`
- `test_should_do_nothing_when_the_pr_head_moved_after_the_validated_sha` (added)
- `test_should_assign_before_the_comment_when_the_pr_is_ready` (added; the fake records call order)
- `test_should_skip_the_story_when_the_lab_holds_no_validator` (added)
- `test_delivery_module.py::test_should_hold_the_refresh_first_on_the_loop_when_the_module_is_read` gains
  the new entry; `test_delivery_controller.py` gains a `StubSetupReady`.

**Proof:** drop the setup-kind check → the non-setup test writes. Drop the `find_comment` lookup → two
comments on the second loop. Drop the head check → the moved-head test comments on a stale validation.
Drop the marker → the UAT grep finds no `key=setup-ready:`. Reverse assign and comment → the order test
fails. Drop the plan read → a plan fault still writes to GitHub.

### T6 — Close

- Four gates in order (AGENTS 9): `ruff format --check`, `ruff check`, `pytest`, `node --test "installer/**/test_*.mjs"`.
- UAT `TC-9.15-01` on `factory-lab`: `tart-box start`, run both scenarios, copy `$RUN_DIR` out, `tart-box
  stop`, then write PASS/FAIL/BLOCKED and the run folder into `spec-9-15` `## Verification` and the row at
  `tests/uat/test-plan.md:643`. Two harness facts apply: settle scenario 1 from the Dev's transcript, not a
  pane capture, and read the `2026-12-06-03` reset recipe (`summary.md` "Start state").
- Record the §7 design gaps in the spec's `## Verification`. Do not edit `designs/`.

## 4. AC → test map (spec names verbatim; "added" is new)

| AC | File | Test |
| --- | --- | --- |
| 1 | `delivery/usecases/test_read_build_result_usecase.py` | `test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a`; `test_should_ring_the_dm_when_a_claimed_runs_head_is_read`; `test_should_write_nothing_when_a_claimed_run_has_no_live_dev`; `test_should_write_nothing_when_the_claimed_head_already_has_a_result`; `test_should_read_the_baseline_of_the_newest_claim_when_the_story_was_redispatched` |
| 1 | `delivery/usecases/test_read_build_result_usecase.py` | added: `test_should_write_nothing_when_the_newest_push_is_not_after_the_claim`; `test_should_write_the_building_move_keyed_on_the_head_when_a_live_dev_pushed_from_claimed`; `test_should_write_one_building_move_when_the_loop_runs_again`; `test_should_not_write_a_building_move_when_the_run_is_already_building`; `test_should_keep_the_read_when_the_building_move_cannot_write` |
| 1 | `shared/domain/entities/test_run.py` | added: `test_should_allow_the_runner_to_move_a_claimed_run_to_building`; existing `test_should_refuse_…_another_writer_owns_it` (`:94`) keeps the DM refusal |
| 2 | `shared/domain/rules/test_validation_passed.py` | `test_should_pass_when_every_result_at_the_validated_sha_passes_and_the_validator_is_idle`; `test_should_not_pass_when_one_result_at_the_sha_fails`; `test_should_not_pass_when_the_validator_is_busy`; `test_should_not_pass_when_no_result_names_the_validated_sha` |
| 2 | `delivery/usecases/test_announce_setup_ready_usecase.py` | `test_should_assign_the_user_and_comment_once_when_setup_readme_passed_at_42452415`; `test_should_do_nothing_when_the_story_is_not_setup`; `test_should_post_no_second_comment_when_the_marker_is_on_the_pr` |
| 2 | `shared/api/impl/test_github_gh_api.py` | `test_should_call_gh_pr_edit_add_assignee_when_assign_is_called` |

Every body uses `# Arrange` / `# Act` / `# Assert`, names the system under test `target`, names mocks
`mock_<name>`, and fakes each `shared/domain/apis/` call.

## 5. What is deliberately not changed

- `baseline_revision` (`build_result.py:39-50`) stays. It reads the last claim; the new record adds no
  claim, and the result's `baseline_revision` still names the re-dispatch's sha.
- The `Stop` hook writes no move (T2.5).
- No review request and no Review Lead ring: RD-10 was replaced; the DM decides after a pass and 9.20's
  `validating` obligation rings it again (`obligations.md:22`).
- No health check, digest row, obligation key or wait value. All three waits stay 9.20's.
- No new record kind, schema field or migration; no design, intent, PRD or spine edit.
- `may_assign_user` (`github_writes.py:125-127`) gates *Agents*; the runner's own write is not routed
  through it (AD-26 `:615`).

## 6. Deferred work

- No entry in `deferred-work.md` names R21, R8, the fix-loop head or a setup-ready announce (grep
  2026-12-07). 9.15 closes no deferred entry.
- The 9.20 deferral "a `branch.pushed` append that fails after a successful push leaves no record"
  (`spec-9-20`, last entries) now also hides the `building` move and the setup announce. Still open; this
  Story does not close it (§7.5).
- "The sync does not write a setup Story's `done`" (`deferred-work.md:79-81`) is stale and was built by
  Story 5.x and 9.16; not this Story.

## 7. Risks and open questions

1. **Spec correction, AC 2 PR lookup (contract mismatch).** The spec says "Find the PR with
   `pull_for_commit(sha)`" (spec:117), but `pull_for_commit` (`github_gh_api.py:348-365`) answers only a
   PR **merged into `staging`** (`_merged_into_staging:766-782`). A Setup PR is open into `main`, so it
   answers `None` and AC 2 can never fire. T5 uses `find_pr(branch)` from the `branch.pushed` record at
   `validated_sha`; the UAT already finds the PR that way (`TC-9.15-01:98-99`). **Recommendation:** one
   clause in spec:117. Needs the User's word, because a `ready-for-dev` spec is not the agent's to edit.
2. **Design gap, the new outside write.** `designs/04-egress-api/github.md:28-53` has no
   `gh pr edit --add-assignee` row, and `01-project-structure/shared-domain.md:132` lists no `assign` on
   `GitHubApi`. The doc says every command is checked against the installed `gh`. **Recommendation:**
   `bmad-correct-course`, tier: detail. No edit under this boundary.
3. **Design gap, the return type.** `modules.md:182` says `AnnounceSetupReadyUseCase` returns
   `ClockResponse`, a `modules/clocks` model; no other module imports it (grep). Modules may not import
   each other's models, and `timer_entries` takes `Callable[[], None]` (`delivery_module.py:19`). T5
   returns `None`, like `AnnounceReleaseUseCase.execute_loop` (`announce_release_usecase.py:56`).
   Same correct-course item.
4. **Design gap, wording (minor).** `modules.md:169` names the runner's writes `grading, merging, merged`
   and `:181` does not name the `claimed` + live read. `README.md:169` and the spine `:236` carry the
   contract, so the code may follow them. Same correct-course item.
5. **The push record is now load-bearing for both ACs.** A lost `branch.pushed` (the 9.20 deferral) hides
   the move, the result and the announce. **Recommendation:** accept it here and keep the proposed
   `push-record-lost` health check as 9.20's follow-up.
6. **A setup run parked before the next tick.** `validation_passed` needs `VALIDATING`; if the DM parks
   the run first, the announce is skipped. The loop ticks every 60 s and the DM's park follows a wake and
   a turn, so the window is wide. **Recommendation:** keep the spec's rule; a parked setup run has the
   DM's own Escalation naming the PR (#83 in the run), so the User is not left without a word.
7. **`gh` cost.** Per validated setup run the loop spends 1 `find_comment`, 1 `find_pr` and 1 `read_pr`
   per tick until the DM moves the run. `github.md:24` allows one write per second, and the pass writes at
   most once per PR. Acceptable.
8. **The writer-set type change** touches `run.py` (one table), `run.move` and `test_run.py` (two tests).
   No other code reads the values.

## 8. Verification

- Four gates pass, in the AGENTS 9 order.
- UAT `TC-9.15-01` PASS/BLOCKED on `factory-lab`, with button-down evidence in
  `tests/uat/run/<date>-<nn>/evidence/` and the result in the spec `## Verification`.
- `git diff --name-only` touches no file under `.ai-aftifacts/planning-artifacts/` and no `designs/` file.
