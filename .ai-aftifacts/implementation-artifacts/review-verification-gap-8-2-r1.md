# Review — Verification Gap lens, Story 8.2, round 1

- **Target:** `git diff 81a3a61..6fcce09` on `feat/8-2-po-asks-first` (`6fcce09`, "feat(po): ask the split
  question before the Plan PR opens").
- **Model / lens:** `deepseek-v4.1-flash`, `verification-gap-finder`.
- **Method:** read every new test and the skill text it reads; then ran mutations in a copy at
  `/tmp/verify-gap-8-2/` (a `git archive` of `6fcce09`), one mutation at a time, restoring the file after
  each run. The repo tree was not touched.
- **Baseline in the copy:** the four changed test files pass, 37 tests.

## Findings

| # | Severity | Finding | `file:line` | Fix |
| --- | --- | --- | --- | --- |
| 1 | High | The new DM skill test's `CF402` phrase is a prefix of the pre-change sentence, so restoring the very defect the test is named for still passes | `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_plan.py:81` | Assert the full sentence, and add `assert "or the head moved" not in plan` as the PO test does at `test_po_skill_plan_approval.py:113` |
| 2 | High | The `### The Plan PR` precondition paragraph can be deleted with all 1070 tests in `shared/files/repositories/` green; edit 2 of the spec's four skill edits has no covering test | `skills/factory-po/SKILL.md:370-371` | In `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section`, assert `"only after the User answered the split question" in _prose("### The Plan PR")` |
| 3 | Medium | The `## Plan` order sentence's constraint word is unpinned: "before any Plan PR" → "after any Plan PR" passes | `skills/factory-po/SKILL.md:68` | Assert the whole sentence (`"Ask the split question before any Plan PR" in skill`), not only the substring `"Ask the split question"` |
| 4 | Medium | Criterion 2's "And" (the PR head is the commit the record covers) is pinned by no unit test: deleting the skill sentence that produces it passes | `skills/factory-po/SKILL.md:411-413` | Assert `"head is the commit the record covers"` and `"AS SHOWN ON THE PR"` in the approval prose |
| 5 | Medium | Criterion 4's "asks again rather than reusing the old answer" is observed by no case: `TC-8.2-03` stops at the gate's refusal and the spec states the re-ask is not a pass condition | `spec-8-2-po-asks-before-the-plan-pr.md:288-291` (case: `TC-8.2-03-a-moved-head-is-refused.md:146-153`) | Add a bounded pane wait after `tc-8203-refused.json` for a new line ending `?` in the PO's pane, and record it in `tc-8203-checks.txt` as `po-reasked`; only that check can fail an LLM that reuses the old record |
| 6 | Low | Criterion 3's "idle" half is unpinned: the test checks "record nothing" but not "and stop" or "until the User answers" | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:86-92` | Add `"and stop"` and `"until the User answers"` to `expected` |

### Evidence for each finding

1. Mutation: restore `- CF402: staging moved past the branch point, or the head moved.` →
   `15 passed`. The expected phrase at `:81` is a strict prefix of the old sentence, so the test cannot
   tell the two apart. The PO skill test does catch its own version of this (restore "or the head moved"
   on the `CF402` sentence at `SKILL.md:422-424` → `1 failed`), because it asserts the negative
   `"or the head moved" not in approval` (`test_po_skill_plan_approval.py:113`).
2. Mutation: delete `skills/factory-po/SKILL.md:370-371` ("Open this PR only after the User answered …") →
   `1070 passed`. The only assertion near that text is
   `skill.index("Ask the split question") < skill.index("`celestia pr open`")`
   (`test_po_skill_plan_approval.py:78`), which line 68 alone satisfies; the first `` `celestia pr open` ``
   in the file is at `SKILL.md:330`, above the Plan PR section at `:368`, so the assertion proves far less
   than it reads.
3. Mutation: `SKILL.md:68` "before any Plan PR" → "after any Plan PR" → `7 passed` (the approval file).
4. Mutation: delete `SKILL.md:412-413` ("Its head is the commit the record covers. Commit every change
   before the next step …") → `7 passed`. The record test
   (`test_record_decision_usecase.py:237`) asserts pass-through of the `sha` it was given; it cannot know
   the PR head. The gate tests compose to refuse a mismatch (`test_execute_request_usecase.py:611` CF401 at
   the request head, `:1854` CF101 for a request away from the head), so a wrong record is refused at merge
   time — but nothing fails when the instruction that prevents it disappears.
5. The spec's own words: "A live re-ask by the PO after the Delivery Manager reports the refusal is
   read from the pane and recorded, but it is not a pass condition"
   (`spec-8-2-po-asks-before-the-plan-pr.md:288-290`). The case's checks are `cf401`, `still-open` and
   `old-record-not-reused` (`TC-8.2-03-a-moved-head-is-refused.md:134-140`); none reads the PO pane.
   No unit test and no case asserts that the PO asks again or discards the old record.
6. Mutation: delete `" and stop."` from `SKILL.md:408` → `11 passed` (approval and next-plan files).
   `expected` at `:86-92` names neither `"and stop"` nor `"until the User answers"`, and the order tests
   read only `Ask first`, `open the Plan PR`, `celestia decision record`, `celestia request merge`.

## The six questions

| Question | Answer |
| --- | --- |
| Does the order test fail if the ask moves *after* the PR, or only if the words vanish? | It fails on reorder **inside the approval section**: swapping steps 1 and 2 → `1 failed, 6 passed`. It also fails when the words vanish (a missing anchor raises `ValueError`). It does **not** fail when the order rule in the other two places is weakened — findings 2 and 3. |
| Does any test read the skill as one line, so a phrase spanning a wrap matches? | Yes. All new PO and DM assertions read `_prose` (`test_po_skill_plan_approval.py:37-39`, `test_delivery_manager_skill_plan.py:20-22`, `test_po_skill_next_plan.py:17-19`), so a wrapped phrase matches. The older `test_should_name_the_three_body_parts…` (`:44`) and `test_should_take_the_plan_base_from_the_rule…` (`:140`) still read raw lines, but this Story changed neither. |
| Criterion 2's "And" — is it tested, or only asserted in prose? | Pinned **at the gate**, not in the changed skill: `:611` (CF401 when the record names another sha) and `:1854` (CF101 when the request is away from the PR head) compose to refuse any record that does not cover the head. The new record test is pass-through only. The live join is checked by `TC-8.2-02` `sha-is-head` (`tc-8202-checks.txt`). The instruction that produces it is unpinned — finding 4. |
| Criterion 3 — which test proves it? | `test_should_leave_the_question_in_the_pane_and_open_no_plan_pr_when_the_user_has_not_answered` (`:83`) proves the wording only. The status half is proved by the existing `test_get_status_usecase.py:258` and `:270`, and the PO's exclusion from `escalation open` is enforced by the catalog row `agent_command_catalog.py:637-639`. The live absence (no PR, no record, question in the pane) is proved only by `TC-8.2-01`. |
| Criterion 4 — is `test_execute_request_usecase.py:611` enough, and does the new skill test add anything? | `:611` is enough for the gate: record at `"8"*40`, request at the head, answer `CF401`, no merge event. The new PO test adds order-free text pinning ("When the PR head moves after the record, the merge refuses `CF401`", "ask the User again", and the two negatives). The new DM test adds text pinning only in name — finding 1. |
| Do the three UAT cases prove something a unit test cannot? | Yes. `TC-8.2-01` proves an LLM follows the order and that nothing was created; a text test cannot. `TC-8.2-02` proves the live `copy_url` names the PR (the unit fake returns a fixed issue URL, `fakes.py:13`) and that `sha == headRefOid`. `TC-8.2-03` proves the refusal against a real moved head, real `gh` and real git. Caveat: none of them observes criterion 4's re-ask — finding 5. |

## Other findings

- A merge asked at the **old** sha (the one the PO told the DM in step 4) answers `CF101`, not `CF401`,
  because `_check_pr` runs before `_approval` (`execute_request_usecase.py:730`, `:743`, `:1848-1855`;
  test `:1854`). Neither skill explains `CF101` in its Plan-merge refusal list
  (`skills/factory-delivery-manager/SKILL.md:324-331`, `skills/factory-po/SKILL.md:420-424`), and
  `TC-8.2-03` deliberately asks at the new head, so the DM's natural path gets an unexplained code.
- `TC-8.2-01`'s `no-record` check uses the compact JSON form (`"subject":"split"`), which matches the
  writer (`jsonl_record_repository.py:207`, `separators=(",", ":")`). Checked, not a defect; the spec's
  summary table at `spec-8-2-…md:275` shows the spaced form, which would not match — the case file is the
  correct one.
- The `### The Plan PR` precondition at `SKILL.md:370-371` is the second of the spec's four edits and the
  only one with no covering test at all; with finding 3, every order statement outside the approval loop
  can be weakened or deleted with the suite green.

## Environment

- Mutations ran in `/tmp/verify-gap-8-2/`; the repo tree was not modified and no product file was edited.
- Nothing was left running. The VM was not started for this lens; no `tart-box` command ran.
