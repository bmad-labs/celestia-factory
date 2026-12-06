---
id: '9.5'
title: 'No work waits on an Agent that cannot take it'
status: 'done'
epic: '9'
review_loop_iteration: 3
baseline_commit: 'c1b09141'
deferred:
  - summary: 'A failed wake rung (`w-3 reached no rung`) is a wake-ladder follow-up, not this Story; the report names the defect but adds no rung.'
    owner: 'wake-ladder follow-up'
---

# 9.5 No work waits on an Agent that cannot take it

Source: `epics.md:2324-2350`. Requirements: FR-27, FR-34. Capability: CAP-5
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:81-91`). Decisions: G1-G5, D2, D6, D17.

As the User,
I want work addressed to an absent or stuck Agent to become one health problem,
So that a silent wait never looks like a healthy court (FR-27, FR-34).

## Story

`RunHealthDigestUseCase` wrote four checks every 15 awake minutes. A `building` Story whose `in-review`
result needed an App Validator that was not running wrote nothing, and the Story waited without a record.
A `waiting` Agent waited for the User with no notice, and a `busy` Agent with unacked work that stopped
growing waited the same way. The 12-05 court evidence shows both: the Validator's wake reached no rung
while its session was live, and the operator had to type a review request the DM never asked for.

The digest now also answers three Agent rows on every 60 s `loop`: a stranded App Validator, a `waiting`
Agent, an unopen help request and a `busy` Agent with no transcript growth. A new row writes a
`health.digest` at once and carries the earlier problems forward, so the 15-minute cadence and the
`(check, subject)` dedupe stay as they are. `lab-create` adds the Lab members and the Delivery Manager to
`contacts.json`, and the PO, DM and Review Lead skills name who asks for an in-Epic Plan PR review.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a Story at `building` with an `in-review` result and no live App Validator for its Lab | one health problem names the Lab and the Story within one loop | `epics.md:2330-2331` |
| 2 | a help request addressed to an Agent with no live session | one health problem names the Agent and the request | `epics.md:2333-2334` |
| 3 | an Agent `busy` with unacked inbox items and no transcript growth for `busy_no_progress_min` | one health problem names the Agent, the oldest item and its oldest child command, and no process is killed | `epics.md:2336-2339` |
| 4 | an in-Epic Plan PR is open | the PO asks the Review Lead for its review, and the Delivery Manager requests the merge on the verdict | `epics.md:2341-2342` |
| 5 | `lab-create` succeeds | `contacts.json` lets each Lab member message the other member and the Delivery Manager, and the Delivery Manager message both | `epics.md:2344-2346` |
| 6 | an Agent session is `waiting` | one health problem and one notice to the User name it | `epics.md:2348-2350` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_health_digest.py` — `test_should_report_one_problem_naming_the_story_and_the_lab_when_a_building_run_has_an_in_review_result_and_no_live_validator`; `test_should_report_nothing_when_the_story_at_building_has_a_live_validator`; `modules/clocks/usecases/test_run_health_digest_usecase.py` — `test_should_write_a_digest_in_one_loop_when_a_building_run_has_no_live_validator` |
| 2 | `test_should_name_the_agent_and_the_request_when_a_help_request_has_no_live_session` |
| 3 | `test_should_name_the_oldest_item_and_its_child_command_when_a_busy_agent_makes_no_progress`; `test_should_report_nothing_when_a_busy_agent_transcript_grew_within_the_window`; `test_should_name_the_oldest_item_and_child_command_without_killing_when_a_busy_agent_stalls` (asserts `terminate` and `kill` were never called); `test_should_use_busy_no_progress_min_when_the_config_sets_two_minutes` |
| 4 | `shared/files/repositories/test_plan_review_request.py` — the PO, DM and Review Lead skill text |
| 5 | `shared/domain/rules/test_contacts_seed.py` — `test_should_add_the_lab_members_and_the_dm_when_a_lab_is_created`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_add_the_lab_members_and_the_dm_to_contacts_when_a_lab_is_created`; `test_should_keep_an_existing_contact_list_whole_when_a_lab_is_created` |
| 6 | `test_should_report_one_problem_and_one_user_notice_when_an_agent_is_waiting`; the DM `health` item is the notice (G2) |

## Implementation Notes

- **Pure rows.** `health_digest.py` adds `blocked_sessions`, `unanswered_help_requests` and `hung_sessions`.
  G1 maps the rows to the existing `check` values: a stranded owner is `stuck-lab`, a `waiting` Agent is
  `blocked-session`, a help request with no live helper is `health-problem`, and a stalled `busy` Agent is
  `hung-session`. `problems_in` turns the earlier digest's problem list back into `Problem` values, so a
  one-minute pass can carry every earlier problem forward. No schema changes.
- **Cadence (G3).** `RunHealthDigestUseCase.execute` always computes the Agent rows. When `digest_due` is
  false, it compares `problems_in(previous) + agents` with the previous digest and writes a digest only
  when a row is new. When due, it runs the four scheduled checks as before and adds the Agent rows. The
  15-minute clock and the dedupe key stay unchanged.
- **Progress.** The use case reads each `busy` Agent's inbox, `TranscriptRepository.find` mtime and the
  first child command from `ProcessApi`. A missing or unreadable transcript counts as no growth; the
  oldest unacked item and the session start bound the clock, so a fresh item is never blamed early.
  `busy_no_progress_min` is read through `ConfigRepository.load().factory.timeouts.busy_no_progress_min`.
  Nothing calls `terminate` or `kill`.
- **Wiring.** `runner_app.build_runner` passes `config_repository` and
  `ClaudeTranscriptRepository(home.claude_config)`.
- **Contacts (AD-3).** `contacts_seed.lab_lists` names the fixed ids. `_create_lab` tops up
  `contacts.json` after the `lab.created` record, adds only missing entries, and leaves an existing list
  whole. A snapshot write that fails logs and leaves the Lab created.
- **Skill text (G5).** The PO asks the Review Lead for an in-Epic Plan PR review and waits on its
  `verdict` inbox item; the DM requests the merge on that verdict; the Review Lead answers a review request
  with one `celestia review verdict` and no `story_id`. No timed recheck is promised.
- **Deferred (G4).** The failed wake rung from `2026-12-05-01` stays a wake-ladder follow-up. The busy row
  widened on 2026-12-06: it also names a `busy` Agent whose oldest child command has run longer than
  `busy_no_progress_min`, with or without unacked inbox items (the wedged DM shape). A direct
  `SendMessage` now writes the receiver's `message` inbox item and rings the same wake ladder, so the
  row and `RewakeInboxesUseCase` also cover an idle receiver.

## Verification

Branch `feat/9-5-no-work-waits`, from `main` at `c1b09141`.

**Red before the fix.** The first pure test imported the missing `blocked_sessions` and failed at
collection:

```text
ImportError: cannot import name 'BLOCKED_SESSION' from
'celestia.shared.domain.rules.health_digest'
1 error in 0.10s
```

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1138 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6263 passed, 0 failed** (5 min 53 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Targeted suites after fix round 3: `test_health_digest.py` 45,
`test_run_health_digest_usecase.py` 45, `test_contacts_seed.py` 4, `test_plan_review_request.py` 26,
`test_health_digest_skill.py` 19, `test_posix_process_api.py` 10 — 149 together, and the delivery suite
at 263 passed.

**AC result:**

| AC | Result |
| --- | --- |
| 9.5-1 | PASS — one `stuck-lab` row names the Story, the Lab and the missing Validator; a live Validator reports none; one loop writes it |
| 9.5-2 | PASS — one `health-problem` names the missing helper and the request |
| 9.5-3 | PASS — one `hung-session` names the Agent, the oldest item and the child command; no signal is sent; the config minute is read |
| 9.5-4 | PASS — the three skills ask for and answer the review, then merge on the verdict |
| 9.5-5 | PASS — both Lab members and the DM gain each other; an existing list is kept |
| 9.5-6 | PASS — one `blocked-session` names the waiting Agent; the DM `health` item is the notice |

**UAT:** `TC-9.5-01` is `NOT RUN` (drivable, unscheduled) — the corrected case reads the registry's
`blocked` status and its `.sessions[]`, and its harness gate is `PARTIAL`. No court was started for this
Story, and no `tests/uat/run/` folder was written.

**Pre-existing main break.** `main` at `c1b09141` applied clause 22 to the design's CF610 row, but the
runtime message still named no setup slug, so `test_error_codes.py` failed before any Story 9.5 change.
The one-line message was brought to the design text, which is the change `feat/9-4` already holds; no
design file was edited here.

**Not proven:** a real court's 60 s loop timing, a real transcript mtime under a live Agent, and the live
Review Lead turn that follows the new skill text.
