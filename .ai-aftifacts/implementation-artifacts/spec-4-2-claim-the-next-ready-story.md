---
title: 'Story 4.2: Claim the next ready Story'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '8335883ae6a30d854e44924e276a7307b3a9a355'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
  - '.ai-aftifacts/planning-artifacts/epics.md'
deferred:
  - summary: >-
      A claim writes no `DispatchStoryCommand`: no worktree or Dev Agent session follows `claimed`.
    evidence: >-
      Story 4.3 owns it (`epics.md:1273-1275`, `modules.md:156`). Blocker: Story 4.3, which builds the
      dispatch; nothing in this Story may start a session. Severity: medium.
  - summary: >-
      A run-state move records no cost: `RecordRunCostCommand` (`modules.md:283`) has no class, handler or
      record kind.
    evidence: >-
      `metering` holds use cases only; Epic 7 reads cost per Story (`epics.md:1795`). Blocker: Epic 7, which
      owns the cost record and the metering handler. Severity: low.
  - summary: >-
      `to: reviewing` answers `CF611` until Epic 5, because its `CF304` guard is unbuilt.
    evidence: >-
      `agent.run.set.md:51`; the CI half is Story 5.1 and the Validator half Story 4.7 (`error-codes.md:39`).
      Blocker: Story 5.1 and Story 4.7, which supply the two halves of `CF304`. Severity: medium.
  - summary: >-
      A claim's `sha` is the gate's `origin/staging` at claim time, not the commit the worktree starts from.
    evidence: >-
      `run.state-changed.md:31` and Gap G22; the worktree is Story 4.3's (`epics.md:1275`), which must dispatch
      from the recorded `sha`. Blocker: Story 4.3, which creates the worktree. Severity: medium.
  - summary: >-
      `agent.run.set`'s published error table lists the `CF413` checks last, not in the criterion's order.
    evidence: >-
      `03-ingress-api/rpc/agent.run.set.md:44-58` contradicts `epics.md:1256`; the code follows the criterion.
      A `bmad-correct-course` clause must reorder that table. Blocker: the design package. Severity: low.
  - summary: >-
      `agent.run.set`'s published error table lacks `CF610` (the plan is invalid) and `CF604` (the gate clone
      has no `origin/staging`).
    evidence: >-
      `agent.run.set.md:44-58` lists neither; `yaml_plan_repository.py` answers `CF610` and `_staging_sha`
      answers `CF604`. The code fails closed, so nothing is read from a plan it cannot parse. Blocker: the
      design package; a `bmad-correct-course` clause must add both rows. Severity: medium.
  - summary: >-
      A claim reads the plan from `gate/merge`, which only the board-sync and `main`→`staging` timers refresh,
      so a fresh gate with no `merge/` worktree answers `CF411` until the first sync.
    evidence: >-
      `SyncBoardHandler` resets `gate/merge` on its own loop and the claim only reads it; a refresh before the
      plan read would add a fetch and a worktree reset to every claim. Blocker: the timer path owns that
      design choice. Severity: medium.
  - summary: >-
      Nothing creates the Status options on a new Project board, so `celestia board status` answers `CF101`
      until the User's board holds the run-state columns.
    evidence: >-
      `06-data-modeling/board.jsonc:7` treats `status_options` as a lookup, and `SyncBoardHandler` creates the
      Epic and Order fields only. Blocker: the board sync (Story 3.6 follow-up) or the DM skill; a design
      change, since one of them must create the options. Severity: medium.
  - summary: >-
      A snapshot file that exists but holds no JSON object (`budget.json` with `null`, `[]`, a number, or a body
      that is not JSON) is refused as `CF408`; the design names no code for an unreadable snapshot.
    evidence: >-
      `01-project-structure/error-codes.md` has no code for a corrupt snapshot, and refusing the claim is the
      only safe answer (`Budget.from_document` answers None for any other shape, and
      `JsonSnapshotRepository.read` raises for a body that is not an object). Blocker: the design package;
      a `bmad-correct-course` clause must name the code this path answers. Severity: low.
  - summary: >-
      `agent.board.status` can answer `CF410` while a restart or a stop runs, and its published error table has
      no `CF410`.
    evidence: >-
      `03-ingress-api/rpc/agent.board.status.md:44-54` lists `CF207`, `CF101`, `CF104`, `CF201`, `CF411`,
      `CF601`, `CF301`, `CF611`. A pause still lets the write run, but a stop or a restart refuses it, which
      round 1 narrowed to that branch. Blocker: the design package; the same `bmad-correct-course` clause that
      fixes `agent.run.set`'s order must add the row. Severity: low.
  - summary: >-
      A `touches` entry is read as a glob whose bare literal path is a folder, and the design states no glob
      dialect: a regex such as `src/.*` matches only dotfiles, and a file-shaped entry also covers a subtree.
    evidence: >-
      Globs are read with `fnmatch`, where `*` never crosses `/`, so `src/.*` names `src/.env` and not
      `src/auth/x.py`. A literal path covers its subtree, so `src/**/test_*.py` and `src/auth/login.py` overlap
      through `src/auth/login.py/test_a.py`. Both readings are the rule's documented dialect, and
      `06-data-modeling/factory-plan.schema.json` states none, so a plan author cannot know them. Blocker: the
      design package; a schema or `designs/README.md` clause must say which dialect a plan author writes. No code
      fix: the rule answers the dialect it documents, and a false "overlap" only keeps two Stories apart.
      Severity: low.
  - summary: >-
      A `control.json` that exists but cannot be read has no code of its own, so the claim and `agent.request`
      both refuse it as `CF410` (paused).
    evidence: >-
      `01-project-structure/error-codes.md` gives `CF410` the meaning "the Factory is paused", and a corrupt
      control file is a different fault that must not let work start. `ControlState.from_document` fails closed
      for both paths; the report-only paths log and count the Factory as running. Blocker: the design package; a
      `bmad-correct-course` clause must name the code a corrupt control file answers. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No Story can start: no `story` module exists, so `agent.run.set` answers `CF611`; no `Run` entity,
`can_claim` or `touches_overlap` exists; the pause gate `CF410` and the claim guard `CF408`/`CF409` have no reader.

**Approach:** Add `agent.run.set` over a `Run` entity holding the canon table, a pure `can_claim` composing
`claim_refusal`, a `touches_overlap` glob rule and a Story status read through `PlanRepository`; add
`agent.board.status` to `delivery` so one Story's board column follows its status.

## Boundaries & Constraints

**Always:** the canon table decides every move and its named writer decides who asks (`designs/README.md:163`;
AD-11, `ARCHITECTURE-SPINE.md:339`); `can_claim` answers in the criterion's order (`epics.md:1256`): plan
membership `CF411`, the four `CF413` checks, `CF410` pause, `CF408` budget, `CF409` plan window; one
`run.state-changed` per accepted move; `shared/domain/` imports the standard library only.

**Never:** do not let a Lab Agent write `claimed`; do not put Story status in `factory-plan.yaml`, and do not read
it from `sprint-status.yaml`; do not dispatch or launch a session (Story 4.3); do not write `reviewing` without
`CF304`; do not add a new error code.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| CLAIM | ready Story, `lab-1`, no run yet | one `run.state-changed` (`from: null`, `to: claimed`, `lab_id`, `sha`, counters 0) | N/A |
| NOT IN PLAN | Story id the plan lacks | nothing written | `CF411` |
| NOT APPROVED | unit with no `approved_by` | nothing written | `CF413`, names `approved_by` |
| DEPENDENCY OPEN | `depends_on` status not `done` | nothing written | `CF413`, names the dependency |
| TOUCHES OVERLAP | a running Story's `touches` overlaps | nothing written | `CF413`, names the Story |
| HELD BY LAB | the live run names `lab-2`, claim names `lab-1` | nothing written | `CF413` |
| PAUSED | `control.json` paused | nothing written | `CF410`, before `CF408`/`CF409` |
| BUDGET 90 | `spent_usd` at 90 % of `budget_usd` | nothing written | `CF408` |
| WINDOW 90 | a plan window at 90 % | nothing written | `CF409` |
| ILLEGAL MOVE | `merged` → `claimed` | nothing written | `CF302` |
| WRONG WRITER | a Dev Agent asks `claimed` | nothing written | `CF303` |
| REPLAY | same `request_id` and fields | the first `record_id`, no second record | N/A |
| REVIEW | `to: reviewing` | nothing written | `CF611` |
| BOARD | `board_status: "In review"` for a cached Story | one `board_set` on the Status field, `request.done` | N/A |
| BOARD COLUMN | a name the Status field lacks | nothing written | `CF101`, naming the board's columns |
| BOARD ITEM | the cache has no item for the Story | nothing written | `CF411`, plus health problem `board:sync` |

</frozen-after-approval>

## Code Map

- `shared/domain/rules/budget_guard.py:18-32` -- `claim_refusal(budget, paused)`; compose it, never rewrite it.
- `shared/domain/entities/budget.py:52,77-80` -- `Budget.from_document`, `spend_share()`.
- `shared/domain/entities/story.py:14-30` -- `Story` has no `status`; add one last, default `None`.
- `shared/files/repositories/yaml_plan_repository.py:40-52,100-116` -- `story()` already raises `CF411`, and
  `_spec_file` finds the spec, so the status is read there; `plan_check.py:18-67` gives `CF610` free.
- `shared/domain/entities/record.py:24-30` -- `Record.create(agent, kind, request_id, fields, now)`;
  `lab_slot.py:70-89` -- how an existing run is read.
- `modules/delivery/usecases/execute_request_usecase.py:80,139-161,616-658` -- `BUILT_ACTIONS`, `execute`,
  `_done`, `_refuse`, `_ring`, `_outcome_of`: the machinery `board-status` reuses.
- `modules/publishing/commands/handlers/sync_board_handler.py:125-138` -- the `board.json` shape the status write
  reads (`status_field_id`, `status_options`, `items`).
- `modules/delivery/delivery_controller.py`, `delivery_module.py`,
  `apps/runner_app.py:544-561,577-597` -- the controller, module and wiring pattern the `story` module copies.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/enums/run_state.py` -- `RunState` StrEnum of the eight states -- the table's keys.
- [x] `shared/domain/entities/run.py` -- `Run` (`from_records`, `move(to, role, lab_id=None)`, `cycles()`), the
      canon `RUN_STATE_MOVES` table and `RunMoveRefused(code)` -- `test_run.py` walks every canon row, both
      refusals and the counters.
- [x] `shared/domain/rules/touches_overlap.py` -- `touches_overlap(a, b)` over path segments, `**` spanning
      segments -- `test_touches_overlap.py`, table fixtures.
- [x] `shared/domain/rules/can_claim.py` -- `can_claim(story, unit, stories, runs, budget, paused, lab_id)` in the
      canon order, composing `claim_refusal` and naming the failed check -- `test_can_claim.py`.
- [x] `shared/domain/entities/story.py` + `shared/files/repositories/yaml_plan_repository.py` --
      `Story.status` from the spec frontmatter `status:` line -- `test_yaml_plan_repository.py`.
- [x] `modules/story/` -- `story_module.py`, `story_controller.py`, `models/requests/set_run_state_request.py`,
      `models/presenters/run_state_presenter.py`, `usecases/set_run_state_usecase.py` -- reads the plan, the
      Story's run, `control.json` and `budget.json`, moves, fills `sha` from the gate, appends once, answers
      `record_id`/`from`/`to` -- `test_set_run_state_usecase.py`, `test_story_controller.py`,
      `test_story_module.py`.
- [x] `modules/delivery/` -- `agent.board.status` into `ExecuteRequestUseCase` as a `board-status` action: one
      `board_set_single_select` on the Status field, then `_done`; an unknown column is `CF101` naming the board's
      columns, a cache with no item is `CF411` with health problem `board:sync` -- the delivery tests.
- [x] `apps/runner_app.py` -- build `SetRunStateUseCase` over `gate/merge` and the `gate` clone's
      `origin/staging`, register `story_module.rpc_methods` -- `test_runner_app.py`.
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` -- remove the two entries this Story closes
      (`:29-30` pause gate, `:47-48` claim guard), add this spec's `deferred:` items.

**Acceptance Criteria:**
- Given a ready Story and a Lab, when the DM runs `celestia run set` with `to: claimed`, then every `can_claim`
  check runs in the canon order and one `run.state-changed` lands in `runs/<story-id>/state.jsonl`
  (`epics.md:1256-1257`).
- Given any `celestia run set`, then a move outside the canon table is `CF302` and a writer that does not own the
  target state is `CF303` (`epics.md:1259-1260`).
- Given a Story whose status changed, when the DM runs `celestia board status`, then that Story's column changes
  on the Progress Board, an unknown column is `CF101` and a missing board item is `CF411` with `board:sync`
  (`epics.md:1262-1263`).

## Implementation Notes

## Spec Change Log

## Review Triage Log

### 2026-11-03 — review round 1 (four reviewers, converged)

- verdicts: 12 findings — blocker 4, major 6, test-that-cannot-fail 2
- findings:
  - `[blocker]` `[patch]` `STATUS_LINE` did not accept BMAD's quoted value, so every `depends_on` read `None`.
    The pattern takes one optional quote pair; four rows pin the quoted, double-quoted and bare forms.
  - `[blocker]` `[patch]` The board status write sent a `PVTSSF_…` id through `--text`. `GitHubApi` now carries
    `board_set_single_select`, the impl sends `--single-select-option-id`, and its test pins the whole argv.
  - `[blocker]` `[patch]` Two wildcard segments were compared with `fnmatchcase` both ways, so `src/*.py` missed
    `src/test_*`. Two wildcard segments now meet when one string satisfies both patterns.
  - `[blocker]` `[patch]` `_segments` dropped `.` segments but kept a directory entry useless. It now drops `.`,
    collapses empty segments and reads a trailing slash as `/**`.
  - `[medium]` `[patch]` `test_run.py` parametrized over `RUN_STATE_MOVES`, so a deleted row removed its own test.
    A hand-copied canon table now sits beside the code and must match it.
  - `[medium]` `[patch]` The replay comparison ignored the caller, so a `dev` replay of the DM's `request_id` got
    the DM's answer. The caller is compared, and another caller answers `CF104`.
  - `[medium]` `[patch]` A `budget.json` that exists but fails the shape check turned `CF408`/`CF409` off. It now
    refuses `CF408` with a message naming the file.
  - `[medium]` `[patch]` `board status` answered `CF502` before checking the column, and `CF502` is not in the
    method's table. The column is checked first, and a cache with no item answers `CF411` plus `board:sync`.
  - `[medium]` `[patch]` A board status write skipped the whole `_check_running` guard. Only the pause branch is
    skipped now, so a stop or a restart still answers `CF410`.
  - `[medium]` `[patch]` A missing `request_id` or `story_id` raised `KeyError` and the server answered `CF999`.
    Both fields now answer `CF101` naming the field.
  - `[medium]` `[patch]` Any move could overwrite `lab_id` and re-home a Story. Only a claim accepts one; another
    move with a different Lab answers `CF101`.
  - `[low]` `[defer]` Four items recorded in `deferred:`: the error table's missing `CF610`/`CF604`, the plan read
    from `gate/merge`, the Status options no path creates, and the code for an unreadable `budget.json`.
- frozen text: the `## I/O & Edge-Case Matrix` row BOARD ITEM and the third acceptance criterion still say
  `CF502`; the code and its tests answer `CF411`, the code the method's own table declares. The human owns those
  lines.

### 2026-11-03 — review round 2

- verdicts: 6 findings — blocker 1, major 5, plus 2 deferred
- findings:
  - `[blocker]` `[patch]` The reported tree read the plan before the column lookup, so a bad column answered
    `CF411` instead of `CF101`. The column check is first, the plan is read once after it, and
    `test_should_refuse_cf101_naming_the_columns_when_the_plan_lacks_the_story` fails if the read moves ahead.
  - `[medium]` `[patch]` A `budget.json` that is not valid JSON raised out of the snapshot read as `CF999`. The
    claim now separates the three cases: no file, an unreadable or shapeless file (`CF408` naming it), and a
    readable one.
  - `[medium]` `[patch]` The budget was read while the `can_claim` arguments were built, so a corrupt file
    answered `CF408` before the readiness checks and before `CF410`. `can_claim` takes a callable and reads it
    after the pause; two order tests pin it.
  - `[medium]` `[patch]` A trailing `#` comment turned a `status:` line into `None`, so every dependency would
    stay `CF413`. The pattern accepts an optional comment after the value.
  - `[medium]` `[patch]` A bare folder entry (`src/auth`) covered no subtree, against the module's own wording.
    A literal prefix of the other glob's segments now overlaps; `src/.*` stays the entries it names, and both
    rows are pinned.
  - `[medium]` `[patch]` `_cached_board` ignored `owner` and `project_number`, so a cache of the previous board
    wrote to its item. `belongs_to_board` refuses it as `CF411` plus `board:sync`.
  - `[medium]` `[patch]` A running Story the plan does not hold contributed no globs, so a plan and a run log
    that disagree could let two Labs write one file. The claim now reads it as touching `**`.
  - `[low]` `[defer]` Two items added to `deferred:`: `agent.board.status` answering `CF410` with no such row in
    its table, and `src/.*` reading as a dotfile pattern where the schema states no glob dialect.

### 2026-11-03 — review round 3

- verdicts: 5 findings — major 5, one deferred
- findings:
  - `[medium]` `[patch]` Every move read the plan, and a running Story the plan does not hold reads as touching
    `**`, so one stale run log blocked every claim and the Story could not be parked. Plan membership is now the
    claim's (`CF411`); another move reads the run log and the canon table only.
  - `[medium]` `[patch]` The pause was read while the `can_claim` arguments were built, so a corrupt
    `control.json` answered `CF999`. The pause is a callable read after the readiness checks, and a file that
    cannot be read refuses as `CF410` naming it.
  - `[medium]` `[patch]` `_budget` caught `ValueError` only, so a `budget.json` that is a directory raised
    `OSError`. Both refuse `CF408` naming the file.
  - `[medium]` `[patch]` The board identity compared owner and number strictly, so a cache that wrote `"3"` and a
    config that held `3` named two boards and every Story got a second card. The compare is text on both sides,
    in `belongs_to_board` and in the sync handler.
  - `[medium]` `[patch]` The folder rule was only proven from one side. The row
    `("src/auth/login.py", "src/auth", True)` is added; the rule already answers it, and a one-sided deletion now
    fails the table.
  - `[low]` `[defer]` A corrupt `control.json` has no code of its own and refuses as `CF410`; recorded for the
    same `bmad-correct-course` clause.

### 2026-11-03 — fail-open review

- verdicts: 2 findings — major 2
- findings:
  - `[major]` `[patch]` `agent.request` read the pause through a lenient `ControlState.from_document`, so a
    `merge` or a `lab-create` landed on a control document the claim path already refused. The fail-closed rule
    now lives in that one reader, and both paths refuse `CF410` naming the file; the report-only paths keep their
    lenient fallback with a warning. A `merge` and a `lab-create` on `[]` and on `{"paused": "true"}` are pinned,
    and an absent file still means running.
  - `[major]` `[patch]` A `budget.json` holding JSON `null` was indistinguishable from an absent file, so both
    guards were skipped. `JsonSnapshotRepository.read` answers None only when no file exists and raises for a body
    that is not an object, so the claim refuses `CF408` naming the file; absent, `null`, `[]` and a directory are
    each tested.

### 2026-11-03 — review round 5

- verdicts: 3 findings — major 1, test gaps 2
- findings:
  - `[medium]` `[patch]` A `control.json` that parsed but was not an object, or whose `paused` was not a boolean,
    read as running, so a claim landed during a pause. The claim fails closed with `CF410` naming the file; five
    shapes are pinned. A `null` body stays indistinguishable from an absent file through the snapshot protocol,
    and treating None as paused would refuse every claim on a fresh repo.
  - `[low]` `[patch]` Only `parked` had a plan-less test, so `MERGED` in `CLEARING_MOVES` was unproven. A plan-less
    `merged` move now reaches `merged`, and dropping `MERGED` fails it.
  - `[low]` `[patch]` Deleting the trailing-slash `/**` append kept every test green. Two `docs/*/` rows pin it,
    and the deletion now fails them.

### 2026-11-03 — review round 4

- verdicts: 5 findings — major 2, test gaps 3
- findings:
  - `[medium]` `[patch]` Every move skipped the plan, so a Story dropped from the plan could still be driven
    `building → validating` with no plan entry, no `approved_by` and no `touches` check. Only `parked` and
    `merged` skip it now; every other move answers `CF411` for an unlisted Story.
  - `[medium]` `[patch]` The folder rule missed a glob whose `**` sits above the folder. The folder is now read
    as `folder/**` against the other glob, so `src/auth` meets `src/**/x.py` and
    `runtime/celestia/modules/story` meets `runtime/**/*.py`. One row flips: `("src/**/test_*.py",
    "src/auth/login.py")` is True, because a bare path is a folder here and `src/auth/login.py/test_a.py`
    matches both.
  - `[low]` `[patch]` Nothing pinned that a clearing move reads no guard: a park now runs under a pause and a
    90 % budget.
  - `[low]` `[patch]` Nothing pinned that a readiness check answers before the pause: a corrupt `control.json`
    behind a missing `approved_by` answers `CF413`.
  - `[low]` `[patch]` A `control.json` of invalid JSON was unpinned; `_paused` already caught both `OSError` and
    `ValueError`, and the test now holds it to `CF410` naming the file.


### 2026-11-03 — review round 2

- The human corrected both frozen lines above to `CF411`; the matrix row, the third acceptance criterion and
  the code now name one code. `CF502` stays the egress failure it is in `error-codes.md:43`.

## Design Notes

**Order.** `can_claim` follows the criterion (`epics.md:1256`): `CF411`, the four `CF413` checks, `CF410`, `CF408`,
`CF409`. `designs/03-ingress-api/rpc/agent.run.set.md:44-58` lists `CF413` last, and the published table is
wrong until `bmad-correct-course` fixes it; the code follows the criterion, and `claim_refusal` keeps answering
`CF410` before both guards so `epics.md:1256`'s budget-first wording (Gap G27) stays overridden. The budget is a
callable for the same reason: reading `budget.json` while the arguments are built would put its `CF408` ahead of
every check the order names first.

**Board codes.** The column is checked first, before the Story, so a name the board lacks is `CF101` naming the
columns the board has. A cache for another owner or project holds another board's item ids, so it counts as no
cache (`board.py` `belongs_to_board`). A cache with no board, and a cache with no item for the Story, are a board
the sync has not caught up with: `CF411` names it and the `board:sync` health problem opens
(`sync_board_handler.py:96-102`). `CF411` is the code `agent.board.status.md` declares for a Story its plan read
cannot find, so the missing item answers with a code the table already holds. No new code.

**Board identity.** The cache names one board by its owner and project number, compared as text: a cache that
spells the number `"3"` and a config that holds `3` name the same project, and a strict compare would read the
cache as another board and hand every Story a second card. `belongs_to_board` holds the compare, so the sync and
the status write agree.

**Pause.** The rule lives once, in `ControlState.from_document`: a control document that is not a JSON object,
or whose `paused` is not a boolean, raises `ValueError`, and an absent file is a running Factory. The claim and
`agent.request` both read it through that one reader and refuse `CF410` naming the file, so two readers of one
`control.json` never disagree about whether work may start. The paths that only report or wake keep their lenient
behaviour: they catch the error, log it and count the Factory as running (`read_control`).

**Status field.** The Status field is a `SINGLE_SELECT`, so the write is `GitHubApi.board_set_single_select`, whose
impl sends `--single-select-option-id` (`04-egress-api/github.md:42`); `board_set` stays the `TEXT`/`NUMBER` write
the board sync makes.

**Replay.** The answer a repeated `request_id` gets is the first record only when the caller and the input match;
another caller sharing the DM's `request_id` answers `CF104`.

**Budget file.** A missing `budget.json` means nothing is spent yet. A file that cannot be parsed, holds no
budget, or holds a body that is not a JSON object (`null`, `[]`, a number) refuses the claim as `CF408` naming the
file, so a broken meter or a cut write cannot spend past the line. `JsonSnapshotRepository.read` answers None only
for a file that was never written, and raises for a body that is not an object, so the two are told apart; the
design names no code for that fault (see `deferred:`).

**Running.** A Story runs while its last state is `claimed`, `building`, `validating`, `reviewing`, `grading` or
`merging`; `parked` and `merged` do not collide with a new claim (AD-20, `ARCHITECTURE-SPINE.md:521`). A running
Story the plan does not list has no globs to compare, so the claim reads it as touching `**`: a plan and a run log
that disagree must not let two Labs write one file.

**Plan tree.** Plan and `origin/staging` come from `gate/merge`, the tree `SyncBoardHandler` resets, so a Story
merged less than one loop ago can answer `CF411` until that sync runs. Only `parked` and `merged` skip the plan:
they clear a Story out of a Lab without starting work, so the DM can park or merge one the plan no longer holds
and clear a run log that would otherwise block every claim. Every other move still needs plan membership, so
`building`, `validating`, `reviewing`, `grading` and `merging` on an unlisted Story answer `CF411`, and no Session
runs a Story the plan does not hold.

## UAT cases

The verifier writes one case file per line.

- DM claims a ready Story: `run set` answers `record_id`, `from: null`, `to: claimed`; the record holds the Lab, the `origin/staging` SHA and both counters at 0.
- Claiming a Story outside the plan answers `CF411`.
- A unit without `approved_by`, an unfinished dependency, an overlapping `touches` and another Lab holding the Story each answer `CF413` naming the check.
- `celestia pause` then a claim answers `CF410`; `celestia resume` then the same claim succeeds.
- A budget at 90 % answers `CF408`, and a plan window at 90 % answers `CF409`.
- A Dev Agent claiming answers `CF303`, `merged` → `claimed` answers `CF302`, and `celestia board status` moves the Story's column on the User's Project board.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- 855 files already formatted, none would change
- `uv run --no-project --with ruff==0.17.3 ruff check` -- all checks passed
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  3186 passed, 0 failed (baseline 2992; 194 tests added)
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, 0 fail

**Falsification.** Every new test was run against the old behaviour and failed there: the quoted `status:` line
(6 rows, the trailing comment included), both `touches_overlap` fixes and the bare-folder rule from both sides,
the `--single-select-option-id` write, the canon fixture with one row deleted, the replay by another caller, an
unreadable `budget.json` and both of its order cases, `CF411` for a cache with no item and for another board's
cache, a column checked before the Story, a board write while the Factory stops, a missing `story_id`, a non-claim
`lab_id` that re-homes a Story, a running Story the plan does not hold, a parked move for a Story outside the
plan, an unreadable `control.json` (both an `OSError` and invalid JSON), a `budget.json` that is a directory, a
cache that spells its project number as text, a plan-less `building` move, a park under a pause and a 90 % budget,
a corrupt `control.json` behind a failed readiness check, a control document this build cannot read (five
shapes), a plan-less `merged` move, a folder met by a glob whose `**` sits above it, a trailing slash read as
`/**` on both sides, a `merge` and a `lab-create` against a control file the request path cannot read, and a
snapshot that exists with a `null` body.

**Matrix coverage.** Every row of `## I/O & Edge-Case Matrix` has a passing test. CLAIM, NOT IN PLAN,
NOT APPROVED, DEPENDENCY OPEN, TOUCHES OVERLAP, HELD BY LAB, PAUSED, BUDGET 90, WINDOW 90, ILLEGAL MOVE,
WRONG WRITER, REPLAY and REVIEW are in `modules/story/usecases/test_set_run_state_usecase.py`, each asserting
the code and that no `run.state-changed` landed. `budget.json` has its three cases there too: no file claims,
an unreadable or shapeless file answers `CF408`, a readable one answers the guard; and two order tests prove a
readiness check and the pause answer before a corrupt budget. `control.json` has two: an unreadable file answers
`CF410` naming it, a paused Factory refuses before the budget, and five documents that are not a control object
(`[]`, `5`, a string, `{"paused": "true"}`, `{"paused": 1}`) refuse as paused. A `parked` move for a Story the plan no longer
holds succeeds, even while the Factory is paused and the budget is at 90 %, which is how the DM clears one stale
run log that would otherwise block every claim; a `building` move for the same Story answers `CF411`, and a
`merging` run the plan does not hold reaches `merged` when the runner closes it. The rule
itself is pinned twice over: `shared/domain/rules/test_can_claim.py` proves the criterion's order (a failed
`approved_by` answers before a pause, and a pause before the budget) and that a running Story the plan does not
hold refuses the claim, and `shared/domain/entities/test_run.py` holds a hand-copied canon table beside
`RUN_STATE_MOVES`, so a deleted row fails, plus both refusals and every counter move. BOARD, BOARD COLUMN and
BOARD ITEM are in `modules/delivery/usecases/test_execute_request_usecase.py`, including the `board:sync` health
problem on `CF411` and the column names in the `CF101` message. Also covered there: `CF411` for a Story the plan
lacks, `CF411` for a cache that names another owner or project, a column checked before the Story, and a board
write that still runs while the Factory is paused but not while it stops. Both spellings of the board number (a
cache that wrote `"3"` and a config that holds `3`) are pinned in `test_board.py` and in
`test_sync_board_handler.py`, which proves the second sync adds no second card.

**Wiring.** `apps/test_runner_app.py` serves `agent.run.set` on the built runner and gets `CF411` from the
plan read, which proves the use case and its method are registered (an unregistered method answers `CF611`).

**Deferred.** The twelve `deferred:` items are in `deferred-work.md`, and the two entries this Story closes
(the pause gate's reader and the claim guard's caller) are gone from it.

### UAT

Run `tests/uat/run/2026-11-03-10/` on the VM `factory-lab`: 6 cases, 6 PASS, 0 FAIL, 0 BLOCKED, 48
checks run and 48 passed.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.2-01 | PASS | `tests/uat/run/2026-11-03-10/` | The claim answered `ok CF000` with `from: null`, `to: claimed`, and the Story log held one `run.state-changed delivery-manager … lab-1` carrying the `origin/staging` SHA and both counters at 0 (8/8) |
| TC-4.2-02 | PASS | `tests/uat/run/2026-11-03-10/` | Story `4-9` answered `refused CF411` naming `factory-plan.yaml`, with no `runs/4-9/` and no record naming it (5/5) |
| TC-4.2-03 | PASS | `tests/uat/run/2026-11-03-10/` | Four refusals `CF413`, each naming the failed check (`approved_by`, `4-1`, `4-3`, `lab-2`), and the Story log kept its one seeded move (7/7) |
| TC-4.2-04 | PASS | `tests/uat/run/2026-11-03-10/` | The User's pause left `"paused": true` and the DM child's claim was `refused CF410` with no run file; the resume then let the same claim answer `ok None claimed` for one record (10/10) |
| TC-4.2-05 | PASS | `tests/uat/run/2026-11-03-10/` | The day at 23/25 answered `refused CF408` and the window at `used_pct` 95 answered `refused CF409`, each writing no run file (8/8) |
| TC-4.2-06 | PASS | `tests/uat/run/2026-11-03-10/` | The Dev claim was `refused CF303`, `merged` → `claimed` was `refused CF302`, and the board write answered `accepted \| Story 4-2 is Done on the board` with `PVTSS_done` sent as `--single-select-option-id` (10/10) |

Run `tests/uat/run/2026-11-03-09/` found two test-material defects and no product defect — a DM shell
trying `celestia pause`, which `control.*` refuses as `CF201`, and the harness `gh` stand-in missing
`--single-select-option-id` — and both were corrected and re-proven in the run above.
