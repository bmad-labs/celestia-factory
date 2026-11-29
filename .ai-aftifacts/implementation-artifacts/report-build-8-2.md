# Build report — Story 8.2 The PO asks before the Plan PR opens

**Branch**: `feat/8-2-po-asks-first`, base `81a3a61`  
**Commit**: `6fcce09a6dee2bcb40dffc87b467d73031e52c04` — `feat(po): ask the split question before the Plan PR opens`  
**Phase**: Implement only. No production Python change; no VM run.

## What changed, per file

### `skills/factory-po/SKILL.md`

| Lines | Change |
| --- | --- |
| 68-69 | `## Plan` gains the rule: ask the split question before any Plan PR, naming every work unit and Story. |
| 370-371 | `### The Plan PR` opens with the precondition: open this PR only after the User answered. |
| 401-436 | `### The User's approval of the plan` rewritten to ask → answer → open the PR → record at that head → ask the DM to merge. Step 5 now says `CF402` means `staging` moved only. The moved-head paragraph now says the merge refuses `CF401` and the answer must come again. The status paragraph states the question lives in the pane, not in the status line. |
| 441-445 | `### The next unit's plan`: the look-ahead finishes its plan and asks the split question before the unit ends; the Plan PR opens after the User answers. |

The approval section keeps every string `APPROVAL_STEPS` named before the edit (`user-reply`,
`celestia decision record`, `subject: split`, `new-epic`, `pr`, `sha`, `work_unit`,
`celestia request merge`, `request.refused`, `CF401`, `CF402`, "Record the answer again at").

### `skills/factory-delivery-manager/SKILL.md`

| Lines | Change |
| --- | --- |
| 328-330 | `## Merge a Plan PR`, `CF401` bullet: a record that covers another head answers `CF401`; the PR head moved after the User answered, so the PO asks the User again and records the answer at the new head. |
| 332 | `CF402` bullet: `staging` moved past the branch point; the head-moved meaning removed from this bullet. |

This is the leader-approved fold-in of the plan's deferred item (`SKILL.md:330`).

### Tests

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` | 5 | imports `SKILL` beside `section`. |
| | 16-31 | `APPROVAL_STEPS` gains `Ask first`, `Open no Plan PR`, `in your own pane`. |
| | 34-39 | `APPROVAL` heading constant and `_prose()` helper; the existing approval test reads the section as one line. |
| | 64-81 | `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` — order `Ask first` < `open the Plan PR` < `decision record` < `request merge`; the whole skill holds `Ask the split question` before `` `celestia pr open` ``; the ask names every work unit and Story; the look-ahead holds "after the User answers". |
| | 83-99 | `test_should_leave_the_question_in_the_pane_and_open_no_plan_pr_when_the_user_has_not_answered` — pane, no Plan PR, nothing recorded, status counts Escalations, PO cannot open one. |
| | 101-120 | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` — `CF401` at a moved head, ask again, record at the new head, no `CF412`, no "or the head moved". |
| `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py` | 237-274 | `test_should_record_subject_split_with_the_plan_pr_as_copy_url_when_the_user_answers` — one `split` record with the User's words, `pr`, `sha`, `work_unit`, `copy_url` equal to the PR comment URL. No production change. |
| `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_plan.py` | 75-88 | `test_should_send_the_po_back_to_the_question_when_a_plan_merge_names_a_moved_head` — the DM skill sends the PO back to the User and keeps `CF402` for `staging`. |
| `runtime/celestia/shared/files/repositories/test_po_skill_next_plan.py` | 43-49 | The existing look-ahead test pinned the phrase "open its Plan PR", which is the defect wording. It now pins "ask the split question" and "the Plan PR opens after the User answers". |

### UAT

| File | Lines | Change |
| --- | --- | --- |
| `tests/uat/testcases/TC-8.2-01-no-plan-pr-before-the-answer.md` | 1-150 | New. Criterion 1 and criterion 3's first half: one question in the PO pane, no `plan/*` PR, no `split` record, status line shows no question. |
| `tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md` | 1-135 | New. Criterion 2: one `split` record whose `sha` is the PR `headRefOid`, `user_words` unchanged, `copy_url` a comment on the PR. |
| `tests/uat/testcases/TC-8.2-03-a-moved-head-is-refused.md` | 1-164 | New. Criterion 4: one empty commit moves the head, the merge at the new head answers `CF401`, the PR stays open, the record still covers the old head. |
| `tests/uat/test-plan.md` | 510-512 | Three index rows, status `NOT RUN`. |

The three cases run in one `start` on `factory-lab`, headless. Cases 01 and 02 continue into the next one,
so their cleanup is a stated no-op; case 03's cleanup stops the Factory and removes the state worktree.

## Test counts

| Gate | Before `81a3a61` | After `6fcce09` |
| --- | --- | --- |
| pytest | 5,878 passed | 5,883 passed |
| node | 36 pass | 36 pass |

The five new tests: three in `test_po_skill_plan_approval.py`, one in `test_record_decision_usecase.py`,
one in `test_delivery_manager_skill_plan.py`.

## Gates, at `6fcce09`

```
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5883 passed in 350.34s (0:05:50)

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

## Mutations, one per new test

Each mutation was applied alone and reverted; the working tree holds only the committed Story changes after
the last one.

| Test | Mutation | Result |
| --- | --- | --- |
| `test_should_name_the_question_before_the_plan_pr_…` | delete the `## Plan` sentence "Ask the split question before any Plan PR" | FAILED |
| `test_should_name_every_approval_step_…` (extended) | "one question in your own pane" → "one question" | FAILED (also fails the unanswered-state test) |
| `test_should_leave_the_question_in_the_pane_…` | "record nothing" → "record it" | FAILED |
| `test_should_send_the_po_back_to_the_question_when_the_head_moved_…` | moved-head sentence `CF401` → `CF402` | FAILED |
| `test_should_send_the_po_back_to_the_question_when_a_plan_merge_names_a_moved_head` | "asks the User again and records the answer at the new head" → "rewrites the record with the same answer" | FAILED |
| `test_should_record_subject_split_with_the_plan_pr_as_copy_url_…` | production mutation: `copy_url` written as `""` | FAILED |

## Deviations

1. **`test_po_skill_next_plan.py` was edited; the plan's file table did not list it.** Its assertion
   `"open its Plan PR" in text` pinned the wording the Story removes. The plan's exact replacement text
   says the Plan PR opens after the answer, so the assertion now names that sentence. No production change.
2. **The Delivery Manager skill edit is in this commit** (plan deferred it; the leader approved the
   fold-in): `skills/factory-delivery-manager/SKILL.md:328-332` and the test at
   `test_delivery_manager_skill_plan.py:75-88`.
3. **`TC-8.2-01` checks the skill in two places, not only `work/po`.** The court reset removes
   `$FACTORY_HOME/work`, so `work/po` does not exist before `start`. The case verifies the product repo's
   checked-out skill and its `origin/staging` copy before the run, then verifies `work/po` at HEAD right
   after `start`.
4. **The UAT was not run.** This phase is Implement only and the brief forbids the VM. The three cases are
   `NOT RUN`; the plan's tasks 6 and 7 (run the cases, fill `## Verification`) belong to the leader.
5. **The spec's `## Verification` was not edited** for the same reason. This report carries the gate counts.
6. `.ai-aftifacts/implementation-artifacts/spec-8-2-po-asks-before-the-plan-pr.md` and this report are left
   uncommitted for the leader, like `report-plan-8-2.md`.
