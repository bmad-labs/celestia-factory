# Plan report — Story 8.2: The PO asks before the Plan PR opens

Role: planner subagent, Plan phase only. Baseline `81a3a61`, branch `main`, tree clean at start.
Written: 2026-11-29.

Artifact: `.ai-aftifacts/implementation-artifacts/spec-8-2-po-asks-before-the-plan-pr.md`.

No source file, test, design document or `epics.md` line changed. No test run, no VM run, no product
call. Two files created: the spec and this report.

## What the Story is

Defect D3 (`tests/uat/run/2026-11-10-04/summary.md:34`): the PO opened Plan PR #11 before asking for the
split approval, so no Decision Record existed and the merge could not close.

The Story's four criteria (`epics.md:2073-2085`) are the corrected ones: `CF401` for a moved head, and a
question that lives in the PO's own pane while `celestia status` keeps counting open Escalations only.
No new vessel, no `CF412`.

## Findings from the code

1. **The order defect is in the skill, not the runner.** `skills/factory-po/SKILL.md:401-402` starts the
   approval loop from "The User reads the read-back and comments on the PR" and waits for a `user-reply`
   item from the PR watch. A comment exists only after the PR, so the text itself orders the PR first.
   Nothing else opens a Plan PR; the PO runs `celestia pr open` (`:372`). Three places contradict
   ask-first: `:401-402`, `:421-422` ("open its Plan PR before the current unit ends"), and `:365-372`
   (the open command with no precondition).

2. **The record needs no change.** `RecordDecisionRequest` already carries `subject`, `question`,
   `user_words`, `where`, `pr`, `sha`, `work_unit` (`runtime/celestia/modules/help/models/requests/record_decision_request.py:13-24`).
   `RecordDecisionUseCase.execute` builds the record from them
   (`runtime/celestia/modules/help/usecases/record_decision_usecase.py:57-59`,
   `runtime/celestia/shared/domain/rules/decision.py:32-47`) and adds `copy_url` from the posted copy
   (`record_decision_usecase.py:63-67`, `:74`). `_copy_target` returns `request.pr` when no `post_on` and
   no Escalation is named (`:112-131`). `P_DECISION` requires every one of those fields for `split`
   (`designs/02-factory-records/P_DECISION.schema.json:7-13`, `:75-91`).

3. **The merge gate already refuses a moved head with `CF401`.** `_approval`
   (`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1857-1868`) raises
   `ErrorCode.GRADE_BLOCKS_MERGE`, which is `CF401` (`runtime/celestia/utils/error_codes.py:87-91`), when
   no `decision.recorded` matches `pr`, `sha` and `work_unit` (`decision.py:60-72`). The falsifier already
   exists: `test_execute_request_usecase.py:611-621`,
   `test_should_refuse_cf401_when_the_record_names_another_sha`. A request that names a non-head answers
   `CF101` at `:1848-1855`, which is AD-16 step 1 (`ARCHITECTURE-SPINE.md:458-459`) and a stale request,
   not the criterion's moved head. So criterion 4 needs no product change and no new gate test.

4. **The status needs no change.** `get_status_usecase.py:55` and `:79-86` count open Escalations, proven
   by `test_get_status_usecase.py:258` and `:270`. The PO may not open an Escalation: its command row is
   `designs/03-ingress-api/agent-commands.md:44`, and `escalation open` belongs to the DM, the Review Lead
   and the Operations Director only. Criterion 3's wording accepts exactly this, so the question lives in
   the pane and the Handover Note, and no count is added.

Net: the Story changes one skill file, one skill test file, one record test file and the UAT set. Zero
production code.

## The plan, in one line each

1. Tests first: three skill tests in `test_po_skill_plan_approval.py` (order; unanswered state; moved
   head) and one record test in `test_record_decision_usecase.py` (split record). They fail on the old
   text.
2. Edit `skills/factory-po/SKILL.md` in four places, with the exact text quoted in the spec: one sentence
   in `## Plan`, one at the top of `### The Plan PR`, a rewritten `### The User's approval of the plan`,
   and one clause in `### The next unit's plan`.
3. Record test passes with no production change. A failure is a finding; no field and no code on the
   builder's authority.
4. Three UAT cases, `TC-8.2-01` to `-03`, one court, one `start`, headless VM, plus three rows in
   `tests/uat/test-plan.md` `## 5`.
5. Four gates, then the UAT on `factory-lab`, then `## Verification`.

## Test names and what each falsifies

| Criterion | Test | Falsifies |
| --- | --- | --- |
| 1 | `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` | The approval loop asks first, opens the PR second, records third, merges fourth: `asked < opened < recorded < merged` by index in the section; `Ask the split question` precedes `celestia pr open` in the file; the look-ahead section says the PR opens after the answer |
| 2 | `test_should_record_subject_split_with_the_plan_pr_as_copy_url_when_the_user_answers` | One record with `subject: split`, the User's words unchanged, `work_unit`, `pr`, `sha`, and a copy posted on the PR number; `copy_url` is that copy's URL |
| 3 | `test_should_leave_the_question_in_the_pane_and_open_no_plan_pr_when_the_user_has_not_answered` | The section says "in your own pane", "Open no Plan PR", "record nothing", and that status counts open Escalations which the PO cannot open |
| 4 | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` plus existing `test_should_refuse_cf401_when_the_record_names_another_sha` | The section says `CF401` and "ask the User again" for a moved head, keeps "Record the answer again at", and never names `CF412`; the gate test proves the code answers `CF401` |

## UAT proof

| Case | Proves | Observation |
| --- | --- | --- |
| `TC-8.2-01` | AC 1 and AC 3 first half | PO pane holds one question naming a unit and a Story; no `plan/*` PR; no `split` record |
| `TC-8.2-02` | AC 2 | one `split` record, `sha == headRefOid`, `copy_url` carries `pull/<n>`, copy comment on the PR |
| `TC-8.2-03` | AC 4 | one empty commit moves the head; the DM asks the merge at the new head; `CF401`; PR stays open; the old record still covers only the old head |

Criterion 3's status half is not a case: the count is Escalation-driven and the PO opens none. The case
copies `celestia status` as supporting evidence, not as a pass condition. The PO's live re-ask after the
refusal is read from the pane and recorded, not scored: it depends on two Agents' turns in the window.

One `start` serves all three cases. Setup detail the spec carries: this Story ships a skill, and role
skills reach a session through the product repo's `.claude/skills/` at `origin/main` and `origin/staging`
(`current-situation-epic-8.md:36`), not through `.factory-runtime`. The first case greps the PO's worktree
copy for the new sentence and refuses to start without it.

## Contract problems found

1. **DM skill disagrees with the gate on a moved head.**
   `skills/factory-delivery-manager/SKILL.md:330` says a Plan PR's "head moved" answers `CF402`. The gate
   answers `CF401` at the moved head (`execute_request_usecase.py:1857-1868`) and `CF101` for a request
   that names a stale sha (`:1848-1855`); `CF402` is `staging` moving (`:1880-1889`). A DM that reads its
   skill sends the PO to rebase instead of back to the User. Editing it is outside this Story's one-skill
   scope. Deferred, owner: the leader.
2. **`P_DECISION` is looser than the gate for `split`.**
   `P_DECISION.schema.json:75-91` requires only `work_unit` for `split`, not `pr` and `sha`, while
   `approves_plan` needs both (`decision.py:60-72`). A `split` record with no PR is schema-valid and
   approves no merge. Safe, because the gate refuses it. A schema edit is a design change: deferred.
3. **Missing UAT run folder.** `current-situation-epic-8.md:12` and `spec-8-1-contacts-seed.md:293` cite
   `tests/uat/run/2026-11-29-05/` as Story 8.1's PASS run, but `tests/uat/run/` ends at `2026-11-11-01`.
   Record integrity, outside this Story. Deferred.

None of these blocks Story 8.2: the criteria are satisfied by the skill order, the existing record
fields and the existing `CF401` gate.

## Open questions

None unanswered. The spec's "Open questions" table answers six, each with `file:line`: the gate's
`CF401`; the record fields; the status count; the question's home without a new vessel; the live
`copy_url` shape; and which skill text contradicts ask-first.

## Checks run

- `git log`/`git status`: `81a3a61`, `main`, clean.
- Read: `epics.md`, FR-40, `epic-8-context.md`, `current-situation-epic-8.md`, the PO and DM skills,
  `record_decision_usecase.py`, `record_decision_request.py`, `decision.py`,
  `execute_request_usecase.py` (Plan merge, `_check_pr`, `_approval`, `_check_harmless`),
  `get_status_usecase.py`, `error_codes.py`, `test_po_skill_plan_approval.py`, `po_skill_section.py`,
  `test_record_decision_usecase.py`, `fakes.py`, `test_execute_request_usecase.py` around the decision
  tests, `test_get_status_usecase.py`, `github_gh_api.py`, AD-14, AD-16, `error-codes.md`,
  `agent-commands.md`, `P_DECISION.schema.json`, `designs/README.md`, `TC-8.1-01/02`, `TC-E2E-01`,
  run `2026-11-10-04` summary, and the UAT test-plan index.
- Not run, by design: pytest, ruff, node, the UAT, the VM.
