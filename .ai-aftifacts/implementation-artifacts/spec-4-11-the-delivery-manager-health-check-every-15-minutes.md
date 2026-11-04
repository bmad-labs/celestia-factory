---
title: '4.11 Delivery Manager health check every 15 minutes'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'aa92f3a191b8386a04e8eaf45d65c256c2be3b62'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/health.digest.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** nothing watches the Factory between Agent turns. A claim whose dispatch keeps failing, a Dev that ends turns without committing, a crashed park and a failing `staging` stay invisible until the User looks, and `registry/health.json` problems such as `sync:main-staging` reach only `celestia status` (FR-27). `modules.md:99` names `RunHealthDigestUseCase`; no code exists.

**Approach:** `RunHealthDigestUseCase` on the `loop` timer runs only when 15 awake minutes passed since the newest `health.digest` record, runs five checks, and writes one `health.digest`. On a problem new since the previous digest it writes one `health` `inbox.item` to the Delivery Manager and rings it once. The DM skill says what the item means.

## Boundaries & Constraints

**Always:** the record is the clock (AD-12 `:365`): no process timer, no timer in an Agent; elapsed time is `ClockApi.awake_since` from the record's `time`, so a sleep is skipped. One digest, one record; one problem set, one item and one wake per new problem. `ok` is true only when `problems` is empty. Problems dedupe by `(check, subject)`. A stall is `HEALTH_STALL_WINDOW = 30 min` of no new record, for `stuck-lab` and `stale-claim`. An item and a wake go out only for a problem that is new since the previous digest; a problem that persists rides its unacked item, which `RewakeInboxesUseCase` re-rings every tick. The runner is the writer; a check reads records or a read-only API and writes nothing. A check that cannot read its input reports a `health-problem` naming the input and the error; the digest still lands. `shared/domain/rules/` stays standard library only.

**Never:** no item and no wake when clean. No `dependency-changed` guess before Story 6.6: the check answers empty (G25). No new `CFxxx` and no new command: `celestia records tail --record health` already reads the digest. No write to `registry/health.json`; the digest reports those problems, it does not open or close them. No `blocked-session` or `hung-session` check: the AC names five.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| DUE | 15 awake min since the newest digest | One record; five checks ran | N/A |
| NOT_DUE | 14 awake min since it | No record, no GitHub call | N/A |
| NO_RECORD | No `health.digest` yet | One record | N/A |
| SLEEP | 40 wall min, 30 logged `runner.sleep` | Not due | N/A |
| CLEAN | Every check empty | `ok: true`, no item, no wake | N/A |
| PROBLEM | One check reports, no previous digest | One `health` item to the DM, one wake | A failed wake leaves the item for the tick |
| REPEAT | Same `(check, subject)` as the previous digest | Recorded again, `ok: false`; no second item, no second wake | The unacked item is re-rung by the tick |
| NEW | A problem absent from the previous digest | Recorded; one item and one wake for that problem | A failed wake leaves the item for the tick |
| DUPLICATE | Same `(check, subject)` twice | One problem in the record | N/A |
| NO_STAGING | `origin/staging` does not resolve | No `staging-failing`; digest still writes | N/A |
| GITHUB_FAILS | `check_runs` raises `CF501` | No `staging-failing`; digest still writes | Logged warning |
| REGISTRY_UNREADABLE | `registry.sessions()` raises | No `stale-claim`; digest still writes | Logged warning |

</frozen-after-approval>

## Open Questions

None. The stall window is 30 minutes; a problem writes one item and one wake only when it is new since
the previous digest (Design Notes).

## Code Map

- `shared/domain/rules/health_digest.py` -- NEW: the five checks and the record builders, pure.
- `modules/clocks/usecases/advance_help_clocks_usecase.py:33-60,88-99` -- the `loop` shape: `clock.now()`, `awake_since`, `ClockResponse(tuple(woken))`, item then wake in `try/except`.
- `modules/delivery/usecases/read_build_result_usecase.py:257-273` -- `_ring` to copy: `Record.create(RUNNER, ITEM, id, {"to","item","ref","summary"}, now)`, `append(inbox_log(DM), item)`, one wake; a failed wake logs.
- `shared/domain/rules/inbox.py:9-24` -- `ITEM`, `inbox_log`, `summary`. `inbox.item.md:26` already lists `health`.
- `shared/domain/rules/lab_slot.py:24-27` -- `live_labs(records)`: reuse, do not re-derive.
- `shared/domain/rules/live_session.py:29-49` -- `live_dev_session(sessions, story_id, f"{lab_id}-dev", locks, process)`.
- `shared/domain/entities/run.py:64-100` -- `Run.from_records`, `run.running()` (excludes `parked`, `merged`).
- `shared/domain/rules/record_files.py:33-49` -- `record_source("health")` = `health.jsonl`, `("labs")` = `labs.jsonl`.
- `shared/domain/rules/record_catalog.py:119-123` -- the `health` row exists, so `records tail --record health` needs no change.
- `shared/domain/apis/github_api.py:80-82` -- `check_runs(sha)`; `types/github_objects.py:50-55` gives `name`, `status`, `conclusion`, where `None` is unfinished, not failed.
- `shared/domain/repositories/health_problem_repository.py:7-18` -- `problems() -> list[HealthProblem]` (`key`, `message`, `since`).
- `modules/story/usecases/set_run_state_usecase.py:268` -- `git.ref_sha(gate, REMOTE_STAGING_BRANCH)`: the staging SHA, `None` when unresolved; the digest fetches the gate first, because no Story merge moves the local ref.
- `modules/delivery/commands/handlers/sync_staging_handler.py:96-97` -- `with_token(app_token, lambda token: git.fetch(gate, token))`: the guarded fetch to copy.
- `modules/clocks/clocks_module.py:19-29` -- `timer_entries(...)`; add one parameter and one `loop` entry.
- `apps/runner_app.py:503-507` -- where the clocks entries are built (`health` at `:370`, clock at `:464`).
- `apps/test_runner_app.py:294` (`[7, 8, 0]`) and `:426-443` (entry names) -- the two assertions the new entry changes.
- `modules/help/usecases/fakes.py:21-40` -- `FakeClock`, `FakeGitHub`; `modules/publishing/usecases/fakes.py:32-46` -- `FakeGit(refs=...)` answers `ref_sha`.
- `shared/files/repositories/po_skill_section.py:8-21` -- `section(heading, skill)`, the skill-test helper.
- `skills/factory-delivery-manager/SKILL.md:139-156` -- insert `## Health digest` after `## Park a waiting Story`; keep `<!-- commands:start -->`.
- Do not change `ReconcileRunsUseCase`, `ReadBuildResultUseCase`, `HealthProblemRepository` or `Timer`.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/constants/timings.py` -- add `HEALTH_STALL_WINDOW = timedelta(minutes=30)`; the comment names the mechanism and the measurement: two digest periods so one long Dev turn clears, 15 min is the digest period itself, 45 min is too late for a stuck Lab -- the design gives no value.
- [x] `shared/domain/rules/health_digest.py` -- NEW: `Problem(check, subject, detail)`; `stuck_labs`, `stale_claims` (both take the clock and measure `awake_since`), `failing_checks`, `recorded_problems`, `dependency_changed` (answers `()`), `dedupe`, `new_problems(previous, current, held)`, `last_digest`, `digest_due`, `digest_record`, `digest_item`.
- [x] `modules/clocks/models/requests/run_health_digest_request.py` -- NEW: empty frozen request; the `loop` timer takes no field.
- [x] `modules/clocks/usecases/run_health_digest_usecase.py` -- NEW: gate on `awake_since(last.time)`; gather open Labs, run logs, sessions, staging SHA, `check_runs`, `health.problems()`, each read in its own `try/except (FactoryError, OSError, KeyError, ValueError)` that logs and adds one `health-problem` naming the input; append the item guarded, then the record; one wake for `new_problems(previous, problems, held)` only, never for a problem whose item is still unacked.
- [x] `modules/clocks/clocks_module.py` + `test_clocks_module.py` -- `timer_entries` takes the use case and maps `clocks.health-digest` in `loop` -- `modules.md:99` gives the digest to `clocks`.
- [x] `apps/runner_app.py` -- build `RunHealthDigestUseCase` beside `advance_help` and pass it -- one composition root, constructor injection (D18).
- [x] `apps/test_runner_app.py` -- `[7, 9, 0]` and `clocks.health-digest` in the name list.
- [x] `modules/help/usecases/fakes.py` -- `FakeClock` gains an optional `awake_by_moment` map falling back to `awake` -- one digest asks awake time for the digest and for each run.
- [x] `shared/domain/rules/test_health_digest.py` -- NEW: table fixtures per check (Lab idle at 29 and 30 awake min, a run old in wall time but young awake, parked skipped, claimed with no session, parked with a live one, failing/unfinished/passing run, a `health.json` problem, `dependency-changed` empty, dedupe, `new_problems` for a new, a persisting held, a persisting acked and a cleared problem, `ok` from an empty list, `digest_due` at 14 and 15 min, two passes in one minute get different ids).
- [x] `modules/clocks/usecases/test_run_health_digest_usecase.py` -- NEW: not due writes nothing and calls no GitHub; due writes one record; clean writes `ok: true` with no item and no wake; one new problem writes one item and one wake; a problem whose item is unacked writes the record but no second item and no second wake; an acked persisting problem writes a new item and wake; a building run past the awake window with a live Dev writes `stuck-lab`; a failed check writes `staging-failing`; an unreadable registry, labs, health log, staging ref, fetch or GitHub still lands a digest with a `health-problem` naming it; a run record with no `time` is skipped; a failed item write leaves no record; a second pass in one minute wakes nobody; the record validates against `P_HEALTH`.
- [x] `shared/files/repositories/test_health_digest_skill.py` -- NEW: the DM skill names `celestia records tail --record health`, the three answers, the new-problem-only rule and the no-reply rule -- the skill text is the AC 2 deliverable.
- [x] `skills/factory-delivery-manager/SKILL.md` -- `## Health digest`: a `health` item means the runner found a new problem; read the digest by `ref`; a problem that persists rides its unacked item, which the tick re-rings, so expect no new item each digest; fix what you can, ask the PO Agent for Stories, open one Escalation only when you cannot fix it.

**Acceptance Criteria:**
- Given 15 awake minutes passed since the newest digest record, when `loop` runs the digest, then one `health.digest` names a stuck Lab, a stale claim, a failing `staging` and every `registry/health.json` problem, and `dependency-changed` is empty.
- Given the digest found a new problem, when it writes, then the DM has one `health` `inbox.item` naming the digest record and is woken once.
- Given the digest found the same problem as the previous digest, when it writes, then the record still lists it with `ok: false`, and no second item and no second wake are written.
- Given the digest found nothing, when it writes, then `ok` is true and no item and no wake are written.
- Given the Mac slept through the window, when `loop` runs, then the digest is not due until 15 awake minutes passed.

## Implementation Notes

## Spec Change Log

- **Review round 1 (2026-11-04): reported read faults.** User decision: B4 wins. The frozen Boundaries
  line now reads "A check that cannot read its input reports a `health-problem` naming the input and the
  error; the digest still lands." The check answers no finding for the failed read and nothing raises, but
  the digest adds one `health-problem` naming the unreadable input and its error, so the Delivery Manager
  hears of a fault the timer would otherwise hide. Reason: a silent `ok: true` hides a broken Factory, and
  the timer's own `timer:clocks.health-digest` problem never opens on a read. Design Note "Why a check that
  cannot read reports nothing" was replaced by "Why an unreadable input is a reported problem".
- **Review round 1 (2026-11-04): stall window in awake time.** `stuck_labs` and `stale_claims` take the
  clock, not `now`, and measure `awake_since` the run log's newest record, so a sleep over 30 minutes does
  not report every live Lab as stuck.

## Review Triage Log

## Design Notes

- **Why `stale-claim` and `stuck-lab` split this way.** `ReconcileRunsUseCase:74-105` re-dispatches `claimed` and `building` runs with no live Dev every minute, so a `claimed` run past the window is one the dispatch keeps refusing (`deferred-work.md:156`). A `building` run with a live Dev that writes nothing has no retry: `stuck-lab` (`:237`). A `parked` run whose Dev still lives is `stale-claim`: the record says parked, the process says building (`:253`).
- **Why an unreadable input is a reported problem.** The timer's own `timer:clocks.health-digest` problem only opens after three failed runs, and a run does not fail on a read: the digest lands and the 15-minute clock moves. So a `registry/sessions.json`, `labs.jsonl`, `origin/staging`, GitHub or `registry/health.json` read that keeps failing would stay invisible forever. The digest adds one `health-problem` whose subject is the input, so the Delivery Manager hears of it and the record still lands. The check answers no finding for the failed read: a failed read never raises out of the digest.
- **Why the item is written before the record, and guarded.** A digest record makes every problem it names "not new", so a crash or `CF301` between the record and the item would leave a problem with no item and no later wake. The item goes first; if it does not write, no record lands and the next digest retries the same problem.
- **Why a persisting problem is new again after an ack.** A problem rides its unacked item, which `RewakeInboxesUseCase` re-rings every tick. Once the Delivery Manager acks that item the problem has no messenger, so `new_problems` counts a problem as new when the previous digest did not name it **or** no unacked `health` item names the digest that did. The item's `ref` is the digest record, so the inbox says which digest is still held.
- **Why the digest request id carries microseconds.** Two passes can read the same previous digest in one minute. A minute-granular key with a differing problem set is refused as `CF104` and that digest is lost; microseconds give each pass its own idempotency key.
- **Why the stall window is 30 minutes.** `HEALTH_DIGEST_INTERVAL` is 15 min (`timings.py:12`), so the window is exactly two digest periods. A Dev turn can outlast one period with no fault: a build plus an App Validator run easily crosses 15 min, and a 15-minute window would raise a false `stuck-lab` or `stale-claim` at the first digest after a long turn. 45 min is too late: a genuinely stuck Lab would burn three periods before the DM hears, half of a working hour. 30 min lets one long turn clear and still catches a real stall at the second digest. The window is measured with `ClockApi.awake_since` (`clock_api.py:18`), so a sleep adds nothing.
- **Why only a new problem writes an item.** `RewakeInboxesUseCase` re-rings every unacked item older than one tick (`rewake_inboxes_usecase.py:19-39`, `INBOX_REWAKE_AGE = RUNNER_TICK_INTERVAL` at `timings.py:41`). A persisting problem already holds the DM's attention through its unacked item, so a second item and a second wake each 15 min would only duplicate it. The digest still records every problem, so `ok` stays false and the history is complete; `new_problems(previous, problems)` decides the item set by `(check, subject)`.

## Verification

**Commands (2026-11-04, `feat/4-11-health-digest`, review round 1):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `920 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- `3967 passed`, 70 more than the 3897 baseline, no failures.
- `node --test "installer/**/test_*.mjs"` -- `tests 36, pass 36, fail 0`, unchanged.

**Manual checks (if no CLI):**
- `P_HEALTH.schema.json` in `designs/` equals the copy in `shared/files/repositories/schemas/02-factory-records/` (`diff` prints nothing).
- `record_catalog.py:119-123` holds `health`, so the DM reads the digest with no new command.

### UAT

Run `tests/uat/run/2026-11-04-14/` on the VM `factory-lab`, headless: 3 PASS, 0 FAIL, 1 BLOCKED; 22 of 22 checks passed. No product defect. No real Claude Code turn ran and no real GitHub, product repo or User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.11-01 | PASS | `tests/uat/run/2026-11-04-14/` | Two digests; the newest is `ok:false` with `stale-claim 4-11`, one `health` item's `ref` is that digest id, and the DM bell holds one wake line (8/8) |
| TC-4.11-02 | PASS | `tests/uat/run/2026-11-04-14/` | Two digests; the newest is `ok:true problems:[]`, no `health` item was written and no `delivery-manager.bell` file exists (7/7) |
| TC-4.11-03 | PASS | `tests/uat/run/2026-11-04-14/` | The newest digest carries `health-problem sync:main-staging`, one item and one wake went out, and `registry/health.json` still holds `sync:main-staging` (7/7) |
| TC-4.11-04 | BLOCKED | `tests/uat/run/2026-11-04-14/` | The guest cannot sleep: `pmset sleepnow` is refused and `tart suspend` cold-boots, so no sleep can age the digest |

To close TC-4.11-04 the User runs it on a Mac that can sleep, because the guest cannot (`AGENTS.md` §15 "Known limits").

**AC coverage:** AC 1 by TC-4.11-01 for `stale-claim` and by TC-4.11-03 for a `registry/health.json` problem; `stuck-lab` and `failing-checks` have unit proof only. AC 2 and AC 3 by TC-4.11-01. AC 4 by TC-4.11-02. AC 5 has unit proof only: `test_should_be_due_only_after_one_digest_period_of_awake_time` at 14 and 15 min, and `test_should_not_be_due_when_a_logged_sleep_covers_the_window`, because TC-4.11-04 is BLOCKED.

**Gap:** `dependency-changed` answers empty (`health_digest.dependency_changed`) until Story 6.6 builds the drift list (G25, `epic-4-context.md:570`), so AC 1's "`dependency-changed` is empty" clause holds by construction, not by a reading.

## Deferred

- `dependency-changed` answers empty until Story 6.6 builds the drift list. Blocker: Story 6.6 (G25, `epic-4-context.md:570`).
- `HEALTH_STALL_WINDOW` has no row in `configuration.md:75-100` and no clause in `modules.md:99`. Blocker: the design package, for `bmad-correct-course`.
- `GitHubApi.check_runs` is in code (`github_api.py:80`) and `04-egress-api/github.md:36`, not in `shared-domain.md:123`. Blocker: the design package.
- A destroyed Lab whose App Validator session never ends stays unreported: it needs a `hung-session` or `blocked-session` check the AC does not name. Blocker: an AC that names those two.
- The design names no `registry/health.json` document: `06-data-modeling/registry-health.jsonc` does not exist and `shared-domain.md:109` names the file only. Blocker: the design package.
- The `health.digest.md` example shows `request_id: runner:health:2026-11-02T09:15`; the code writes microseconds so two passes in one minute do not share a key. Blocker: the design package, for `bmad-correct-course`.
- A read fault is reported once per digest; a fault that clears removes it, but `registry/health.json` gets no entry for it, so `celestia status` does not show it. Blocker: an AC that names it.

## UAT cases

- `tests/uat/testcases/TC-4.11-01-the-digest-names-a-stale-claim.md` -- Given a Story claimed 35 minutes ago with no Dev Agent session and a digest record 20 minutes old, when one `loop` runs, then `health.jsonl` holds one new digest with a `stale-claim` problem, the DM has one `health` item, and its pane shows the wake.
- `tests/uat/testcases/TC-4.11-02-a-clean-digest-wakes-nobody.md` -- Given a Factory with nothing wrong and a digest record 20 minutes old, when one `loop` runs, then the new digest has `ok: true`, and the DM has no new item and an unchanged pane.
- `tests/uat/testcases/TC-4.11-03-a-health-problem-reaches-the-digest.md` -- Given `registry/health.json` holds `sync:main-staging`, when the digest runs, then the record carries one `health-problem` with that subject, one item and one wake.
- `tests/uat/testcases/TC-4.11-04-sleep-does-not-age-the-digest.md` -- BLOCKED: the guest cannot sleep (`pmset sleepnow` is refused, `tart suspend` cold-boots), so the awake-time skip has unit proof only.
