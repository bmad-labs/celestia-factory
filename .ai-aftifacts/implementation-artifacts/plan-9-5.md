# Plan — Story 9.5: No work waits on an Agent that cannot take it

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** Work addressed to an Agent that is absent, stuck or waiting becomes one visible problem, so a
silent wait never looks like a healthy court (CAP-5, `SPEC.md:81-91`; `epics.md:2324-2350`; D2, D6, D17;
J6, J15, J19).

**Done.** Each of the six criteria has a test that fails before the change; the four gates pass; the one
contract gap (G4) is approved, and G1-G3 are one doc clause each.

## Current state and canon

- The digest produces four checks only: `stuck_labs`, `stale_claims`, `failing_checks`,
  `dependency_changed` (`health_digest.py:50,80,124,159`). `P_HEALTH` and `health.digest.md` already list
  three unbuilt values — `blocked-session`, `hung-session`, `stuck-review` — and `detail` is free text, so
  the oldest child command needs no schema change.
- The digest is gated to 15 awake minutes (`run_health_digest_usecase.py:70-75`, `digest_due`), and only a
  **new** problem writes an item and a wake (`new_problems`, `:181-199`), keyed by `(check, subject)`.
- The wake rule is right: a `busy` Agent gets no rung (`wake_agent_handler.py:99-104`). The report must
  replace that wake, never add one.
- `busy_no_progress_min` is designed (`configuration.md:98`, RD-1) and read by nothing yet.
- AD-3 (`ARCHITECTURE-SPINE.md:152-160`) already gives `lab-create` the Lab contacts duty; the code seeds
  only at `start` (`contacts_seed.seed_lists(term_set, started):5`, `seed_contacts_handler.py`).
- 2026-12-05 evidence: the Validator's `build-result` wake reached no rung every ~6 s while its session was
  live (`tests/uat/run/2026-12-05-01/summary.md`, finding 1); the DM waited for verdicts that nobody asked
  for, and the operator had to type the request (`2026-12-05-02/summary.md`, workaround at 19:03:28Z).

## Gaps (flag, do not invent)

**G1 — the check values exist but no rule owns them.** `P_HEALTH.schema.json` and `health.digest.md:44`
name eight values; the doc does not say which rule writes the three spare ones. Recommendation, tier
detail, no schema change: `blocked-session` for a needed Agent with no live session (stranded next owner,
help request, `waiting` Agent; subject = the Agent or the Story); `hung-session` for a busy Agent with
unacked work and no growth; `stuck-review` stays unused until a review that started and stalled has its own
Story. Confirm the mapping before the code.

**G2 — "one notice to the User" has no carrier.** `health.digest.md:10` says the digest is read by the DM
only, and no User inbox exists. Recommendation: the notice is the DM's `health` item plus the blocked line
`celestia status` already prints (`status_summary.py:16` folds `waiting` into the blocked states); no new
record. Confirm with the leader.

**G3 — "within one loop" against a 15-minute digest.** AC1, AC2 and AC6 say one loop; today the digest
only runs when `digest_due` says 15 awake minutes passed. Recommendation: evaluate the three new rows on
each 60 s `loop` and keep the `health.digest` record cadence, so a stranded owner shows in about a minute.
That touches `health.digest.md`'s "written when" sentence; tier detail.

**G4 — the 12-05-01 wake fault is not covered.** The Validator was live, so `blocked-session` would not
fire, and it was not `busy`, so the AC's `hung-session` wording would not either. Recommendation: key the
no-progress row on "an unacked item older than `busy_no_progress_min` and no transcript growth", whatever
the status. That is wider than AC3's words; the leader decides, or the wake ladder gets its own Story.
Do not silently widen it.

**G5 — the missing review request is skill text, not a record.** `verdict` items run Review Lead → DM
(`submit_verdict_usecase.py:296-303`); nothing invites the Review Lead. AC4 is therefore PO/DM skill text
(the 12-05-02 run proves the gap). No design change.

## Files

| File | Change |
| --- | --- |
| `shared/domain/rules/health_digest.py` | `blocked_sessions(runs, sessions, locks, process, help_requests)` and `hung_sessions(sessions, unacked_by_agent, last_growth, now, minutes)`; pure, returns `Problem`. `waiting` joins `blocked_sessions`. |
| `modules/clocks/usecases/run_health_digest_usecase.py` | Read the sessions, the help log (`advance_help_clocks_usecase.py:116` shows the log) and `config.load().factory.busy_no_progress_min`; stat each `session.transcript` for growth; pass `process.children(pane_pid)` + `command_of` for the oldest child command; run the new rows per loop (G3). |
| `shared/domain/rules/session_health.py` | Nothing; reuse `WAITING`. |
| `modules/sessions/commands/handlers/wake_agent_handler.py` | No behaviour change; add the comment that the digest reports a busy Agent instead of waking it. |
| `shared/domain/rules/contacts_seed.py` | `lab_lists(term_set, lab_id, dev_name, validator_name)` — both members may message each other and the DM; the DM both. |
| `modules/talk/commands/handlers/seed_contacts_handler.py` + `execute_request_usecase.py` (`lab-create`) | Add only the missing entries after `lab.created`; rewrite no existing list (AD-3). |
| `skills/factory-po/SKILL.md` | The Plan PR section asks the Review Lead for the verdict itself, then waits on its inbox item; no timed recheck. |
| `skills/factory-delivery-manager/SKILL.md` | At `reviewing`, ask the Review Lead for the verdict; request the merge on its verdict; never promise a recheck. |
| `skills/factory-review-lead/SKILL.md` | Answer a review request with `celestia review verdict`; no polling. |
| Tests | `test_health_digest.py`, `test_run_health_digest_usecase.py`, `test_contacts_seed.py`, `test_seed_contacts_handler.py`, `test_execute_request_usecase.py` (lab-create), and the skill-text tests under `shared/files/repositories/test_*_skill_*.py`. |

No new dependency; no new record kind.

## First failing test

`runtime/celestia/shared/domain/rules/test_health_digest.py`:

`test_should_report_one_problem_naming_the_story_and_the_lab_when_a_building_run_has_an_in_review_result_and_no_live_validator`

Arrange: a `building` run with an `in-review` result, a `labs.jsonl` entry for its Lab, and a registry that
holds no `validator` session for it. Act: `blocked_sessions(...)`. Assert: one `Problem("blocked-session",
<story>, <detail naming the Lab>)`, and no second row on a repeat call with the same input (the digest's
dedupe does the rest).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 stranded next owner, one problem within one loop | first test; the per-loop cadence case in `test_run_health_digest_usecase.py` |
| 2 help request to an Agent with no live session | `test_should_name_the_agent_and_the_request_when_a_help_request_has_no_live_session` |
| 3 busy, unacked, no growth → names Agent, oldest item, oldest child command; kills nothing | `test_should_name_the_oldest_item_and_its_child_command_when_a_busy_agent_makes_no_progress`; assert `process.kill`/`terminate` were never called |
| 4 PO asks the Review Lead for an in-Epic Plan PR review; DM requests the merge on the verdict | skill-text tests for the three skills; no code path |
| 5 `lab-create` adds both members and the DM to `contacts.json` | `test_should_add_the_lab_members_and_the_dm_when_a_lab_is_created` in `test_contacts_seed.py` + the lab-create case |
| 6 `waiting` Agent → one problem and one notice to the User | `test_should_report_one_problem_and_one_user_notice_when_an_agent_is_waiting` (carrier per G2) |

## Behaviour

- **Stranded owner.** For each run state that names a next owner — `building` with an `in-review` result
  needs the Lab's App Validator; `claimed`/`building` with no Dev is `stale-claim` already — report once
  when that owner has no live session. Reuse `live_dev_session`'s shape for the Validator.
- **Help request.** Any unacked `help` item addressed to an Agent with no live session: subject the Agent,
  detail names the request id.
- **No progress.** A session with unacked items whose transcript mtime has not moved for
  `busy_no_progress_min`: detail names the oldest item id and the oldest child command from `ProcessApi`.
  Nothing is killed; the wake rule stays as it is.
- **Contacts.** `lab-create` adds `lab-<n>-dev` and `lab-<n>-validator` to each other's and the DM's list,
  and the DM's list gains both; entries that exist stay untouched.

## Risks

- **The busy wake stays off.** Do not "fix" `wake_agent_handler.py:101`; the report is the fix. A test
  asserts no wake is sent to a busy Agent.
- **Transcript growth.** A missing or unreadable transcript must count as "no growth" only once; an
  unreadable registry must write one `health-problem` and no false rows.
- **Dedupe.** A row that heals must disappear on the next digest, and one that persists must not re-item.
  Test both with `new_problems`.
- **Config key.** Read `busy_no_progress_min` through the config service, never a constant; a missing key
  refuses the start (`CF604`) rather than defaulting in code.
- **Skill text is a contract.** The three skill edits are read by the model; pin the new sentences and
  assert the old "wait for a verdict" wording is gone.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: the honest case is a court run on `factory-lab` where the Validator is absent at `building` and the DM
hears within a loop. BLOCKED until a court exists; the product's report is never the observation.
