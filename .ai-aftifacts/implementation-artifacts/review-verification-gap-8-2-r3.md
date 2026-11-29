# Review — Verification Gap lens, Story 8.2, round 3

- **Target:** `git diff 81a3a61..a1d7d24` on `feat/8-2-po-asks-first` (`a1d7d24`, "fix(po): read the
  answer against the question before the plan opens").
- **Model / lens:** `deepseek-v4.1-flash`, `verification-gap-finder`.
- **Method:** read the two changed skill files, the four changed test files and the spec; then ran one
  mutation at a time in a copy at `/tmp/verify-gap-8-2-r3/` (a `git archive` of `a1d7d24`), restoring
  each file from a byte backup and asserting the restore. The repo tree was not touched.
- **Baseline in the copy:** the four changed test files pass, 44 tests. The whole
  `runtime/celestia/shared/files/repositories/` folder passes, 1,077 tests.

## Findings

| # | Gap | `file:line` | Demonstration | Fix |
| --- | --- | --- | --- | --- |
| 1 | Regression gap: the coverage pins the *ask* before the PR, and not the *answer read* before the PR, so a swap of approval step 2 and step 3 ships the pre-fix order green | `skills/factory-po/SKILL.md:421-428`; test `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:73-80` | Swapping blocks `2. Read the answer against the question` and `3. Write and push the plan … open the Plan PR` → `1077 passed`, no failure. `asked < opened < recorded < merged` still holds, and no assertion names the answer-read step in the order | In `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section`, add `answered = approval.index("Read the answer against the question")` and change the order assert to `asked < answered < opened < recorded < merged` |
| 2 | Regression gap: the Boot re-ask clause is pinned by phrase only, so moving it from Boot step 1 to the end of `## Boot` keeps every test green | `skills/factory-po/SKILL.md:19-22`; test `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:152-166` | Deleting the clause → `1 failed` (good). Moving the same clause to the end of `## Boot`, after the memory, priorities, glossary, `ToolSearch` and interview steps → `44 passed`. `_prose("## Boot")` is order-free | In `test_should_ask_the_question_again_when_a_boot_finds_it_unanswered_in_the_note`, add `assert boot.index("When the note records a split question") < boot.index("Read your Agent Memory")` |

### Evidence

1. The existing order assertion is `asked < opened < recorded < merged`
   (`test_po_skill_plan_approval.py:74-80`). Step 1 holds "Ask first", step 3 holds "open the Plan PR",
   so the two ends of the Story's rule — ask before the PR, record after the PR — are pinned. Step 2,
   the new D1 rule that reads a partial or refusing answer before anything is pushed, holds no anchor in
   that chain. With steps 2 and 3 swapped, the run answers a refusal only after the PR exists, which is
   the defect `spec-8-2-…md:37-42` names. Neither UAT case catches it: `TC-8.2-01` asserts no PR while
   the question waits, and the swapped loop still asks first; `TC-8.2-02` types a plain "yes", and both
   orders give the same result for a plain yes.
2. Boot step 1 is the only place that names the check. The phrase `ask the question again in your pane
   and stop before any other step` stays true wherever it sits in the section, so the test cannot see
   the placement, and an Agent reads Boot top to bottom.

## Round-2/3 pins — each is real

Each mutation ran alone; the named test went red.

| id | Mutation | Result | Red test |
| --- | --- | --- | --- |
| D1 | delete "An answer that refuses, drops or changes a unit is not an approval of that unit." | 1 failed | `test_should_plan_only_the_units_the_user_agreed_to_when_the_answer_refuses_one` |
| D1 | `not an approval of that unit` → `an approval of that unit` | 1 failed | same |
| D2 | delete the Boot re-ask clause | 1 failed | `test_should_ask_the_question_again_when_a_boot_finds_it_unanswered_in_the_note` |
| D3 | delete the existing-PR comment sentences | 1 failed | `test_should_post_the_new_read_back_when_the_plan_pr_already_exists` |
| D4 | "Pass the full 40-character SHA, never the short form" → "Pass the SHA" | 1 failed | `test_should_pass_the_full_forty_character_sha_when_the_po_records_the_answer` |
| D5 | "a new head takes a new one" → "a new head may reuse the old one" | 1 failed | `test_should_use_a_new_request_id_when_the_record_moves_to_a_new_head` |
| D6 | delete "One question at a time: while one waits, a second split's question waits too." | 1 failed | `test_should_hold_one_question_at_a_time_when_a_second_split_is_ready` |
| D7 | delete step 5, the `decision record` refusal branch | 2 failed | `test_should_name_the_record_refusals_when_the_decision_call_fails`; `test_should_name_every_approval_step_when_the_po_reads_the_approval_section` (`CF104` dropped) |

Checked against the code, not only the prose:

- `request_id` `po:decision:<unit>:<first 7 characters of the head>` fits the schema
  `^[A-Za-z0-9:._/-]+$`, 8–128 characters (`agent_command_catalog.py:733-737`).
- `CF101` is `INPUT_INVALID` (`error_codes.py:20-26`), so step 5's "a field is missing or malformed"
  is true, and `sha` requires 40 hex characters (`agent_command_catalog.py:759-761`).
- `CF104` is `REQUEST_ID_REUSED` (`error_codes.py:39-43`).
- `celestia comment` exists (`agent_command_catalog.py:1194`), so D3's deviation is runnable.

## Round-1 gaps stay closed

| r1 | Mutation | Result |
| --- | --- | --- |
| 1 | DM `CF402` sentence regains ", or the head moved" | 1 failed — `test_should_send_the_po_back_to_the_question_when_a_plan_merge_names_a_moved_head`. The test asserts the whole sentence (`:83`) and the negative `blames_cf402 is False` (`:92`) |
| 2 | delete the `### The Plan PR` precondition paragraph | 1 failed — `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` (`:82`) |
| 3 | "before any Plan PR" → "after any Plan PR" | 1 failed — same test (`:81`, the whole sentence) |
| 4 | delete "Its head is the commit the record covers." | 1 failed — same test (`:86`) |
| 6 | delete " and stop." | 1 failed — `test_should_leave_the_question_in_the_pane_and_open_no_plan_pr_when_the_user_has_not_answered` (`:99`) |

Round-1 finding 5 (the live re-ask) is closed by decision, not by a test: the spec states the re-ask is
read from the pane and is not a pass condition (`spec-8-2-…md:288-291`).

## Other findings

None today. The DM `CF101` branch's follow-on sentence, "When the unit needs a record, the PO records
the User's answer at that head first", has no assertion of its own, but the `CF401` branch carries the
same instruction, so its removal changes nothing an Agent cannot reach.

## Environment

- Mutations ran in `/tmp/verify-gap-8-2-r3/`; the two skill files match `a1d7d24` byte for byte after the
  runs. No product file was edited.
- Nothing is left running. The VM was not started for this lens; no `tart-box` command ran.
