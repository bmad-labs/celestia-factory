---
title: 'Story 2.12: Escalations the User understands in 30 seconds'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/escalation.opened.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/escalation.answered.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/escalation.default-used.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/escalation.closed.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/decision.recorded.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.escalation.open.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/help-escalation-states.puml'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
deferred:
  - summary: >-
      `help.moved-up.escalation_id` is never written: the clock closes a `higher` step with no next step and
      tells the DM to open the Escalation, but the Escalation's `help_id` is the only link. The moved-up
      writer list is runner or requester, and the DM's Escalation open would be a third writer.
    evidence: |-
      `02-factory-records/help.moved-up.md` names `escalation_id` "The Escalation that replaced the step after
      higher"; `help_ladder.moved_up_record` takes `next_help_id` only, and `OpenEscalationUseCase` records
      `help_id` on the Escalation instead.
    location: runtime/celestia/modules/clocks/usecases/advance_help_clocks_usecase.py
    severity: low
  - summary: >-
      `celestia help-request move-up` at step `higher` still opens the Delivery Manager's step again. The
      clock's silence-to-Escalation path replaced the bounce, but the command cannot: its result schema
      requires `next_help_id` at every step.
    evidence: |-
      `03-ingress-api/rpc/agent.help-request.move-up.md` "Result" requires `next_help_id`; `NEXT_STEP` in
      `help_ladder.py` keeps `higher` → `delivery-manager` for that command.
    location: runtime/celestia/shared/domain/rules/help_ladder.py
    severity: medium
  - summary: >-
      The User does not see a comment on the issue when a safe default is used. `escalation.default-used.md`
      says "the User sees the comment on the issue", but `github.md` has no row for it and the runner has no
      Agent header or marker rule for its own comment.
    evidence: |-
      `02-factory-records/escalation.default-used.md` "Read by"; `04-egress-api/github.md` "Commands" lists
      no default comment; `github_writes.body_for` requires an Agent display name and Role.
    location: runtime/celestia/modules/clocks/usecases/apply_escalation_deadlines_usecase.py
    severity: medium
  - summary: >-
      A retry that heals a missing `escalation.opened` recomputes the deadline from the retry's clock, while
      the issue body still shows the first deadline. The drift is the runner's downtime between the issue and
      the record.
    evidence: |-
      `OpenEscalationUseCase` builds the ask at the start of the call and writes it after `find_issue`; the
      issue body cannot be re-read as a deadline.
    location: runtime/celestia/modules/help/usecases/open_escalation_usecase.py
    severity: low
  - summary: >-
      The command's error table omits `CF102` and `CF302`, which the close path answers for an unknown id and
      for an Escalation still `open`.
    evidence: |-
      `03-ingress-api/rpc/agent.escalation.open.md` "Errors" lists CF207, CF101, CF104, CF201, CF303, CF501,
      CF502, CF301; `README.md` "Escalation" allows `closed` only from `answered` or `default-used`.
    location: runtime/celestia/modules/help/usecases/close_escalation_usecase.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** no Agent can ask the User anything. The `agent.escalation.open` method is in the command catalog
and the three Roles list it, but the runner answers "method not found"; `escalation.*` has no writer; nothing
opens the GitHub issue FR-17 describes; no clock uses a safe default; and a budget-guard day tells every Agent
to finish its step but never asks the User whether to raise the budget.

**Approach:** a `shared/domain/rules/escalation.py` with the ask, the issue body, the title cut, the deadline
and the three record shapes; an `Escalation` entity rebuilt from `escalations.jsonl`; `OpenEscalationUseCase`
and `CloseEscalationUseCase` in `help` over the existing `GitHubApi` port, with `close_issue` added to it; an
`ApplyEscalationDeadlinesUseCase` in `clocks` on the `loop` timer, which uses a safe default, tells the opener
in its inbox and rings it. The clock's `higher` step no longer bounces to the DM: it closes with no next step
and asks the DM to open the Escalation. `SumMetersUseCase` gives the DM one notice for each guard day. Every
Role skill gains the same writing rules, and the three Escalation Roles gain the ask rules.

## Boundaries & Constraints

**Always:** the opener is the caller's bound fixed id (AD-2); only the DM, Review Lead and Operations Director
may open or close (`CF201`), and a process outside a session is `CF207`. The issue is opened and closed
through `GitHubApi` with label `factory:escalation`, the User as assignee, and the body marker and key of
`github_writes`. `escalation.opened` is written after the issue exists; a retry with the same request id
returns the first answer, and a found issue is adopted with the record written. The deadline is awake time and
24 h unless `deadline_hours` says otherwise. `escalation.default-used` is written only when `default_safe` is
true, and the opener is told and rung after the record. Led by the design: `escalation.closed` only from
`answered` or `default-used`, by the opener (`CF303`).

**Never:** a second `gh` adapter; a GitHub call before `CF207`, `CF104` or `CF201`; a record before the issue;
a default on an unsafe Escalation; a wake before its record or item; edits to `epics.md`, `sprint-status.yaml`,
`designs/`, `_bmad/`, `.claude/skills/`, `.agents/skills/` or `_input/`; a hand edit inside the generated
command block of a Role skill.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| DM opens a rescue | the FR-17 fields, `deadline_hours: 6` | one issue, the FR-17 body, `escalation.opened` | — |
| Question of 299 characters | schema allows 300 | title 120 characters, ending `…` | — |
| Same request id again | same words | the first issue and deadline | — |
| Same request id, other words | changed question | nothing written | `CF104` |
| Issue exists, record lost | the key is in the body | the issue is adopted, the record written | — |
| A Dev Agent opens one | `lab-1-dev` | nothing on GitHub | `CF201` |
| A shell outside a session | no registry pid | nothing | `CF207` |
| Silver review without sha | `escalation_kind: silver-review` | nothing | `CF101` (schema) |
| Close an answered one | `close`, `outcome` | `gh issue close`, `escalation.closed` | — |
| Close twice, same request id | the same call | the first answer, no second close | — |
| Another Agent closes it | `operations-director` | nothing | `CF303` |
| Close an unanswered one | state `open` | nothing | `CF302` |
| Close an unknown id | a uuid no record holds | nothing | `CF102` |
| Deadline passes, safe | 24 awake hours | `escalation.default-used`, one notice, one wake | — |
| Deadline passes while asleep | 30 h wall, 10 h awake | nothing; stays open | — |
| Deadline passes, unsafe | `default_safe: false` | nothing; stays open | — |
| Loop runs again | the default already used | nothing new | — |
| `higher` step runs out | 5 awake minutes | `help.moved-up`, no next step, DM notice | — |
| Guard day | 100 % or a plan window | one DM notice per day; the DM asks once | — |
| `gh` refused or slow | 401, rate limit, timeout | 2.11's answers, unchanged | `CF501`, `CF502` |

</intent-contract>

## Code Map

**New — domain**
- `shared/domain/enums/escalation_kind.py` — `EscalationKind`: `decision`, `rescue`, `silver-review`.
- `shared/domain/enums/escalation_status.py` — `EscalationStatus`: `open`, `answered`, `default-used`, `closed`.
- `shared/domain/entities/escalation.py` — `Escalation.of`, `status`, `is_open`, `deadline_expired`.
- `shared/domain/rules/escalation.py` — `EscalationAsk` (`title`, `body`), `may_escalate`, `deadline_after`,
  `deadline_text`, `issue_url`, `ask_fields`, `opened_record`, `default_used_record`, `closed_record`,
  `same_ask`, `escalations_from`, `ESCALATION_LOG`, `ESCALATION_LABEL`, `QUESTION_TITLE_LIMIT`.

**New — `help` module**
- `models/requests/open_escalation_request.py`, `close_escalation_request.py`,
  `models/presenters/escalation_presenter.py`.
- `usecases/open_escalation_usecase.py`, `usecases/close_escalation_usecase.py`.

**New — `clocks` module**
- `models/requests/apply_escalation_deadlines_request.py`,
  `usecases/apply_escalation_deadlines_usecase.py`.

**New — tests and UAT**
- `shared/domain/entities/test_escalation.py`, `shared/domain/rules/test_escalation.py`,
  `modules/help/usecases/test_open_escalation_usecase.py`,
  `modules/help/usecases/test_close_escalation_usecase.py`,
  `modules/clocks/usecases/test_apply_escalation_deadlines_usecase.py`.
- `tests/uat/testcases/TC-2.12-01` … `TC-2.12-07`, the run in `tests/uat/run/2026-11-01-16/`.

**Changed**
- `shared/domain/apis/github_api.py` — `close_issue`.
- `shared/api/impl/github_gh_api.py` — `close_issue`: `gh issue close <n> --reason completed`.
- `shared/domain/rules/github_writes.py:70` — `display_name_of` moved here, for `help` and `github_writes`.
- `shared/domain/rules/inbox.py:11` — `summary` moved here, for `help`, `clocks` and the escalation clock.
- `shared/domain/rules/help_ladder.py` — the `summary` import replaces its own copy.
- `shared/domain/rules/status_summary.py:51` — `open_escalations` on the attention line.
- `modules/help/models/requests/agent_call.py:15` — `bound_caller`.
- `modules/help/help_controller.py` — `agent_escalation_open` dispatches on `close`; the two use cases.
- `modules/help/help_module.py` — the `agent.escalation.open` entry.
- `modules/clocks/clocks_module.py` — the `clocks.apply-escalation-deadlines` loop entry.
- `modules/clocks/usecases/advance_help_clocks_usecase.py` — `_escalate` and `_wake`.
- `modules/metering/usecases/sum_meters_usecase.py:93`, `:250` — `_notice_guard`; `notices.send_notice`.
- `modules/control/usecases/get_status_usecase.py:24`, `:63` — the records store and the open count.
- `apps/runner_app.py:23`, `:56`, `:412`, `:451`, `:636` — the clock, the two use cases, the status store.
- `skills/factory-*/SKILL.md` — `## Write to the User` (7), `## Ask the User` (3), the DM's `higher` sentence.

**Read-only evidence**
- `modules/github_writes/usecases/open_issue_usecase.py` — the lookup, the assignee and the marker 2.11 set.
- `shared/domain/rules/github_writes.py:41` `body_for` — the header and marker the Escalation reuses.
- `modules/clocks/usecases/advance_help_clocks_usecase.py` — the clock shape the deadline clock follows.
- `shared/api/impl/system_clock_api.py:25` — `awake_since` reads the sleep log.
- `modules/metering/usecases/notices.py` — the one-notice-per-day rule.

## Tasks & Acceptance

**Execution:**
- `shared/domain/rules/escalation.py`, `entities/escalation.py`, the two enums — the ask, the body, the states.
- `shared/domain/apis/github_api.py`, `shared/api/impl/github_gh_api.py` — `close_issue`.
- `modules/help/…` — the two requests, the presenter, the two use cases, the controller entry.
- `modules/clocks/…` — the deadline clock and its loop entry.
- `modules/clocks/usecases/advance_help_clocks_usecase.py` — the `higher` step's Escalation.
- `modules/metering/usecases/sum_meters_usecase.py` — the DM's guard notice.
- `modules/control/usecases/get_status_usecase.py`, `shared/domain/rules/status_summary.py` — the count.
- `apps/runner_app.py` — the wiring.
- `skills/factory-*/SKILL.md` — the writing and ask rules; leave the generated block.
- Tests beside each subject, plus the UAT cases and this run.

**Acceptance Criteria:**
- Given the DM, the Review Lead or the Operations Director runs `celestia escalation open`, then the runner
  opens one GitHub issue assigned to `user_github_login`, label `factory:escalation`, with the plain question
  as a title of at most 120 characters, the short context with code quoted inline, the options, the
  recommendation, the default, `default_safe` and a deadline (24 h unless given), writes `escalation.opened`
  after the issue exists, and refuses every other Role with `CF201`.
- Given the request id of an Escalation, then a retry returns its issue and deadline, and different words are
  `CF104`.
- Given the same method with `close` on an answered Escalation, then `escalation.closed` is written and the
  issue closed; another Agent is `CF303`, an unanswered one `CF302`.
- Given the deadline passes in awake time with `default_safe: true`, then the runner writes
  `escalation.default-used`, tells the opener in its inbox and wakes it; with `false` the Escalation stays open.
- Given a `higher` Help Request step runs out, then it closes with no next step and the DM is told to ask the
  User as one Escalation.
- Given a budget or plan-limit guard turns on, then the DM gets one `notice` for the day and opens one
  Escalation with raise the budget or wait, the wait safe.
- Given every Role skill, then the writing rules put the point first, forbid a file and line alone, require
  the code inline, and say a status update is not an Escalation; the generated block is unchanged.
- Given `celestia status`, then `open_escalations` counts the open questions and the summary names them.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **Which writer opens the record.** `escalation.opened.md` names the three Roles; the record's `agent` is
   the caller's fixed id from its process tree (AD-2), as every other record does.
2. **One GitHub port.** `help` takes `GitHubApi` and composes the issue with `github_writes`' `body_for`,
   `outside_action_key` and `display_name_of`; there is no second `gh` adapter. `close_issue` is added to the
   port (`gh issue close <n> --reason completed`).
3. **The title.** The schema allows a 300-character question; the issue title is cut at 120 with `…`, and the
   whole question stays in the body under "What I need".
4. **The body's order.** What happened, what I need, options, recommendation, default with its deadline and
   whether it is safe: the FR-20 order, and the default line says what the Factory does.
5. **The retry comparison.** `same_ask` leaves out the issue (minted outside the store) and the deadline
   (computed from the retry's clock), so a true retry matches and only changed words are `CF104`.
6. **The issue comes first, then the record.** When the lookup finds the issue a cut call left, the record is
   written now, so the clock sees it. On close, the issue closes first too: closing twice is harmless, and a
   retry that heals a missing record closes nothing new.
7. **`CF302` and `CF102` on close.** `README.md` allows `closed` only from `answered` or `default-used`, so an
   `open` Escalation is `CF302`; an id no record holds is `CF102`. The command's error table omits both (a
   design gap, recorded as deferred).
8. **The clock's notice.** `escalation.default-used.md` says the opener reads it in its inbox, so the clock
   writes one `notice` that points at the Escalation, then rings the opener; the bell is the rung in the UAT.
9. **The budget-guard notice.** The request id is `runner:notice:budget-guard:<day>`, and its words name no
   guard: one request id must never carry two different summaries (`CF104`). The DM's notice is separate from
   the 1.15 finish-step notices, so `MeterResponse.noticed` keeps its 1.15 meaning.
10. **The `higher` step.** The clock closes it with no next step and writes the DM a `notice` that points at
    the request; the DM opens the Escalation with `help_id`. `move-up` still opens the DM step, because its
    result schema requires `next_help_id` (deferred).
11. **Two helpers moved down.** `display_name_of` moved to `shared/domain/rules/github_writes.py` and `summary`
    to `shared/domain/rules/inbox.py`, so `help` and `clocks` use them without importing another module's
    models.
12. **The status count.** `GetStatusUseCase` reads `escalations.jsonl` and counts what is open; the summary's
    third line states the count (or "No question for you."), which closes the 1.16 deferred item.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no drift

**UAT:** `tests/uat/testcases/TC-2.12-*.md`, run folder `tests/uat/run/2026-11-01-16`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 724 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 2147 passed in 11.11s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: exit 0, no output

**UAT (2026-11-01, `tests/uat/run/2026-11-01-16`):**
- TC-2.12-01 PASS: the DM's rescue opened issue 60 with `factory:escalation`, `octocat`, a 79-character
  title, the `py` fence inline, the five sections in FR-20 order and the record after it; the retry answered
  the same issue with one `issue create`; a 299-character question gave a 120-character title ending `…`; the
  reuse was `CF104`, exit 2.
- TC-2.12-02 PASS: a Dev Agent got `CF201`, exit 3, and no `issue create`; a shell outside every session got
  `CF207`, exit 3.
- TC-2.12-03 PASS: the writing rules in 7 skills, the ask rules in 3, the renderer exit 0.
- TC-2.12-04 PASS: `gh issue close 62 --reason completed`, one `escalation.closed`; the retry closed nothing
  new; another Agent got `CF303`; an unanswered one got `CF302`.
- TC-2.12-05 PASS: one `escalation.default-used`, `awake_hours 2.011`; none for the slept-over or the unsafe
  one; one DM notice; the bell held the wake line; a second loop wrote nothing.
- TC-2.12-06 PASS: `steps-stopped`, one guard notice for the day, the DM's one question with the two options
  and `default_safe: true`, no second notice on another tick.
- TC-2.12-07 PASS: `open_escalations` 6 matched the log, the summary said `6 questions for you.`, three lines.

**Tests added (54 new functions; the suite grew from 2091 to 2147 cases):**
- `shared/domain/entities/test_escalation.py` (6): the question and its links, `open`, the state precedence,
  the awake deadline, the sleep that keeps it, no deadline.
- `shared/domain/rules/test_escalation.py` (14 functions, 20 cases): the title on one line and its cut, the body's order and code,
  the safe and unsafe default words, the three Roles, 24 h and a given `deadline_hours`, the record fields and
  the links, the four statuses, the default-used and closed records, the retry match and mismatch, the URL.
- `modules/help/usecases/test_open_escalation_usecase.py` (9): the issue and its body, the record after it, the
  hours, the silver links, `CF201`, `CF207`, the retry, the found issue, `CF104`.
- `modules/help/usecases/test_close_escalation_usecase.py` (6): the close and its record, an open one,
  `CF303`, `CF201`, `CF102`, the retry.
- `modules/clocks/usecases/test_apply_escalation_deadlines_usecase.py` (5): the safe default and the wake, the
  sleep, the unsafe default, an answered one, the second loop.
- `modules/clocks/usecases/test_advance_help_clocks_usecase.py` (1, rewritten): the `higher` step asks the DM to
  escalate and opens no next step.
- `modules/clocks/test_clocks_module.py` (4, one rewritten): the two loop entries.
- `modules/help/test_help_controller.py` (2) and `test_help_module.py` (1, renamed): the open, the close, the
  four methods.
- `modules/metering/usecases/test_sum_meters_usecase.py` (2): the DM's one guard notice, none when normal.
- `shared/api/impl/test_github_gh_api.py` (1): `gh issue close 57 --reason completed`.
- `modules/control/usecases/test_get_status_usecase.py` (2) and `shared/domain/rules/test_status_summary.py`
  (2): the count and the question sentence.
- `shared/domain/rules/test_inbox.py` (1, moved): the 200-character summary.
- `apps/test_runner_app.py` (1): `agent.escalation.open` over the socket.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the leader
reviews the diff and commits.

Summary: the three Roles can ask the User one question as one GitHub issue with options, a recommendation, a
default and a 24 h deadline, and close it when they acted; `escalation.opened`, `escalation.closed` and
`escalation.default-used` are written by the runner; the deadline is awake time, and only a safe default is
used; a guard day gives the DM one notice and one question; the `higher` Help Request step now goes to the
User instead of bouncing; every Role skill carries the writing rules; and `celestia status` counts the
questions that wait.

Files changed:
- `runtime/celestia/shared/domain/{enums,entities,rules,apis}/…` — the ask, the entity, the rules, the port.
- `runtime/celestia/shared/api/impl/github_gh_api.py` — `close_issue`.
- `runtime/celestia/modules/help/…` — the two use cases, requests, presenter, controller entry.
- `runtime/celestia/modules/clocks/…` — the deadline clock and the `higher` step.
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py`, `notices.py` — the DM's guard notice.
- `runtime/celestia/modules/control/usecases/get_status_usecase.py`,
  `runtime/celestia/shared/domain/rules/status_summary.py` — the count.
- `runtime/celestia/apps/runner_app.py` — the wiring.
- `skills/factory-*/SKILL.md` (7) — the writing rules; the ask rules on three.
- `runtime/celestia/**/test_*.py` — 54 new test functions; `tests/uat/` — seven cases, the plan rows, the run in
  `2026-11-01-16`.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the smells read
on the diff are in the Review Triage Log.

Residual risks: `help.moved-up.escalation_id` is never written (deferred, low); `move-up` at `higher` still
bounces (deferred, medium); no comment on the issue when a default is used (deferred, medium); a healed record's
deadline drifts by the outage (deferred, low); `CF102` and `CF302` are missing from the command's error table
(deferred, low).

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 4 findings — high 0, medium 0, low 4, false 0, maybe-false 0, accepted 4
- findings:
  - `[accepted]` **Long Parameter List:** `opened_record` takes seven arguments. It is the record shape
    itself: the ask, the writer, the key, the issue, the time, the kind and the links, each one the design's
    field group; a builder object would hide the fields from the test that pins them.
  - `[accepted]` **Duplicated Code:** `same_ask` composes the expected fields with `ask_fields`, so the record
    and its retry check read one builder; the two `CF201` messages differ only in wording from the RPC gate's.
  - `[accepted]` **Primitive Obsession:** `escalation_kind` stays a `str` in the record rules and a StrEnum in
    the entity, as every other record kind does; the schema is the closed set.
  - `[accepted]` **Message Chains:** the open use case reads `config.load().factory.user_github_login`, the
    chain `github_writes` already uses for the same setting.
