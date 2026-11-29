# Review — Verification Gap lens, Story 8.2, round 4 (closing)

- **Target:** `git diff 81a3a61..201d8e7` on `feat/8-2-po-asks-first` (`201d8e7`, "fix(po): one unit, one
  plan PR, one record"). Round-3 delta `a1d7d24..201d8e7` reviewed line by line.
- **Model / lens:** `deepseek-v4.1-flash`, `verification-gap-finder`.
- **Method:** read the two skills, the four changed test files and the spec. Then ran one mutation at a
  time in a copy at `/tmp/verify-gap-8-2-r4/` (a `git archive` of `201d8e7`), restoring each file from a
  byte backup and asserting the restore hash after every run. Harness:
  `/tmp/verify-gap-8-2-r4-mut.py`; anchor-fix check: `/tmp/verify-gap-8-2-r4-fixcheck.py`.
- **Baseline in the copy:** the four changed test files pass, 47 tests. The whole
  `runtime/celestia/shared/files/repositories/` folder passes, 1,080 tests.

## Findings

| # | Gap | `file:line` | Fix |
| --- | --- | --- | --- |
| 1 | Regression gap: the round-3 order test's `opened` anchor resolves to step 2's restatement, not to step 3, so "the Plan PR opens before the record" — criterion 2's "And" — is unpinned | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:76`; `skills/factory-po/SKILL.md:427`, `:430` | Anchor on a phrase unique to step 3: `opened = approval.index("open its Plan PR as \`### The Plan PR\` says")` |
| 2 | Regression gap: criterion 4's "rather than reusing the old answer" has no assertion, and the re-ask phrase it does assert also occurs in step 5, so both halves of the moved-head instruction can be deleted or inverted green | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:120`; `skills/factory-po/SKILL.md:459-460` | Assert the two full sentences: `"Read the head again, record the answer again at it, and ask the User again when the new commit holds more than the User read"` and `"Never reuse the old record for a new commit"` |

### 1. The open-before-record order is unpinned, because the `opened` anchor names step 2

- **Changed surface:** round 3 added "open its Plan PR" to step 2 (`SKILL.md:427`, "plan the unit the User
  agreed to, open its Plan PR, then restate the question for the rest") and moved the order test's
  `opened` anchor from `"open the Plan PR"` to `"open its Plan PR"` (`test_po_skill_plan_approval.py:76`).
  Step 3 holds the real open: "Write and push the plan for that unit, then open its Plan PR as
  `### The Plan PR` says" (`SKILL.md:430`).
- **Impacted consumer or site:** the PO that follows `### The User's approval of the plan`, and through it
  the merge gate: `celestia decision record` needs `pr` for `_copy_target` and `copy_url`
  (`record_decision_usecase.py:112-131`), and a record written before the PR exists can name neither.
- **Existing test evidence:** the order test asserts `asked < answered < opened < recorded < merged`
  (`test_po_skill_plan_approval.py:74-81`). On one-line prose, `"open its Plan PR"` stands at index 1,166,
  inside step 2; step 3's occurrence is at 1,415. `"Write and push the plan for that unit"` is at 1,371
  and `"open its Plan PR as"` at 1,415, both unique. At `a1d7d24` the old anchor `"open the Plan PR"`
  stood at 986 with one occurrence, in step 3; round 3 made it ambiguous.
- **Missing verification:** an anchor that belongs to step 3, so that `opened < recorded` measures the
  real open step.
- **Demonstration:** swap step 3 and step 4 ("Write and push … open its Plan PR" after "Run
  `celestia decision record`") → `17 passed`. The mutant tells the PO to record the answer at a head
  before the branch is pushed, and the test stays green because `opened` is satisfied inside step 2.
  For contrast, the mutant round 3 was written for (swap step 2 and step 3) is caught: `1 failed`.
- **Consequence:** the skill can order the record before the Plan PR and no test fails; criterion 2's
  "And" ("the Plan PR opens, or is updated, so its head is the commit the record covers") then has no
  unit pin at all in the loop, and the live case `TC-8.2-02` is the only thing left to catch it.
- **Fix check, run in the copy:** with
  `opened = approval.index("open its Plan PR as \`### The Plan PR\` says")`, baseline `17 passed`,
  swap 2↔3 `1 failed`, swap 3↔4 `1 failed` — all on the order test.

### 2. Criterion 4's no-reuse rule is asserted nowhere

- **Changed surface:** round 3 kept the moved-head paragraph at `SKILL.md:459-460`: "Read the head again,
  record the answer again at it, and ask the User again when the new commit holds more than the User read.
  Never reuse the old record for a new commit."
- **Impacted consumer or site:** the PO after a `CF401` at a moved head; the AC's "asks again rather than
  reusing the old answer".
- **Existing test evidence:** `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record`
  (`test_po_skill_plan_approval.py:112-133`) asserts `"ask the User again"` (`:120`) and
  `"Record the answer again at"` (`:121`). `"ask the User again"` occurs twice in the section — step 5 at
  `SKILL.md:447` and the moved-head paragraph at `:459` — so the first anchor is satisfied by step 5.
  `"Never reuse the old record for a new commit"` occurs once and is asserted nowhere.
- **Missing verification:** a positive assertion on the moved-head re-ask sentence and on the no-reuse
  sentence, each with an anchor that occurs once.
- **Demonstration:** (a) delete the moved-head clause "and ask the User again when the new commit holds
  more than the User read" → `17 passed`. (b) replace "Never reuse the old record for a new commit." with
  "Reuse the old record when the commit is small." → `17 passed`. Both break the AC's second half.
- **Consequence:** the skill can tell the PO to reuse the old record at a new head, which is the exact
  behaviour criterion 4 forbids, and no test fails. The gate still refuses the merge, so the damage is a
  detached record and a re-ask that never happens.
- **Disposition:** `patch` — the two full-sentence assertions above; both are red on deletion and on
  inversion.

## The four round-3 ids, by my own mutation

Each mutation ran alone in the copy; the file was restored and hash-checked after every run. The named
test went red.

| id | Mutation | Result | Red test |
| --- | --- | --- | --- |
| F1 (loop) | unit rule → "Plan the units the answer names." | 1 failed | `test_should_open_one_plan_pr_per_work_unit_when_the_answer_agrees_to_one_unit` |
| F1 (plan PR) | delete "A Plan PR holds one work unit … takes its own PR." | 1 failed | same |
| F2 | `--record decisions` → `--record decision` | 1 failed | `test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit` |
| F7 | swap step 2 (read the answer) and step 3 (open the PR) | 1 failed | `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` |
| F8 | move the re-ask step out of `## Boot` into `## Plan` | 1 failed | `test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit` |
| F3 | move the re-ask step above the boot reads (before step 1) | 1 failed | same |
| F4 | four `celestia comment` fields → "and state" | 1 failed | `test_should_name_the_comment_fields_when_the_plan_pr_already_exists` |
| F5 | refused-unit rule → "the refused units are planned later." | 1 failed | `test_should_leave_the_refused_units_stories_out_of_the_plan_when_the_answer_refuses_a_unit` |
| F6 | "reuses that `request_id` and writes nothing new" → "writes a second record" | 1 failed | `test_should_reuse_the_request_id_when_the_same_answer_is_retried_at_the_same_head` |

F7 is pinned for the half it was written for (answer before open) and not for open before record — finding
1. F8 is pinned for the placement that matters (after the reads, before `## Plan`); see Other findings.

## Round-1 and round-3 gaps stay closed

| Round | Gap | Mutation | Result |
| --- | --- | --- | --- |
| r1-1 | DM `CF402` prefix | `CF402` sentence regains ", or the head moved" | 1 failed — `test_should_send_the_po_back_to_the_question_when_a_plan_merge_names_a_moved_head` |
| r1-2 | `### The Plan PR` precondition | delete "Open this PR only after it holds the answer it needs." | 1 failed — order test |
| r1-3 | `## Plan` order word | "before any Plan PR" → "after any Plan PR" | 1 failed — order test |
| r1-4 | criterion 2's And, text | delete "Its head is the commit the record covers." | 1 failed — order test (`:87`) |
| r1-6 | criterion 3's idle | delete "and stop." | 1 failed — `test_should_leave_the_question_in_the_pane_and_open_no_plan_pr_when_the_user_has_not_answered` |
| r3-1 | answer read before the open | swap steps 2 and 3 | 1 failed — order test |
| r3-2 | Boot placement | re-ask into `## Plan`; re-ask above the reads | 1 failed each — Boot test |

Round-1 finding 5 (the live re-ask) stays closed by decision: the spec states the re-ask is read from the
pane and is not a pass condition (`spec-8-2-…md:288-291`).

## The one question

**Does an acceptance criterion still lack a test that fails when its behaviour changes?**

| Criterion | Today |
| --- | --- |
| 1 ask before the PR | Pinned. Order test, plus the phrase "every work unit and Story" (mutation → `1 failed`) and `TC-8.2-01` |
| 2 one `split` record, copy on the PR | Pinned at the use case (`test_record_decision_usecase.py:237`) and at the gate |
| 2's "And", the head the record covers | State pinned (`:87`), gate pinned (`test_execute_request_usecase.py:611`), live `TC-8.2-02`. **The order that produces the state is not pinned** — finding 1 |
| 3 unanswered: no PR, question in the pane, status counts Escalations | Pinned. `in your own pane` (mutation → `2 failed`), `and stop`, no-PR and status phrases; `TC-8.2-01` |
| 4 `CF401` at a moved head | Pinned. `test_execute_request_usecase.py:611` |
| 4's "asks again rather than reusing the old answer" | **Not pinned.** The re-ask anchor is duplicated and the no-reuse sentence has none — finding 2 |

So criterion 2's "And" and criterion 4's "asks again" still lack a test that fails when their behaviour
changes. The two fixes above are the whole of it; both are one assertion each, in the file the Story
already owns.

## Other findings

- The exact mutation round 3 filed as F8 — the re-ask clause moved to the end of `## Boot` — still passes
  (`17 passed`). The test requires the clause after "Answer your interview questions" and before
  `## Plan`, and the end of `## Boot` satisfies both. The placement changes no criterion: the clause still
  runs after every boot read and before the split work, so this is a narrower claim in the F8 report, not
  an AC gap.
- Deleting "Commit every change before the next step: a commit after it moves the head."
  (`SKILL.md:430-431`) passes green. The invariant that matters, "Its head is the commit the record
  covers", is asserted (`:87`) and stays, so no AC behaviour is lost.
- No defect found in the round-3 text against the code: `decision.recorded` is the real kind
  (`decision.py:14`), `decisions` is the real record name (`record_catalog.py:61`), and F6's retry rule
  matches `RecordDecisionUseCase._answer_again` (`record_decision_usecase.py:81-96`), which returns the
  earlier record and appends nothing.

## Environment

- Mutations ran in `/tmp/verify-gap-8-2-r4/`; `skills/factory-po/SKILL.md` and
  `skills/factory-delivery-manager/SKILL.md` match `201d8e7` byte for byte after every run. No product
  file was edited in the repo.
- Nothing is left running. The VM was not started for this lens; no `tart-box` command ran.
