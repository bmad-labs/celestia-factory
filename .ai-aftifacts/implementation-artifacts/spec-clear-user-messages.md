---
title: 'Messages the User understands with no Factory knowledge'
type: 'feature'
created: '2026-12-24'
status: 'done'
baseline_commit: 'dd37784c8beb8c292f4682fc057ee19c814f6a1b'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/AGENTS.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** GitHub questions show record ids, Agent ids and Factory words. The User does not read source or Factory documents, so they cannot decide. One such question was also a false alarm: the Agent did the work 57 s before it acked the message.

**Approach:** One shared layout, drawn by the runner, for every Escalation. New writing rules in every Role skill. A check that refuses an Agent text with a raw record id. An inbox item also settles on work done just before its ack.

## Boundaries & Constraints

**Always:**
- Every Escalation body has this order: the work, the problem, a Mermaid picture of the steps with the current step marked, the question, a numbered reply table (reply, what happens) with the recommended row marked, the reason for the recommendation, the default with its deadline in the Mac's local time, then a collapsed `Technical details` block.
- Raw ids, SHAs, UTC times and Agent ids go only in `Technical details`.
- The runner draws the picture from short step labels, so a bad label never breaks it.
- An answer may be the number of a reply. `2` on the login question means the same as its words.
- Each Factory word (Silver, Lab, parked, staging …) is explained where it first appears.
- An `escalation.opened` record written before this change still reads and still renders.
- Examples and tests use `acme/shop`.

**Never:**
- No change to who may ask the User, to deadlines, or to when a default applies.
- No LLM call in the runner to write text.
- No check on Agent-to-Agent messages, Diaries or Wikis.
- No edit of the PRD or the spine.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Agent asks | all new fields given | issue in the shared layout | N/A |
| Field missing | no `work`, `steps` or option effect | no issue opened | `CF101` names the field |
| Raw id in text | UUIDv7 in an Escalation, comment, issue or PR title or body | nothing written to GitHub | `CF101` quotes the id; says to describe the thing in words |
| Id allowed | UUIDv7 in a fenced code block or in `<details>` | written | N/A |
| Label with `"`, `\|`, newline, `<` | step or option text | picture and table still render | escaped |
| Overdue message | Agent owes an answer to a message | names the sender and receiver by name and job, quotes the message, gives the Story title | no Story or message found: general words, never an id |
| Work just before ack | outcome after the item arrived and at most 2 min before the ack | item settled | N/A |
| Old work | outcome before the item arrived, or more than 2 min before the ack | item stays open | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/escalation.py` -- `EscalationAsk.body()` is the one renderer; `ask_fields`, `opened_record`, `same_ask` carry fields to the record. `deadline_text` stays UTC for records.
- `runtime/celestia/shared/domain/entities/escalation.py` -- `Escalation.of` reads old records; new fields are optional here.
- `runtime/celestia/modules/help/` -- `open_escalation_request.py` (`from_params` is the Agent path only), `open_escalation_command.py` and its handler (runner path), `open_escalation_usecase.py` (issue and comment).
- `runtime/celestia/modules/help/usecases/record_decision_usecase.py` -- `names_keep_paused` matches words only; must accept the reply number.
- Runner texts: `clocks/usecases/sweep_obligations_usecase.py` (`_ask` to `_limit_text`), `delivery/commands/handlers/sync_staging_handler.py:287`, `delivery/usecases/execute_request_usecase.py:647,698`, `metering/usecases/handle_rate_limit_usecase.py:40-48,133`, `delivery/usecases/announce_setup_ready_usecase.py` (comment), `shared/domain/rules/silver_review.py` (PR comment and context).
- `runtime/celestia/shared/domain/rules/obligations.py:222` -- `_item_settled`. The test at `test_obligations.py:902` fixes the old rule and must state the 2 min bound.
- `runtime/celestia/modules/github_writes/models/requests/` -- comment, issue and PR requests: the id check goes in `from_params`.
- `runtime/celestia/shared/domain/rules/role_title.py` -- job titles to reuse.
- Design sources: `designs/03-ingress-api/_api.json`, `designs/02-factory-records/P_ESCALATION_OPENED.schema.json`, `designs/09-story-pipeline/obligations.md`, `designs/04-egress-api/github.md`. `agent_command_catalog.py` and the runtime schema copies are generated from them.
- Do not change: `body_for`, the hidden marker, `outside_action_key`.

## Tasks & Acceptance

**Execution:**
- [x] design sources above -- add `work`, `steps` (2–6 labels), `current_step`, `option_effects` (one per option), `recommended_option` and optional `details`; state the ack rule and the layout; re-render -- the contract comes first
- [x] `shared/domain/rules/user_message.py` (new) -- picture, reply table, local deadline, `Technical details`, and `raw_id_problem(text)` -- one home for the layout and the check
- [x] `escalation.py`, `entities/escalation.py`, `modules/help/` -- carry the fields and render the layout; accept a numbered answer
- [x] five runner Escalations, the Silver PR comment and the setup-ready comment -- rewrite from zero in plain words, with steps and effects
- [x] `github_writes` and `help` requests -- call `raw_id_problem`
- [x] `obligations.py` -- the 2 min bound, with the measured 57 s case as its reason
- [x] `skills/factory-*/SKILL.md` (7) -- one identical `Write to the User` section: start from zero, explain each Factory word in place, no ids, picture for steps or a choice, a short good example; update the Escalation commands and any step that puts an id in a PR or issue
- [x] tests beside each file for every matrix row; `tests/uat/testcases/TC-um-01-clear-user-messages.md`

**Acceptance Criteria:**
- Given each runner Escalation, when its body is rendered, then no UUID, SHA, UTC time or Agent id is outside `Technical details`.
- Given the recorded false-alarm sequence (arrive 18:34:55, push 18:37:00, message to the Delivery Manager 18:37:26, ack 18:37:57), when the sweep runs, then no row is overdue.
- Given the 7 Role skills, when their `Write to the User` sections are compared, then they are identical.

## Implementation Notes

- The User approved the edits of the four design sources named in the Code Map, and of the files generated from them, on 2026-12-24. No other planning document changes.
- Work on branch `feat/clear-user-messages`. Do not commit.

## Spec Change Log

## Review Triage Log

E = edge cases, B = blind, V = verification gaps.

| Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- |
| E1, B1 impossible UTC time in a quote | medium | patch | Reproduced: `plain_quote` raises `month must be in 1..12`, and the sweep then never asks. |
| E2 `state.opened` set before the text is built | low | patch | A raise in `owner_question` leaves the id marked as asked, so the second row is recorded as escalated. Moving one line fixes it. |
| E3 id inside `<details>` in a title or step | low | reject | No Agent writes `<details>` in a title in normal use; the fix adds a second mode to the check. |
| E4 id in `<summary>` or in inline-code tags | low | reject | Reproduced, but needs a deliberate shape; the fix adds a parser. |
| E5, B3 unclosed fence or `</DETAILS>` in `details` | medium | patch | The block breaks and the ids or the marker show. |
| E6, B10 live `@name` and image in a quote | medium | patch | Reproduced: `@bob` passes, so the issue can notify a stranger. `#12` stays: it links inside the same repo. |
| E7 body over 65 536 characters | low | reject | Needs several 20 000-character fields; the skills ask for a 30-second text. |
| E8 unclosed fence in `work` or `context` | medium | patch | Agents quote code there; an open fence hides the question and the replies. |
| E9 long `main_branch` in a step label | medium | patch | The label limit is 60, so a name over 52 characters opens an issue with no record. |
| E10 Lab moved to another Story | medium | patch | `_story_of` reads the current session only, so the text can name the wrong Story. |
| E11, B4 number with words | medium | patch | Reproduced: `2 please` gives None and `2?` gives 2; the first loses the User's pause. |
| E12, B5 Silver says the number is enough, and reply 2 needs words | medium | patch | Both sentences stand in one body. Replies on the issue and on the PR both reach the Delivery Manager. |
| E13, B7, V9 verdict, close outcome and decision question skip the id check | medium | patch | The three requests do not call `raw_id_problem`, and each text is posted. |
| E14 uppercase SHA, `lab-1` in a quote | low | reject | Git and the Factory write lowercase SHAs; `lab-1` reads as a name. |
| E15 header shows an Agent id with no session | low | reject | The asker always has a registry entry; the header code is outside the change by the spec. |
| E16 `details` cut at 20 000 characters | low | reject | Needs about 20 long late messages of one Agent. |
| B2 wrong shape in the validator | medium | patch | A misspelled key makes the answer name `close`, not the bad key. |
| B6 a numeric answer leaves a copy that says only `2` | medium | patch | `copy_text` holds the words and the question only, so the User cannot see a wrong record. |
| B8 fence inside a list item is refused | low | patch | Reproduced; a one-token fix in the pattern and the message. |
| B9 the word `architect` is replaced in a quote | medium | patch | Reproduced: `ask the the Architect`. |
| B11, V11 `CF104` for a question open during the upgrade | medium | patch | The runner's ids did not change and its words did, so each loop is refused. |
| B12 no time zone on the deadline | low | reject | The text says it is the time on the Mac, which the spec asks for. |
| B13 GitHub page and VM case not run; weak grep in scenario 3 | medium | patch | The grep misses `lab-N-dev` and SHAs. The live run stays open in Verification. |
| V1 handler can drop the layout fields | medium | patch | Filed evidence: three single-line deletions survived. |
| V2 repeated Silver ask can lose fields | medium | patch | Filed evidence: three deletions survived. |
| V3 Story title in the Silver ask | medium | patch | Filed evidence: a constant title survived. |
| V4 failed reads in the sweep | medium | patch | Filed evidence: both `except` clauses can go with no failure. |
| V5 plan repository wiring | medium | patch | Filed evidence: `None` survived all 70 runner tests. |
| V6 Validator's Story | medium | patch | Filed evidence: `same_lab = False` survived. |
| V7 reminder count and minutes | medium | patch | Filed evidence: constants survived. |
| V8 logged-out overdue text is unreachable | medium | defer | The sweep reads `claude-login:<owner>`; the only writer adds `claude-login`. Older than this change. |
| V10 missing `escalation_kind` names `pr` | low | patch | The schema's `if` holds when the field is absent; `required` in the `if` fixes it. |

## Design Notes

Agents give step labels, not Mermaid source: free Mermaid text can fail to render on GitHub, and the runner cannot see that.

The 2 min bound accepts one risk: unrelated work just before an ack also settles the item. A longer bound would hide messages the Agent never handled.

## Verification

**Commands:**
- the four commands in `AGENTS.md` "Commands" -- expected: all pass
- `designs/tools/README.md` checks from `designs/` -- expected: all pass

**Manual checks:**
- Render one body of each runner Escalation in a GitHub Markdown preview: picture, table and collapsed block show correctly.

**Results (2026-12-24):**
- `ruff format --check`, `ruff check`: pass. Installer: 105 passed.
- pytest: 8143 passed, 1 failed in one parallel run (6 workers): `test_should_verify_and_clear_the_login_when_the_user_pastes_the_code`. It passes alone and in its own file run in series (101 passed). This change touches no login code. The cause is not known.
- Design checks: records, API, `gh`, states: pass. `validate_json.py` reports one bad example in `05-claude-code-integration/hook-io.examples.json`; the baseline commit has the same error.
- Manual check: one body rendered as text only. No body was seen on a GitHub page.

**UAT:** `TC-um-01` -- NOT RUN; it needs the VM `factory-lab`.
