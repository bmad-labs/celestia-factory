---
title: 'Story 4.9: Park a waiting Story and pull the next'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '0580363'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
deferred:
  - summary: >-
      The parked-Stories cap is a `can_claim` check, and neither the canon claim row nor `CF413`'s
      message list names it.
    evidence: >-
      The canon claim row names plan membership, `approved_by`, `depends_on`, `touches` and another
      Lab (`designs/README.md:163`), and `CF413` lists the same four checks (`error-codes.md:40`). AD-20
      sets the cap (`:519`) and `configuration.md:86` gives it the value 2, so the rule is designed but
      the claim row is not. Blocker: the design package, which this Story may not edit; one clause in
      `designs/README.md:163` and one in `error-codes.md:40`, for `bmad-correct-course`. It is the same
      gap Story 4.8's loop cap left open, and one clause closes both.
  - summary: >-
      `worktrees.json` gains the park mark only: `head`, `dirty` and a remove still are not refreshed,
      and a Story that merges from `parked` keeps a `parked: true` entry for a worktree nobody removes.
    evidence: >-
      AD-8 asks for an update on every create, park, remove and loop (`ARCHITECTURE-SPINE.md:285`), and
      the canon merge path takes `parked → merging → merged` (`designs/README.md:176`), which no Epic 4
      path removes. Blocker: Story 4.10 writes the `head` and `dirty` refresh (`epics.md:1432-1433`) and
      Epic 5's merge path owns the remove.
  - summary: >-
      A runner that dies between a `parked` record and its park command leaves a parked Story whose Dev
      Agent session is still live; the Story also fills one of the Lab's parked slots, and nothing
      retries the park.
    evidence: >-
      The record is written first and the command follows it in the same call
      (`set_run_state_usecase.py:101-102,116-126`), so a crash in between loses both the worktree mark and
      the session end, and a repeated request id answers the first record without sending them again. The
      `parked` record is what `can_claim` counts, so the Story spends one of the Lab's two parked slots
      while its Dev keeps building it. `ReconcileRunsUseCase` reads `claimed` and `building` runs only
      (`reconcile_runs_usecase.py:28`), so no loop repairs it. Blocker: Story 4.11's `health.digest` owns
      the stale-claim signal (`epics.md:1454`), or a design change that gives `ReconcileRunsUseCase` the
      park (`modules.md:155`).
  - summary: >-
      A resume reuses the parked worktree on its old head while the claim records today's staging SHA,
      so the Story can build on a stale base.
    evidence: >-
      `DispatchStoryUseCase` keeps a worktree on `story/<id>-*` and does not reset it
      (`dispatch_story_usecase.py:96-105,251-277`), and `SetRunStateUseCase` records the current
      `origin/staging` commit at the claim (`set_run_state_usecase.py:256-257,266-274`). Nothing rebases
      or merges the parked branch onto that commit, so the two SHAs can differ. Blocker: a design
      decision on the resume base in AD-6 (`ARCHITECTURE-SPINE.md:221`) and AD-8 (`:285`); this Story
      may not edit the design package.
  - summary: >-
      `worktrees.json` holds `parked`, but `agent.worktree.list.schema.json` does not, so a parked entry
      would fail that contract when Story 4.10 emits it.
    evidence: >-
      `06-data-modeling/worktrees.schema.json:59-62` declares `parked`, while
      `03-ingress-api/rpc/agent.worktree.list.schema.json:69-94` lists `path`, `owner`, `lab_id`,
      `story_id`, `branch`, `head` and `dirty` with `additionalProperties: false`. Blocker: Story 4.10
      emits the entry (`epics.md:1432-1433`), so the schema change goes with it; this Story may not edit
      the design package.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** An open Escalation freezes its Lab. The canon already has every `parked` row and `Run.move`
accepts them (`run.py:24-38`), `lab_story_held` already keeps a Lab open for a parked Story
(`lab_slot.py:70`), and `PARKED_STORIES_PER_LAB` has no consumer (`timings.py:13`). But nothing ends the
Dev Agent session when a Story parks (AD-1 `:125`), nothing marks the worktree parked
(`worktrees.jsonc:15`), and no claim check counts a Lab's parked Stories. So one question to the User stops
the whole Lab, and the cap AD-20 sets is never enforced (FR-17).

**Approach:** Two code pieces and one skill section. A `parked` move sends one `ParkStoryCommand` after its
record: `delivery` marks the Story's `worktrees.json` entry `parked: true` and sends
`StopSessionCommand(<lab>-dev, "story-end")`. `can_claim` refuses `CF413` when the claiming Lab already
holds `PARKED_STORIES_PER_LAB` parked Stories other than the one it claims. The `factory-delivery-manager`
skill owns the model's part: park on an open Escalation, claim the next ready Story, take no more at the
cap, resume with `to: claimed` in the same Lab, and keep the Lab open.

## Boundaries & Constraints

**Always:** a park keeps the worktree (`worktrees.jsonc:15`); it ends the Dev Agent session with
`story-end` and never the Lab (AD-1 `:125,130`); it spends no Lab loop (`run.py:45`); the cap comes from
`PARKED_STORIES_PER_LAB` (`configuration.md:86`); a resume is `parked → claimed` and a new Dev Agent session
dispatched by the spec path (AD-6 `:221`); `shared/domain/` imports the standard library only.

**Never:** do not destroy the Lab to park it (AD-16 `:447`, `CF405`); do not delete a parked Story's
worktree; do not resume a transcript; do not add a record kind, an error code or a config key; do not edit
the design package; do not gate the park on an Escalation in code (the canon's Trigger column is not a
precondition anywhere, and a gate would need a new code).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| PARK | run `building`, DM `to: parked` | one record `building → parked`, `lab_loop` unchanged; entry `parked: true`; `StopSessionCommand(lab-1-dev, story-end)` | a refused park command is logged; the record stands and no loop retries it |
| PARK_EARLY | run `claimed` or `reviewing` | same as PARK | as PARK |
| NO_LAB | run naming no Lab | record written, no park command | nothing to mark or stop |
| CAP | Lab holds 2 parked Stories, neither claimed | claim refused `CF413` naming the Lab, the count and the resume; nothing appended | N/A |
| RESUME | run `parked`, the Lab's 2 parked include it | claim allowed, `lab_loop` unchanged, entry loses `parked`, prompt names the spec path | `CF602` inside the shutdown window; `ReconcileRunsUseCase` retries |
| THIRD_PARK | 2 parked, a third Escalation opens | park allowed; the Lab claims nothing until one resumes | N/A |
| LAB_OPEN | `lab-destroy` while a Story is parked | `CF405`; the Lab stays open | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/entities/run.py:24-38,45` -- every `parked` move and the writer of each is built; `LAB_LOOP_MOVES` excludes both park and resume. Nothing changes here.
- `runtime/celestia/shared/domain/rules/can_claim.py:88-97` -- the loop cap; the parked cap joins it here, before `paused()` (`:98`), for the same reason: a fact about the Lab, not about money or a pause.
- `runtime/celestia/shared/domain/constants/timings.py:13` -- `PARKED_STORIES_PER_LAB = 2`, no consumer; `test_timings.py:18` already pins it.
- `runtime/celestia/shared/domain/enums/run_state.py:18` -- `RUNNING_STATES` leaves `PARKED` out, so a parked Story blocks no `touches` check. No change.
- `runtime/celestia/shared/domain/rules/lab_slot.py:70-89` -- `lab_story_held` already answers True for a parked run, so AC 4 needs no code; `test_lab_slot.py:151,174` pin it.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:97-110,117-133` -- `_dispatch` after a claim is the shape a park copies; `_moved` returns a run that keeps the Lab, so the park command reads `after.lab_id`.
- `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:96-105,251-277,314-317` -- the resume path is built: a worktree on `story/<id>-*` is reused, `_spec_path` finds the spec, `_record_worktree` rewrites the entry (so it loses `parked`). No change; one test pins it.
- `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:28,84` -- re-dispatches `claimed`/`building` only, so a park is never retried and a resume's `CF602` is retried. No change.
- `runtime/celestia/modules/sessions/commands/stop_session_command.py` -- `StopSessionCommand(agent_id, end_reason)`; `EndReason` holds `story-end` (`session_verdict.py:9`).
- `runtime/celestia/modules/delivery/commands/dispatch_story_command.py` + `handlers/dispatch_story_handler.py` -- the command/handler pair to copy; `commands/__init__.py` is the registration list.
- `runtime/celestia/apps/runner_app.py:692-760` -- `_command_handlers` builds one instance per `COMMAND_HANDLERS` class; `apps/test_runner_app.py:245-270` fails if one is missing.
- `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:120-180,200-210` -- `FakeBus.commands` is the assertion the park test uses; `test_can_claim.py:212` is the row to copy.
- `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_loop.py:1-40` + `po_skill_section.py:8-22` -- the skill-text test shape; `skills/factory-delivery-manager/SKILL.md:93-122` is where the new section goes, before `## Ask for help` (`:124`).

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/can_claim.py` -- after the loop-cap check, refuse `CF413` when the claiming Lab holds `PARKED_STORIES_PER_LAB` parked Stories other than the claimed one; the detail names the Lab, the count and the resume -- AD-20's cap must be a refusal, not a note a model may ignore (AC 2) -- `test_can_claim.py` (refused at 2, allowed at 1, allowed when the 2 include the claimed Story, another Lab's parked Stories count nothing, `CF413` answers before `CF410`).
- [x] `runtime/celestia/modules/delivery/commands/park_story_command.py` -- `ParkStoryCommand(story_id, lab_id)` -- the `delivery` side of a `parked` move (AC 1) -- its own module, no test.
- [x] `runtime/celestia/modules/delivery/usecases/park_story_usecase.py` -- set `parked: true` on the Story's `worktrees.json` entry, keeping every other field, then send `StopSessionCommand(f"{lab_id}-dev", "story-end")`; no entry marks nothing, no live session records nothing -- AD-8's park update and AD-1's session end (AC 1) -- `test_park_story_usecase.py`.
- [x] `runtime/celestia/modules/delivery/commands/handlers/park_story_handler.py` + `commands/__init__.py` -- the handler and its registration -- the bus needs it (AC 1) -- `apps/test_runner_app.py` covers the wiring.
- [x] `runtime/celestia/modules/story/usecases/set_run_state_usecase.py` -- after a `parked` record, send `ParkStoryCommand(story_id, after.lab_id)` when the run names a Lab; log a refusal and never raise it, as `_dispatch` does -- the park is a fact the DM can see (AC 1) -- `test_set_run_state_usecase.py` (the command after the record, none when the run names no Lab, the record answered when the park is refused).
- [x] `runtime/celestia/apps/runner_app.py` -- build `ParkStoryHandler` in `_command_handlers` -- a class not built here fails the start (AC 1) -- `apps/test_runner_app.py`.
- [x] `runtime/celestia/modules/delivery/usecases/test_dispatch_story_usecase.py` -- pin the resume: an entry marked `parked: true` is rewritten with no `parked` key, the worktree is reused, and the prompt names the spec path -- AC 3's "a new session by spec path" is built, not pinned -- that file.
- [x] `skills/factory-delivery-manager/SKILL.md` -- a `## Park a waiting Story` section after `## Loop a failed Story`: park when an Escalation opens on a Story in `claimed`, `building`, `validating` or `reviewing`, with `celestia run set` `to: parked` and a `--reason` naming the Escalation; the runner ends the Dev session (`story-end`), marks the worktree and the Lab keeps it; then claim the next ready Story in global order; at 2 parked the claim answers `CF413` and the Lab takes no more; when the User answered or the gap closed, `to: claimed` with the same `--lab-id` and the new Dev session reads the spec; never destroy the Lab to park it -- the model's five decisions (AC 1-4, `skills/factory-delivery-manager/SKILL.md:33-68` style) -- `test_delivery_manager_skill_park.py`.
- [x] `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_park.py` -- assert the section's wordings, its order after `## Loop a failed Story`, and that the count it states equals `PARKED_STORIES_PER_LAB` -- a model-driven step needs a text test, and a constant drift must fail it -- that file.
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` -- add this spec's three entries and narrow `:150-151` to the refresh and remove it still waits for -- the register rule.
- [x] `tests/uat/testcases/TC-4.9-*.md` + `tests/uat/test-plan.md` -- one case per line under `## UAT cases` -- `manual-testing` convention.

**Acceptance Criteria:**
- Given an Escalation opens on a Story in `claimed`, `building` or `validating`, when the DM moves it to `parked`, then one `run.state-changed` records the move, the Story's worktree entry reads `parked: true` under `lab-<n>/`, one `session.ended` says `story-end` for the Lab's Dev Agent, and the Lab claims the next ready Story (`epics.md:1412-1413`, `designs/README.md:179`, AD-20 `:519`).
- Given a Lab that already holds 2 parked Stories, when it claims any other Story, then the claim is refused `CF413` naming the Lab, the count and the resume, and nothing is appended (`epics.md:1415-1416`, `configuration.md:86`).
- Given the User answered or the gap closed, when the DM moves the Story to `claimed` in the same Lab, then the claim is allowed, spends no Lab loop, and a new Dev Agent session starts on the same worktree with the Story's spec path in its prompt (`epics.md:1418-1419`, `designs/README.md:175`, AD-6 `:221`).
- Given a Lab whose work unit is finished but which holds a parked Story, when the DM requests `lab-destroy`, then it is refused `CF405` and the Lab stays open (`epics.md:1421-1422`, AD-16 `:447`).

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

- **Approved 2026-11-04.** D1-D6 stand as written. `delivery` owns the park command; the cap is a
  claim check that counts the Lab's parked Stories other than the Story being claimed; the Escalation
  trigger stays skill text, which closes Story 4.8's deferral in `deferred-work.md`. The two design
  clauses and the lost-park crash path stay in `deferred:` with their named blockers.
- **D1 -- what is code and what is skill text.** Code owns the cap refusal (`can_claim`), the worktree
  mark and the session end (`ParkStoryUseCase`), and the resume dispatch (`DispatchStoryUseCase`, built).
  The skill owns the five decisions a model makes: when to park, the `--reason`, the next claim, the cap
  and the resume. AC 1's last clause and AC 4 are the only ACs with no new code: the claim after a park is
  the DM's, and `lab_story_held` already answers `CF405` for a parked run (`lab_slot.py:70-89`).
- **D2 -- the park is a command, not a write from `story`.** AD-11 gives `worktrees.json` one writer, the
  runner (`ARCHITECTURE-SPINE.md:356`), and `delivery` is the module that writes it today
  (`dispatch_story_usecase.py:251-277`). So `story` sends `ParkStoryCommand` after its record, exactly as it
  sends `DispatchStoryCommand` after a claim (`set_run_state_usecase.py:97-110`). The cost is one command,
  one handler and one use case; the alternative -- marking the file and stopping the session inside
  `SetRunStateUseCase` -- would make `story` a second writer of that file. A crash between the record and
  the command loses both side effects and nothing retries them; that is the third `deferred:` entry.
- **D3 -- the cap is checked at the claim, not at the park.** AC 2 refuses the claim, so the park stays
  allowed and a third Story can park: leaving it in `building` with no session would be worse than holding
  three waiting Stories, and no canon row caps the park move. The cost is a Lab that holds 3 parked Stories
  and claims nothing until one resumes, which the DM skill says in words.
- **D4 -- the cap counts the Lab's parked Stories, and not the one being claimed.** A resume must pass at
  the cap, or the Lab could never clear it: `RESUME` is a row in the matrix and a test.
- **D5 -- the Escalation trigger stays skill text.** The canon parks on an open Escalation
  (`designs/README.md:180`), but no other Trigger cell in that table is a code precondition: `building →
  parked` also names a `blocked` result, and `grading → parked` a Silver grade, and neither is checked.
  A gate would need a new `CF4xx` code for "no open Escalation", which is a design change. Cost: a DM that
  parks without an Escalation leaves a Story nobody is asking about; the `--reason` in the record and the
  cap bound it, and the skill names the trigger first.
- **D6 -- a resume inside the shutdown window is `CF602`, and the reconcile retries it.** `StopSessionUseCase`
  writes a shutdown step that the next tick advances, so the old registry entry can outlive the claim that
  follows it. `ReconcileRunsUseCase` already re-dispatches a `claimed` Story with no live session
  (`reconcile_runs_usecase.py:84-104`), so the resume is never lost; the DM sees the claim succeed.

## Verification

**Commands:** run from the repo root, in this order.
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- result: `908 files already formatted`
- `uv run --no-project --with ruff==0.17.3 ruff check` -- result: `All checks passed!`
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- result: `3848 passed` (3807 baseline plus 41 new tests)
- `node --test "installer/**/test_*.mjs"` -- result: 36 tests, 36 pass, 0 fail

**Manual checks:**
- A `parked` record is followed by `ParkStoryCommand`; the command names the run's Lab when the request
  names none, and the record is answered when that command is refused -- `test_set_run_state_usecase.py`.
- The park ends only the registry session whose `story_id` is this Story and whose agent is the Lab's Dev;
  no such session sends no stop and still marks the entry -- `test_park_story_usecase.py`.
- A refused stop leaves the Story's entry unmarked -- `test_park_story_usecase.py`.
- The worktree entry keeps `branch`, `head`, `dirty` and gains `parked: true`; the entry loses `parked`
  when the Story is dispatched again -- `test_park_story_usecase.py`, `test_dispatch_story_usecase.py`.
- `can_claim` counts only the Lab's parked Stories the plan still holds, so a dropped Story cannot fill
  the cap -- `test_can_claim.py`.
- The skill's count equals `PARKED_STORIES_PER_LAB` -- `test_delivery_manager_skill_park.py`.
- Removing `ParkStoryHandler` from the runner's handler map fails the wiring test -- proved red before
  the restore.
- The five UAT cases are written (`tests/uat/testcases/TC-4.9-01` to `TC-4.9-05`), indexed in
  `tests/uat/test-plan.md`, and run in `tests/uat/run/2026-11-04-11/`.

### UAT

Run `tests/uat/run/2026-11-04-11/` on the VM `factory-lab`, headless: 5 PASS, 0 FAIL, 0 BLOCKED; 31 of 33
checks passed. No product defect. No real Claude Code turn ran and no real GitHub, product repo or User
keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.9-01 | PASS | `tests/uat/run/2026-11-04-11/` | The park wrote one `run.state-changed` `building → parked` reading `lab_loop: 0`, the worktree entry kept `branch` and `head` and gained `parked: true`, and one `session.ended` said `story-end` for `lab-1-dev` (7/7) |
| TC-4.9-02 | PASS | `tests/uat/run/2026-11-04-11/` | The third claim at 2 parked answered `CF413` naming `lab-1`, `2 parked Stories` and `resume` and appended nothing, and the resume of a parked Story answered `ok` keeping its `lab_loop` (`at-cap 3 CF413 True True True 0`, `resume 0 parked claimed 2`) (4/5) |
| TC-4.9-03 | PASS | `tests/uat/run/2026-11-04-11/` | The claim after the park started a `lab-1-dev` session on Story `4-10` in `work/lab-1/story-4-10`, and the parked worktree stayed on `story/4-9-park` (7/7) |
| TC-4.9-04 | PASS | `tests/uat/run/2026-11-04-11/` | `parked → claimed` kept `lab_loop: 0`, the entry lost `parked`, the new session ran in the same worktree and its prompt named `spec-4-9-park.md` (7/7) |
| TC-4.9-05 | PASS | `tests/uat/run/2026-11-04-11/` | `lab-destroy` answered `accepted CF405`, one `request.refused` said `CF405` `The Lab still holds an active or parked Story`, no `lab.destroyed` line was written and the folder stayed (6/7) |

Two cases carried a precondition defect, not a product defect: the Given check read `lab_id` from a
`parked` row, which carries none, because the park writer omits it. `TC-4.9-02` and `TC-4.9-05` were
corrected afterwards to read `lab_id` from the `claimed` row, with no assertion touched; their product
checks passed in this run and the intended Given state is shown in `evidence/tc-4902-given-intent.txt`
and `evidence/tc-4905-run-state.jsonl`. Gap: the two corrected Given checks were not re-run on the VM;
no second run folder exists for them.

**AC coverage:** AC 1 is proved by TC-4.9-01 (one park record with `lab_loop` unchanged, the worktree
mark and the `story-end`), TC-4.9-03 (the next claim after a park) and TC-4.9-04 (the resume by spec
path); AC 2 by TC-4.9-02 (`CF413` naming the Lab, the count and the resume, and the resume allowed at
the cap); AC 3 by TC-4.9-04 (`parked → claimed` keeping `lab_loop`, no `parked` key, a new session on
the same worktree whose prompt names the spec); AC 4 by TC-4.9-05 (`CF405`, no `lab.destroyed`, the Lab
folder stays).

## UAT cases

- From a pane registered as `delivery-manager` with a Story in `building` and its Dev Agent session live, `celestia run set` `to: parked` writes one `run.state-changed` `building → parked` with `lab_loop` unchanged, the Story's `worktrees.json` entry reads `parked: true` with the same `branch` and `head`, and one `session.ended` `story-end` is written for `lab-1-dev`.
- With two Stories parked in `lab-1`, the DM's claim of a third Story is refused `CF413` naming `lab-1`, the count and the resume, and appends nothing; claiming one of the two parked Stories again is allowed and keeps its `lab_loop`.
- After a park, the DM's claim of the next ready Story starts a `lab-1-dev` session on the other Story's worktree, and the parked Story's worktree stays on disk with its branch.
- The DM's `celestia run set` `to: claimed` for the parked Story starts a new `lab-1-dev` session whose first prompt names the Story's spec path, and the worktree entry no longer reads `parked`.
- `celestia request` `lab-destroy` for a Lab holding a parked Story is refused `CF405` and the Lab stays open.
