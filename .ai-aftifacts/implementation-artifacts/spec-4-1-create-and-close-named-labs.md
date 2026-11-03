---
title: 'Story 4.1: Create and close named Labs'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'e7c2f7ea12e612dc89ad15752382e121bedeb21d'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
  - '.ai-aftifacts/planning-artifacts/epics.md'
deferred:
  - summary: >-
      A signal that keeps refusing in the stop order leaves its step in place on every tick, so that
      session's end never lands.
    evidence: >-
      `advance_stop_usecase.py:76-79` logs the failure and retries on the next tick, with no cap. Pre-existing
      for the factory stop; AD-1 names no rule for a signal that never lands. Severity: low.
  - summary: >-
      `CAUSES` in `shutdown_notice.py` has no `lab-destroyed` cause, so the Lab destroy notice carries its
      own line instead of the shared one, while the stop order waits up to 180 s for the save.
    evidence: >-
      `shutdown_notice.py:5` says a destroyed Lab "leaves no time for a notice at all", and `CAUSES` holds no
      key for it. Design change: add the cause, or confirm a Lab destroy sends no notice. Severity: low.
  - summary: >-
      A `lab-destroy` that arrives while the Factory is stopped leaves its `registry/stop.json` as it is and
      stops no session, because a finished record must keep the `stopped` state.
    evidence: >-
      `stop_session_usecase.py` returns early on a record whose `stopping` is false. A session should not
      outlive a finished stop, so the case needs a stale registry entry; a second record per file is not
      expressible. Severity: low.
  - summary: >-
      The validator worktree is created but not entered in `.factory/worktrees.json`, so `celestia worktree
      list` cannot show it yet.
    evidence: >-
      AD-8 (`ARCHITECTURE-SPINE.md:285`) gives that file to the runner on every worktree create; no writer exists
      in the code (grep finds the catalog help line only). Stories 4.3 and 4.10 own the file. Severity: low.
  - summary: >-
      A destroyed Lab whose validator session never ends leaves a live session no Lab owns; the next start or
      stop would still list it.
    evidence: >-
      `lab.destroyed` proves only the request, not the session's end. Nothing watches a Lab session after its Lab
      closes (`refresh_session_status_usecase.py` skips a non-`SHARED_ROLES` entry, `deferred-work.md:14-15`).
      Unblocks at Story 4.11, whose health digest names a session whose Lab is destroyed.
  - summary: >-
      `control.start.md:49` describes `CF602` as only "a live process already holds the session id of a shared
      Agent"; this Story also raises it when a stop or restart still runs.
    evidence: >-
      `03-ingress-api/rpc/control.start.md:44-56` is the closed enum the handler answers from, and a stop in
      flight does hold every shared Agent's session id, so the code is right and its published text is narrow.
      A `bmad-correct-course` clause must widen that row. Blocker: the design package, not this code.
  - summary: >-
      A validator lock that cannot be read makes the replay treat the session as running and answer
      "opened", so a stuck lock leaves a Lab with no validator and nobody is told.
    evidence: >-
      `execute_request_usecase.py:_validator_runs` reads an unreadable lock as held on purpose, because a
      wrong "free" would launch a second `claude` on the same worktree. Reporting it needs a health-problem
      name, which is Story 4.11's digest (`health.digest`); blocker: that design change and Story 4.11.
  - summary: >-
      A Lab Agent's own stop step does not freeze the tick: `refresh_session_status_usecase.py` never
      follows a non-`SHARED_ROLES` entry, so the guard cost a branch and changed no outcome.
    evidence: >-
      Only `lab-<n>-validator` gets a `SESSION` step, and the tick skips it at `_skip_lab` before any stop
      check could run; a shared Agent's step is covered by the whole-tick freeze. Safe while Story 4.3 owns
      a Lab Agent's recovery (`deferred-work.md:14-15`). Severity: low.
  - summary: >-
      `registry/stop.json` now holds three sequences: the factory stop, the per-session restarts, and this
      Story's one-session lab-destroyed stop. One record joins the others, so a destroy step already at TERM
      keeps its timers and a destroy during a factory stop reports the stop's `end_reason`. A `session` record
      blocks neither a request nor a start; the tick freezes only a whole STOP or RESTART record.
    evidence: >-
      AD-1 describes only the factory stop, and Story 1.17 already recorded that the file holds two sequences
      (`deferred-work.md`, `spec-1-17-...` entry). The pending `bmad-correct-course` clause for that file must
      name all three modes and say which one `control.status` reports; today it masks every non-`stop` mode.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Delivery Manager cannot open a Lab. `agent.request` refuses every action but a Plan merge with
`CF611` (`execute_request_usecase.py:112-118`); no Lab record, folder, validator worktree or
`runtime/settings/validator.json` exists, so no Epic 4 Story can run.

**Approach:** Add `lab-create` and `lab-destroy` branches to `ExecuteRequestUseCase`, backed by a pure Lab-slot
rule, the Lab `general` Channel writer in `talk`, a `StopSessionCommand` in `sessions` ending one session with
`end_reason: lab-destroyed`, and an optional display name on `LaunchSessionCommand` so the generated names reach
the tmux window.

## Boundaries & Constraints

**Always:** the DM authors the three names and the runner writes `lab.created` (D14, `designs/README.md:223`);
`n` and every name are never reused (`:60`); `port_base` is `4000 + 100·n` (AD-20, `:522`); the Lab folder is
kept after destroy (D24, `:233`); `shared/domain/` imports the standard library only.

**Never:** do not let the DM write a Lab record; do not delete the Lab folder, worktree or branch (AD-7, `:257`);
do not refuse a start because v1 wants one or two Labs while `max_labs` is 5 (`configuration.md:13`); do not
renumber a slot.

**Decisions (2026-11-03, leader):**
- `lab_id` stays required by the API (`agent.request.md:33`); the runner refuses a value that is not the next free
  slot with `CF101` naming it. `epics.md:1236` keeps the fixed id with the runner because the runner is what
  writes it; no new error code.
- `work/lab-<n>/validator/` starts detached at `origin/staging`; AD-7 (`:252`) names no validator branch.
- `lab.destroyed` is written only after `StopSessionCommand` is accepted, so a record reader sees
  `lab.destroyed` then `session.ended` (`lab-destroyed`).
- `runtime/settings/validator.json` carries only the pins every template carries and the Role's own permission
  mode. The holdout deny rule for every non-Validator `--settings`, and the Validator's own read rule, stay with
  Story 4.7 (`epics.md:1339`); Story 4.1 must not add either.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| CREATE | next free slot, fresh names | `lab.created`, `labs/lab-3/`, `work/lab-3/validator/`, `labs/lab-3/channels/general.jsonl`, validator session, `request.done` | N/A |
| AT LIMIT | live Labs == `max_labs` | nothing written | `CF406` |
| NAME USED | a name equals an earlier lab, dev or validator name | nothing written | `CF407` |
| SLOT TAKEN | `lab_id` is not the next free slot | nothing written; message names the free slot | `CF101` |
| BUSY | a run whose latest state names this Lab is not `merged` | nothing written | `CF405` |
| DESTROY | no Story holds the Lab | stop accepted, then `lab.destroyed`; validator ends `lab-destroyed`; folder kept | N/A |
| REPEAT | same `request_id`, same fields | first answer, no second record or session | N/A |
| PAUSED | `control.json` paused | nothing written | `CF410` |

</frozen-after-approval>

## Code Map

- `modules/delivery/usecases/execute_request_usecase.py` -- `_check_built` `:112-118`, `_done` `:293-304`;
  reuse `_refuse`, `_ring`, `_outcome_of`.
- `modules/delivery/models/requests/execute_request_request.py:26-28` -- `lab_id`, `work_unit`, `names` already
  parsed and in `submitted_fields`.
- `shared/domain/rules/channel.py:55-77` -- `common_lab` answers None when one member is shared;
  `record_files.py:80-89` maps `lab-3-general` -> `labs/lab-3/channels/general.jsonl`.
- `modules/talk/usecases/ensure_general_channel_usecase.py:31-43` -- the header writer to copy.
- `modules/sessions/commands/launch_session_command.py:16-20`, `handlers/launch_session_handler.py:100` --
  `display_name` has no generated names today.
- `shared/domain/entities/shutdown.py:19-22,152-160` -- modes; `_end_reason` already accepts `lab-destroyed`.
- `modules/sessions/usecases/advance_stop_usecase.py:56-60,152-168` -- the one stop order;
  `restart_on_signal_usecase.py:111-129` adds a per-session step and its notice.
- `shared/domain/entities/config.py:42-43,95-114` -- `max_labs` and
  `TermSet.display_name(id, lab_names)`; `jsonl_record_repository.py:108` -- `records(path)` only.
- `apps/runner_app.py:537-549` (delivery wiring), `:631-677` (handler table); `runtime/settings/` has no
  `validator.json`; `test_execute_request_usecase.py:110-160` is the world/fake pattern to extend.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/rules/lab_slot.py` -- new: `live_labs`, `next_lab_id`, `port_base`, `lab_name_free` (names
      case-folded), `lab_story_held` -- `test_lab_slot.py`, table fixtures.
- [x] `shared/domain/rules/channel.py` -- the DM stops clearing `common_lab`'s answer (D24 `:233`) --
      `test_channel.py` gains the allowed case, keeps the PO-refused case.
- [x] `shared/domain/repositories/record_repository.py` + `shared/files/repositories/jsonl_record_repository.py`
      -- `log_paths(pattern)` for the live `runs/*/state.jsonl` files -- `CF405` needs every Story's state --
      `test_jsonl_record_repository.py`.
- [x] `shared/domain/entities/shutdown.py` -- add `ShutdownMode.SESSION` -- one ended session must not read as
      the Factory stopping (`get_status_usecase.py:98-102`) -- new `shared/domain/entities/test_shutdown.py`.
- [x] `modules/sessions/usecases/advance_stop_usecase.py` -- advance and then clear a `SESSION` record, without
      ending tmux or flipping `stopping` -- `test_advance_stop_usecase.py`.
- [x] `modules/sessions/usecases/stop_session_usecase.py` + `commands/stop_session_command.py` +
      `commands/handlers/stop_session_handler.py` + `commands/__init__.py` --
      `StopSessionCommand(agent_id, end_reason)` adds a NOTICE step and rings the Agent, and does nothing without
      a registry entry (`modules.md:171` names the command) -- `test_stop_session_usecase.py`.
- [x] `modules/sessions/commands/launch_session_command.py` + `handlers/launch_session_handler.py` -- optional
      `display_name`, used when given -- `test_launch_session_handler.py`.
- [x] `modules/talk/usecases/ensure_lab_channel_usecase.py` + `commands/ensure_lab_channel_command.py` +
      `commands/handlers/ensure_lab_channel_handler.py` + `commands/__init__.py` -- write `lab-<n>-general`,
      owner `delivery-manager`, members `lab-<n>-dev`, `lab-<n>-validator`, `delivery-manager`, visibility
      `private`, request id `runner:channel:lab-<n>-general` (catalog `:102`) --
      `test_ensure_lab_channel_usecase.py`.
- [x] `runtime/settings/validator.json` -- copy of `delivery-manager.json`: pins, hooks, status line and the
      Role's own permission mode, nothing else; the holdout rules are Story 4.7's (`epics.md:1339`) --
      `test_file_settings_repository.py` proves every Role has a template.
- [x] `modules/delivery/usecases/execute_request_usecase.py` -- `_check_built` allows both Lab actions;
      `_create_lab` runs the matrix in order (pause, `max_labs`, slot, names, folder, worktree, Channel, launch,
      record, `request.done`); `_destroy_lab` refuses `CF405`, sends `StopSessionCommand`, then writes
      `lab.destroyed`, never before; `_done` takes its outside key -- `test_execute_request_usecase.py` gains the
      eight rows, a retry, and a refused stop that writes no `lab.destroyed`.
- [x] `apps/runner_app.py` -- pass `home` to `ExecuteRequestUseCase`; register `EnsureLabChannelHandler` and
      `StopSessionHandler` -- `test_runner_app.py`.
- [x] `skills/factory-delivery-manager/SKILL.md` -- one `## Labs` section: read `lab_naming_prompt`, generate the
      three names, send `celestia request lab-create`, read the inbox answer.
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` -- remove the closed entries at `:80-88` and
      `:92-94`, add one `closed` line for Gap G15, name the Epic 3 specs and their item section at `:3-4`
      (epic-4-context `## 10`).

**Acceptance Criteria:**
- Given an approved work unit and fresh names, when the DM sends `lab-create`, then `lab.created` holds
  `lab-<n>`, the three names, the Term Set and `port_base`, and the folder, worktree, Channel and validator
  session exist (`epics.md:1233-1236`).
- Given `max_labs` live Labs, when `lab-create`, then `CF406`; given a used name, then `CF407` (`epics.md:1235`).
- Given a Story held by the Lab, when `lab-destroy`, then `CF405`; otherwise the validator ends `lab-destroyed`,
  `lab.destroyed` is written and the folder stays (`epics.md:1238-1241`).

## Implementation Notes

**The `lab-create` record goes before the validator launch.** The folder, worktree and Channel are re-runnable;
a second launch is not (`CF603`). A `lab.created` record for the requested slot is the finished work, so a retry
answers it and creates nothing, and a launch that fails leaves a slot the retry can see instead of a `CF101`.
The Lab request's own fields are checked before `request.submitted` is written, so a malformed `names` or a
missing `lab_id` answers `CF101` and leaves no record.

**Run policy, not a check.** `epics.md:1243-1244` ("v1 runs one or two Labs until the User has tested the first
Feature") has no code carrier: `configuration.md:13` says it is a run policy. It is skill text in
`skills/factory-delivery-manager/SKILL.md` `## Labs`, so the verifier accepts that clause there and no `CF` code
exists for it.

## Design Notes

A `control.start` during a stop or restart answers `CF602`, the declared conflict whose condition a stop
satisfies (its sessions hold their ids); `control.start` publishes no "stopping" code, and that gap is
deferred. A `session` record blocks neither a request nor a start.

`_destroy_lab` writes its record after the stop order, so the record trail cannot claim a destroy that left the
session running. A `lab-create` joins a stop in progress instead of replacing it: `registry/stop.json` keeps the
User's stop or a restart and only gains one step.

## UAT cases

The verifier writes one case file per line from this list.

- Create a Lab for a work unit with fresh Term Set names; the User sees the three names, and the Lab folder, the
  Channel and the validator tab exist.
- `lab-create` at `max_labs` answers `CF406` and writes no Lab.
- `lab-create` with an already used name answers `CF407` and writes no Lab.
- `lab-destroy` while a Story holds the Lab answers `CF405` and the validator keeps running.
- `lab-destroy` otherwise stops the validator tab and keeps the Lab folder.
- The Lab `general` Channel holds the Dev Agent, the App Validator and the DM, and `work/lab-<n>/validator/` is a
  git worktree.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- 835 files already formatted, none would change
- `uv run --no-project --with ruff==0.17.3 ruff check` -- all checks passed
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  2992 passed, 0 failed
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, 0 fail

**Matrix coverage.** Every row of `## I/O & Edge-Case Matrix` has a passing test in
`test_execute_request_usecase.py`: CREATE (record fields, folder, worktree under `work/`, Channel, one launch),
AT LIMIT (`CF406`), NAME USED (`CF407`, stripped and case-folded), SLOT TAKEN (`CF101`, names the free slot),
BUSY (`CF405`, from a `claimed` and from a `claimed`→`parked` run, no stop sent), DESTROY (stop then
`lab.destroyed`, folder and Channel kept), REPEAT (first answer, one launch), PAUSED (`CF410`). Also covered: a
refused stop writes no `lab.destroyed`, a second destroy of a closed Lab is `CF101`, two equal names and a name
that would shadow a Term Set name, a fixed Agent id or a Lab id are `CF407`, a malformed `names` is `CF101`, a
replayed create that names another unit or any of the three names is `CF101`, a validator path that is a file
or a stale folder is replaced, a launch refused or raised after `lab.created` closes the slot so the next one
opens, a replay with no live validator session starts one, a Channel with messages and no header is `CF101`
with no worktree left, and `CF405` reads a run log its archive holds. The stop record is covered where it is
shared: a factory stop joining a destroy step at TERM, a destroy joining a stop step at NOTICE, a restart step
at DONE losing its relaunch, a request refused while a restart runs with the restart's reason, a request
accepted while one Lab session ends, a start refused with `CF602` before any side effect and accepted during a
Lab destroy, a start that raises the lock error when a lock file cannot be read, and a replay that starts no
second validator when its lock is held, cannot be read, or whose pid's command line names that session id (a
recycled pid does not).

**UAT-found defect (run `2026-11-03-07`).** `TC-4.1-06` showed the validator worktree detached at
`11f1c2f4…` while `staging` was `86bade7f…`: `_validator_worktree` used the work clone's `origin/staging`,
which only `control.start` fetches. It now fetches the work clone before `worktree_add_detached`;
`test_should_start_the_validator_worktree_at_the_staging_head_it_fetched` moves `staging` past the clone's
ref, fakes the git API to record the calls, and proves the HEAD is the fetched commit with the fetch before
the add (deleting the fetch turns it red). Neither the destroy nor the replay path read that ref: destroy runs
no git command, and a replay with a live worktree returns before any fetch.

**Schema copies.** No design or record schema changed, so
`runtime/celestia/shared/files/repositories/schemas/` stays byte-equal; `test_schemas.py` passed in the full
run.

**Verifier re-run (round 6, final).** Gates, each run alone: 835 formatted, ruff clean, **2991 passed**
(twice, back to back; no transient this round), 36 installer tests. Mutations red → restored → green:
`is_held` swallowing `OSError` (`…raise_when_the_lock_file_refuses_to_open`); the pid check dropping the
`--session-id` match (`…start_the_validator_when_its_live_pid_belongs_to_another_process`); the start
refusal back to `CF410` (`…refuse_cf602_before_any_side_effect_when_a_stop_or_restart_runs[stop|restart]`).
`control.start` now answers `CF602 SESSION_RUNNING`, a code `03-ingress-api/rpc/control.start.md:49`
declares for it; the AC codes (`CF405`, `CF406`, `CF407`) are untouched. An unreadable lock raises and `start` fails loudly, while a replay reads it as held
(`…validators_lock_cannot_be_read`); a live pid keeps a Lab open only when its command line names that
`--session-id`. The dead freeze guard is deleted and no test references it; the Lab-destroy tick stays
unfrozen (`test_should_follow_every_session_when_a_lab_destroy_record_is_running`). Layer check: the use case takes
the `SessionLockApi` Protocol (`shared/domain/apis/session_lock_api.py`, `typing` only), the implementation
is injected at `runner_app.py`, and `modules/delivery` imports nothing from `shared/api/impl` or
`shared/transports`; `shared/domain/test_domain_imports.py` passes. `epics.md:1243-1244` is skill text
(`SKILL.md:51`, a run policy like `configuration.md:13`). One clause stays with Story 4.2: a `lab-create`
does not check that the work unit is approved (`CF413` at claim time).

### UAT

Run `2026-11-03-08` on the Tart VM `factory-lab`, harness `tests/uat/harness/story-3-7/`, six cases:
**6 PASS, 0 FAIL, 0 BLOCKED**. Every case ran `start-harness.sh fresh`, its own `## Cleanup`, and the harness
printed `home_removed=0` and `tmux_stopped=0` each time.

| Case | Result | Run folder | Observation |
| --- | --- | --- | --- |
| TC-4.1-01 | PASS | `tests/uat/run/2026-11-03-08/` | `data.state` `accepted`, `data.outcome` `Lab lab-1 opened for epic-1`; `lab.created` reads `lab-1 teyvat Liyue Keqing Ganyu 4100`, and the folder, private Channel, `Ganyu` tab and DM `request-outcome` item exist |
| TC-4.1-02 | PASS | `tests/uat/run/2026-11-03-08/` | `data.code` `CF406`; `request.refused` carries `CF406`, `0` `lab-6` lines, no `labs/lab-6/`, no new tab |
| TC-4.1-03 | PASS | `tests/uat/run/2026-11-03-08/` | `liyue` against the seeded `Liyue` refused `CF407`; `0` `lab-2` lines, no `labs/lab-2/`, `0` `Kokomi` tabs |
| TC-4.1-04 | PASS | `tests/uat/run/2026-11-03-08/` | `lab-destroy` refused `CF405` with the live state log and with the archived copy; no `lab.destroyed`, no `stop.json`, Validator pid and entry intact |
| TC-4.1-05 | PASS | `tests/uat/run/2026-11-03-08/` | destroy answered `Lab lab-1 closed`; `lab.destroyed` names `epic-1`, folder kept, `stop.json` carried `session`/`lab-destroyed` then went, `session.ended` reads `lab-destroyed`/`final_save: false`, tab and entry gone, replay `CF101` |
| TC-4.1-06 | PASS | `tests/uat/run/2026-11-03-08/` | private `lab-1-general` with its three members in the Lab folder; `work/lab-1/validator` detached at `cbeb795c…`, equal to `origin` `staging` and the work clone's `refs/remotes/origin/staging` |

Run `2026-11-03-07` is the run that found the defect: all six cases failed there, 17 of 18 failures were
case-text assertions reading a shape the design does not define (the `{"status","code","message","data"}`
envelope, the registry's missing `cwd`, D25's `labs/<lab>/agents/` path, compact JSON, a refusal list over
both records), and the eighteenth was a product defect — `lab-create` built the Validator worktree from the
work clone's stale `origin/staging` because nothing fetched it first. The cases were corrected, the product
now fetches before `worktree_add_detached`, and run `2026-11-03-08` re-proved both.
