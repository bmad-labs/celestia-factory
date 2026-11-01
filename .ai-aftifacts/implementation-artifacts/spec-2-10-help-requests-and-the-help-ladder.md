---
title: 'Story 2.10: Help Requests and the help ladder'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/help.opened.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/help.replied.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/help.moved-up.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.help-request.open.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.help-request.reply.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.help-request.move-up.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/help-escalation-states.puml'
warnings:
  - oversized
deferred:
  - summary: >-
      The `agent.help-request.move-up` error table lists no `CF102`, while the `reply` table does; the Story
      brief asks for `CF102` on an unknown id. This Story answers `CF102` on both commands.
    evidence: |-
      `03-ingress-api/rpc/agent.help-request.move-up.md` "Errors" rows: CF207, CF101, CF104, CF303, CF302,
      CF301; `agent.help-request.reply.md` has CF102 "No such Help Request".
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.help-request.move-up.md
    severity: low
  - summary: >-
      The design gives the DM "a choice to route" a `higher` step but no record that carries the route. This
      Story keeps the step's helpers as the Delivery Manager and lets the four routing Agents answer the same
      `higher` request, so the DM routes by message and the target's answer closes the step.
    evidence: |-
      `epics.md` Story 2.10 AC 4 and PRD FR-34 name the choice; `help.opened` has `step` and `helpers` only, and
      `help.replied` carries no target Agent. `may_answer` at `higher` therefore accepts the DM and the four
      routing Agents (`help_ladder.py:68`).
    location: runtime/celestia/shared/domain/rules/help_ladder.py
    severity: medium
  - summary: >-
      AC 4's "a higher Agent that is silent 5 minutes sends it back to the DM" is a new `help.opened` at
      `delivery-manager`, because `move-up`'s result schema requires `next_help_id` at every step. Story 2.12
      must replace that timeout with the Escalation (`help.moved-up.escalation_id`, no `next_help_id`).
    evidence: |-
      `README.md` Help Request table "From step `higher`, moving up means the DM opens an Escalation";
      `agent.help-request.move-up.schema.json` requires `next_help_id`. `help_ladder.py:38` maps `higher` back to
      `delivery-manager`.
    location: runtime/celestia/shared/domain/rules/help_ladder.py
    severity: medium
  - summary: >-
      Until Story 2.12 builds the Escalation, two silent steps can bounce every 5 awake minutes: the DM step
      moves to `higher`, `higher` moves back to the DM. No Agent is stuck, but the log grows.
    evidence: |-
      `NEXT_STEP` in `help_ladder.py:38`; `AdvanceHelpClocksUseCase` moves one step per loop. The DM's outlet,
      an Escalation, is Story 2.12.
    location: runtime/celestia/modules/clocks/usecases/advance_help_clocks_usecase.py
    severity: low
  - summary: >-
      A Delivery Manager, Review Lead or Operations Director request opens at `higher`, whose helper is the
      Delivery Manager. A Delivery Manager's own request therefore asks itself; its real outlet is an
      Escalation (Story 2.12).
    evidence: |-
      PRD FR-34 says only the PO and Architect start at the DM and names no start for the other shared Roles;
      `START_STEP` in `help_ladder.py:44` sends every other shared Role to `higher`.
    location: runtime/celestia/shared/domain/rules/help_ladder.py
    severity: low
  - summary: >-
      A Lab's `general` Channel is created with the Lab (Epic 4). Until it exists, or while it names no other
      Agent, the Lab's other fixed id is the helper, so `help.opened.helpers` stays non-empty (schema
      `minItems: 1`).
    evidence: |-
      `help.opened` schema `helpers` `minItems` 1; `channel.created` for a Lab is written by `celestia channel
      create` (Story 2.8) when the DM creates the Lab (Epic 4). `_partner` in `open_help_usecase.py:83`.
    location: runtime/celestia/modules/help/usecases/open_help_usecase.py
    severity: low
  - summary: >-
      `bound_agent` is now copied in `memory`, `talk` and `help`. It raises a `FactoryError` with an `ErrorCode`,
      and `shared/domain/` may import neither, so the copies stand until the error type moves down a layer.
    evidence: |-
      `modules/memory/models/requests/agent_call.py`, `modules/talk/models/requests/agent_call.py`,
      `modules/help/models/requests/agent_call.py`; `shared/domain/test_domain_imports.py` forbids the import of
      `celestia.utils`.
    location: runtime/celestia/modules/help/models/requests/agent_call.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** `celestia help-request open`, `.reply` and `.move-up` are in the command catalog and print their contracts, and the record schemas and the `help` record name exist, but the runner serves no such method: every call answers JSON-RPC "method not found". No `help` module exists, no 5-minute step clock runs, and no Role skill says when an Agent must ask. FR-34 therefore does not hold: a stuck Agent has no ladder, and the Delivery Manager is never asked.

**Approach:** a new `help` module with one controller (`agent.help-request.open`, `.reply`, `.move-up`) and one use case per entry. It writes `help.opened`, `help.replied` and `help.moved-up` through the record store, then one `inbox.item` per helper and one `WakeAgentCommand`. A pure rule module, `shared/domain/rules/help_ladder.py`, holds the steps, the helpers and the record shapes, so `clocks` can move a step without calling another module. `clocks.AdvanceHelpClocksUseCase` runs on the `loop` timer and measures each step in awake time through `ClockApi.awake_since`. Every Role skill gains one short "Ask for help" section.

## Boundaries & Constraints

**Always:** the caller's fixed id comes from its process tree, never from input (`CF207`). The five required fields are checked by the command schema and again for `looked` in the request model (`CF101` names the field). A request opens at `lab` for `lab-<n>-dev`/`lab-<n>-validator` (helpers: that Lab's `general` Channel, minus the caller), at `delivery-manager` for `po`/`architect`, and at `higher` for the other shared Roles (helper: the Delivery Manager). A moved step writes `help.moved-up` first and the next `help.opened` second, whose `parent_id` is the first request of the ladder; the next request is always written by `runner` with `runner:help-step:<previous id>`, so a clock move and a `move-up` can never open two steps. Records are committed before any item, and items before any wake. A wait reply sets the step clock to its own minutes; a sleep of the Mac moves nothing.

**Never:** a raw wall-clock timeout (only `AwakeClock`/`awake_since`); a record written by a hook; a request id from command input on a record other than the caller's own key; an `inbox.item` that copies text instead of pointing at the record; a Lab Agent answering `higher`; a second answer on a closed step; edits to `epics.md`, `sprint-status.yaml`, `designs/`, `_bmad/`, `.claude/skills/`, `.agents/skills/` or `_input/`; hand edits inside the generated command block of a Role skill.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Lab Agent asks | `lab-1-dev`, Lab 1 `general` names both Lab Agents | `help.opened` step `lab`, helpers `["lab-1-validator"]`; one `help` item; one wake | — |
| Lab Channel absent | `lab-1-dev`, no `lab-1-general` header | helpers `["lab-1-validator"]` (the Lab's other Agent) | — |
| PO asks | `po` | step `delivery-manager`, helpers `["delivery-manager"]` | — |
| Review Lead asks | `review-lead` | step `higher`, helpers `["delivery-manager"]` | — |
| Field missing | `looked: []` or an absent field | nothing written | `CF101` naming `looked` / the field |
| Same request id, same input | retry of `open` | the first `help_id`, one item, one wake | — |
| Helper answers | `lab-1-validator` on the open `lab` step | `help.replied` `answer`; the request reads `answered`; one `help-reply` item; one wake | — |
| Helper waits | `reply: wait`, `wait_minutes: 10` | request stays open; clock base = the reply time, length 10 min | — |
| Wait without minutes | `reply: wait` | nothing written | `CF101` |
| Unknown request | `help_id` matches no `help.opened` | nothing written | `CF102` |
| Not a helper | `po` answers a `lab` step, or a Lab Agent answers `higher` | nothing written | `CF201` |
| Step closed | a second new reply after an answer | nothing written | `CF302` |
| Requester moves up | `lab-1-dev` on its open `lab` request | `help.moved-up` `cannot-help` + `help.opened` at `delivery-manager`, `parent_id` the first request | — |
| Other Agent moves it | `lab-1-validator` on `lab-1-dev`'s request | nothing written | `CF303` |
| 5 awake minutes | `lab` step open, 6 awake minutes | `help.moved-up` `timeout` + the DM step, then items and wakes | — |
| Sleep covers the span | 9-minute span, 3 minutes logged asleep | nothing moves | — |
| Wait runs out | 10-minute wait, 10+ awake minutes | `help.moved-up` `wait-expired` | — |
| `higher` silent | `higher` step, 5+ awake minutes | `help.moved-up` `timeout` + `help.opened` at `delivery-manager` | — |
| Broken Lab Channel | header names only the caller | the Lab's other Agent is the helper, so the record stays valid | — |

</intent-contract>

## Code Map

**New — domain**
- `shared/domain/enums/help_step.py`, `shared/domain/enums/help_status.py` — `lab`/`delivery-manager`/`higher`; `open`/`answered`/`moved-up`.
- `shared/domain/entities/help_request.py` — one step rebuilt from its records: `status`, `is_open`, `wait_reply`, `deadline_base`, `deadline_length`, `step_expired(awake)`, `root_id`, `ask_fields()`.
- `shared/domain/rules/help_ladder.py` — `start_step`, `next_step`, `helpers_for`, `may_answer`, `requests_from` (the requester comes from the ladder's first request), `moved_up_record`, `next_open_record`, `open_record`, `step_item`, `reply_item`, `summary`, `lab_general_channel`, `lab_partner`.

**New — `help` module**
- `modules/help/help_controller.py`, `help_module.py` — the three JSON-RPC entries.
- `modules/help/models/requests/{open,reply,move_up}_help_request.py`, `agent_call.py`.
- `modules/help/models/presenters/{help_opened,help_replied,help_moved}_presenter.py` — `{help_id, step, helpers}`, `{record_id}`, `{moved_to, next_help_id}`.
- `modules/help/usecases/{open,reply,move_up}_help_usecase.py`, `usecases/__init__.py` (`USE_CASES`).

**New — clocks**
- `modules/clocks/models/requests/advance_help_clocks_request.py`.
- `modules/clocks/usecases/advance_help_clocks_usecase.py` — the `loop` entry.

**Changed**
- `modules/clocks/clocks_module.py:11`, `:18` — `timer_entries(rewake, advance_help)` adds the `loop` entry.
- `apps/runner_app.py:43`, `:393`, `:427`, `:457` — the imports, the `AdvanceHelpClocksUseCase` on `outside.clock(records)`, the `HelpController`, the RPC table.
- `apps/test_runner_app.py:195`, `:233`, `:325` — the timer entry lists and counts.
- `skills/factory-*/SKILL.md` (7) — the `## Ask for help` section, outside the generated block.

**Read-only evidence**
- `shared/domain/constants/timings.py:3` `HELP_STEP_TIME_LIMIT` = 5 minutes, already there.
- `shared/domain/apis/clock_api.py:17` `awake_since` and `types/awake_duration.py` — the awake clock, with no production caller before this Story.
- `modules/talk/usecases/post_to_channel_usecase.py:44` — the record → item → wake order this module mirrors.
- `shared/domain/rules/inbox.py:11` `inbox_log`, `:26` `unacked`.
- `shared/domain/rules/record_files.py:80` `channel_file`, `:97` `lab_of`.
- `shared/domain/rules/record_catalog.py:47` — the `help` record name and `help/requests.jsonl`, already generated.
- `shared/files/repositories/schemas/02-factory-records/help.*.schema.json` — the record schemas, already shipped.

## Tasks & Acceptance

**Execution:**
- `shared/domain/enums/` — the two help enums.
- `shared/domain/entities/help_request.py` — the step state and its clock.
- `shared/domain/rules/help_ladder.py` — steps, helpers, the record shapes, item shapes.
- `modules/help/…` — requests, presenters, three use cases, controller and module.
- `modules/clocks/…` — the request and the clock use case; register the `loop` entry.
- `apps/runner_app.py` — wire the controller and the clock on the one record store.
- `skills/factory-*/SKILL.md` — the ask section; leave the generated block.
- Tests beside each subject, plus the controller, module and clock tests and the UAT folder.

**Acceptance Criteria:**
- Given an Agent runs `celestia help-request open` with `blocked`, `tried`, `looked`, `options` and `recommendation`, then one `help.opened` opens at the caller's start step (`lab`, `delivery-manager` or `higher`) and each helper gets one `help` item and a wake; a missing or empty field is `CF101`.
- Given a helper runs `celestia help-request reply`, then an `answer` closes the step as `answered` and a `wait` with `wait_minutes` restarts the step clock at those minutes and leaves it open; only a helper of that step, or a routing Agent at `higher`, may answer.
- Given five awake minutes pass with no reply, the wait runs out, or the requester runs `celestia help-request move-up`, then the step closes as `moved-up` and a new `open` request at the next step links back with `parent_id`; a sleep of the Mac moves nothing.
- Given a request reaches `higher`, then the Delivery Manager is asked and may answer or let a routing Agent answer, and a silent `higher` step opens the Delivery Manager's step again.
- Given a Role skill, then it lists when an Agent must ask, forbids skipping a step and forbids retrying with a stronger model, and the generated command block is unchanged.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **The requester of a moved step.** The runner writes every step after the first (`help.opened` with `agent`
   `runner`, as the design's own example shows), so the record's `agent` is not the asker. `requests_from`
   walks `parent_id` to the ladder's first request and takes its `agent`, so ownership, the reply item and
   `CF303` all see the Agent that asked.
2. **The bounce from `higher`.** `move-up`'s result schema needs `next_help_id` at every step, and
   `help.moved-up.next_help_id` is absent only when the DM escalates. Until Story 2.12, a `higher` step that
   runs out opens `delivery-manager` again with `parent_id` the `higher` request: the Delivery Manager gets the
   request back, which is what AC 4 asks for.
3. **Routing has no record.** `help.opened` holds `step` and `helpers`, `help.replied` holds no target. At
   `higher` the helper is the Delivery Manager, and the four routing Agents may answer the same step while it
   is open, so the DM routes by message and the target's answer closes it. The 5-minute clock covers both
   halves of that turn.
4. **The clock base.** A step's clock starts at the `help.opened` time, or at the newest `wait` reply: the
   record doc says a wait "resets the step limit to N minutes", so the base is the wait, not the open.
5. **The item's `ref`.** A step's `help` item points at the new step's `help.opened` id, the record whose work
   waits; a `help-reply` item points at the request id, as `inbox.item.md`'s example shows. Neither copies text.
6. **Idempotency.** `open` leans on the record store. `reply` and `move-up` look their request id up first and
   return the first answer even though the request is closed by then, so a cut call can be retried; a reused id
   with other input is `CF104`, and the next step's `runner:help-step:<id>` key stops a double open.
7. **A Lab without its Channel.** Epic 4 creates the Lab's `general` Channel. Until then, or if the Channel
   names no other Agent, the Lab's other fixed id is the helper, so `helpers` is never empty (the schema
   requires one) and the request is never silent from the start.
8. **The `higher` start.** FR-34 names the start step of the PO and the Architect only. The Delivery Manager,
   Review Lead and Operations Director start at `higher`; their own outlet is an Escalation (Story 2.12).

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no drift

**UAT:** `tests/uat/testcases/TC-2.10-*.md`, run folder `tests/uat/run/2026-11-01-14`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 660 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 2014 passed in 10.75s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: exit 0, no output

**UAT (2026-11-01, `tests/uat/run/2026-11-01-14`):**
- TC-2.10-01 PASS: the five fields opened at `lab` with helper `lab-1-validator`, one `help` item pointing at
  the request and a wake attempt; `looked: []` was `CF101` and wrote nothing.
- TC-2.10-02 PASS: PO and Architect opened at `delivery-manager`, the Review Lead at `higher`.
- TC-2.10-03 PASS: the answer closed the step as `answered`, and the requester got one `help-reply` item and
  a wake attempt.
- TC-2.10-04 PASS: the wait reply kept the request open with `wait_minutes` 10 and the item named 10 minutes;
  a wait without minutes was `CF101`.
- TC-2.10-05 PASS: the `loop` moved the two requests with six awake minutes, and left the one behind a logged
  three-minute sleep and the one with a 30-minute wait open.
- TC-2.10-06 PASS: `move-up` wrote `cannot-help` and the DM step with `parent_id` the first request; `CF302`,
  `CF102` and `CF303` each wrote nothing.
- TC-2.10-07 PASS: a `higher` request asked the DM, the DM and then the Architect answered, a Lab Agent was
  `CF201`, and the silent `higher` request came back to the DM.
- TC-2.10-08 PASS: all seven skills hold the ask section; the renderer's `--check` exited 0.
- TC-2.10-09 BLOCKED: needs a Factory-launched Claude Code session, the User's GitHub App, keychain and product
  repo.

**Tests added (49 functions):**
- `shared/domain/entities/test_help_request.py` (7): status from the records, the five-minute step, a wait
  reply's minutes, awake-time expiry, the root id, the fields carried to the next step.
- `shared/domain/rules/test_help_ladder.py` (14): the start steps, the next steps, the helpers, who may
  answer, grouping and the requester through `parent_id`, the moved and opened records, the items, the
  summary cut, the Lab Channel name and partner.
- `modules/help/usecases/test_open_help_usecase.py` (8): the Lab step and its item, record-before-item-
  before-wake, the DM and `higher` steps, the Lab fallback, an empty `looked`, a retry, an unbound caller.
- `modules/help/usecases/test_reply_help_usecase.py` (8): the answer, the wait, an unknown id, a stranger, a
  closed request, a retry, a reused id with other words, a routing Agent at `higher`.
- `modules/help/usecases/test_move_up_help_usecase.py` (8): the DM step and its item, the root `parent_id`
  after two moves, the `higher` bounce, `CF303`, `CF302`, `CF102`, a retry, a reused id for another request.
- `modules/help/test_help_controller.py` (3) and `test_help_module.py` (2): the response shapes, the method
  list, the User refused with `CF207`.
- `modules/clocks/usecases/test_advance_help_clocks_usecase.py` (9): not yet due, the move at five awake
  minutes, sleep skipped, the wait base, `wait-expired`, an answered request, the `higher` bounce, record
  order, a wake that finds no handler.
- `modules/clocks/test_clocks_module.py` (3, one changed): the two timers and their entries.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the leader
reviews the diff and commits.

Summary: the help ladder now runs. `celestia help-request open` writes one `help.opened` at the caller's start
step, gives each helper a `help` inbox item and a wake; `.reply` closes the step as `answered` or restarts its
clock at the helper's minutes; `.move-up` and the `loop` timer close a step as `moved-up` and open the next one,
linked by `parent_id` to the first request. `AdvanceHelpClocksUseCase` measures every step in awake time through
`ClockApi.awake_since`, the first production caller of `AwakeDuration`. Every Role skill gains one short
section: when to ask, never skip a step, never retry with a stronger model.

Files changed:
- `runtime/celestia/shared/domain/enums/help_step.py`, `help_status.py` — new.
- `runtime/celestia/shared/domain/entities/help_request.py` — new: one step and its clock.
- `runtime/celestia/shared/domain/rules/help_ladder.py` — new: steps, helpers and record shapes.
- `runtime/celestia/modules/help/` — new module: controller, module, three requests, three presenters, three
  use cases, `agent_call`, `USE_CASES`.
- `runtime/celestia/modules/clocks/models/requests/advance_help_clocks_request.py`,
  `usecases/advance_help_clocks_usecase.py` — new.
- `runtime/celestia/modules/clocks/clocks_module.py:11`, `:18` — the `loop` entry.
- `runtime/celestia/apps/runner_app.py:43`, `:393`, `:427`, `:457` — the wiring.
- `runtime/celestia/apps/test_runner_app.py:195`, `:233`, `:325` — the timer lists.
- `skills/factory-*/SKILL.md` (7) — the `## Ask for help` section.
- `runtime/celestia/**/test_*.py` — 49 test functions beside their subjects.
- `tests/uat/` — nine cases, the plan rows, the harness rows, the run in `2026-11-01-14`.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the smells read
on the diff are in the Review Triage Log.

Residual risks: routing leaves no record of its own (deferred, medium); `higher` bounces to the DM until Story
2.12's Escalation (deferred, medium); a DM's own request asks itself (deferred, low); the `move-up` error table
omits `CF102` (deferred, low); a Lab without its Channel falls back to its other Agent (deferred, low);
`bound_agent` is a third copy (deferred, low). A real Agent's routing turn remains the User's UAT (TC-2.10-09).

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 4 findings — high 0, medium 0, low 4, false 0, maybe-false 0, accepted 4
- findings:
  - `[accepted]` **Duplicated Code:** the open, move-up and clock paths each write items then wake their
    helpers, in three places. `DrainSpoolUseCase` is the only use case that calls another (D18), and the three
    callers live in two modules, so each keeps its own short loop over `help_ladder`'s own record builders.
  - `[accepted]` **Long Parameter List:** `moved_up_record` takes the request, reason, writer, next id, time and
    request id. Each is a different value from a different caller; a wrapper object would hide the caller's
    own request-id key, which is what makes a retry idempotent.
  - `[accepted]` **Primitive Obsession:** the agent ids, step and reason stay `str`/`StrEnum` values, as the
    canon records and every other module keep them.
  - `[accepted]` **Speculative Generality:** `next_open_record` sets no `escalation_id`, and `open_record` takes
    no `parent_id`: the Escalation branch is Story 2.12's, and guessing its shape now would fix a contract
    before its Story.
