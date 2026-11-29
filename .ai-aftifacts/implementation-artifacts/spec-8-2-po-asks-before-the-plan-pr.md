---
title: '8.2 The PO asks before the Plan PR opens'
type: 'feature'
created: '2026-11-29'
status: 'planned'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '81a3a61'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/error-codes.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/P_DECISION.schema.json'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/agent-commands.md'
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-8-context.md'
---

# 8.2 The PO asks before the Plan PR opens

**Source:** `epics.md:2065-2085` (Story 8.2), FR-40 (`epics.md:100`), Epic 8 context
`.ai-aftifacts/implementation-artifacts/epic-8-context.md:77-125`. Defect D3
(`tests/uat/run/2026-11-10-04/summary.md:34`).

As the User,
I want the split question before anything is pushed,
So that my answer is the thing that lets the plan merge, not an afterthought (FR-40).

## Acceptance Criteria

Copied from `epics.md:2071-2085`:

| Line | Text |
| --- | --- |
| 2073 | **Given** the PO has finished the split |
| 2074 | **When** it is ready to write the plan |
| 2075 | **Then** it asks the User one question naming the work units and Stories, and opens no Plan PR |
| 2077 | **Given** the User answered in plain words |
| 2078 | **Then** one `decision.recorded` is written with `subject: split`, the User's own `user_words`, the `work_unit`, and a `copy_url` naming the Plan PR |
| 2079 | **And** the Plan PR opens, or is updated, so its head is the commit the record covers |
| 2081 | **Given** the User has not answered |
| 2082 | **Then** no Plan PR exists and the PO is idle with its question in its own pane; `celestia status` counts open Escalations, so the question appears there only when the PO opens one |
| 2084 | **Given** the PR head moved after the record |
| 2085 | **Then** the merge refuses `CF401`, and the PO asks again rather than reusing the old answer |

`epics.md:2072`, `:2076`, `:2080`, `:2083` carry the headings and the blank lines between the blocks.

## Implementation Notes

### What the defect is

`tests/uat/run/2026-11-10-04/summary.md:34`: "The PO planned and opened Plan PR #11 without asking for
the split approval, so no Decision Record existed and the merge could not be approved. It asked only after
the User restated the protocol twice, then recorded the answer".

The skill made the PR the place the User answered. `skills/factory-po/SKILL.md:395-414` today opens with
"The User reads the read-back and comments on the PR", and step 1 waits for `user-reply` from the PR
watch. A PR comment can only exist after the PR exists, so the procedure itself orders the PR before the
answer. Nothing in the runner opens a Plan PR; the PO does, with `celestia pr open`
(`skills/factory-po/SKILL.md:372`). The fix is therefore the skill's order, and the gate already holds the
contract once the order is right.

### Contract state — verified, not reopened

- The criteria in `epics.md` are the corrected ones. Criterion 3 asks for no new vessel and no count:
  `celestia status` counts open Escalations (`get_status_usecase.py:55`, `:79-86`), and the PO cannot
  open one: its command row is `agent-commands.md:44` and it holds no `escalation open`.
- Criterion 4 is `CF401`. `CF412` is `PLAN_PATH_REFUSED`, a path outside the PR kind
  (`designs/01-project-structure/error-codes.md:40`); this Story does not touch it and no text may answer
  a moved head with it.
- AD-16's Plan merge steps 1–3 (`ARCHITECTURE-SPINE.md:457-464`): a request whose `sha` is not the head
  answers `CF101`; no Decision Record at that `pr`, `sha` and `work_unit` answers `CF401`; `staging` moved
  answers `CF402`. AD-14 (`:411-417`) makes one record per answer, with the User's words and a copy the
  User sees.

### The order that satisfies criteria 1 and 2

The two criteria do not invert: the record's `copy_url` is minted by a comment on the PR, and
`_copy_target` refuses a call that names no issue or PR (`record_decision_usecase.py:112-131`). So the PR
must exist when the record is written, and criterion 2's "And" is a state, not a sequence:

1. The PO finishes the split and asks one question in its own pane. No Plan PR, no record, no message to
   the Delivery Manager.
2. The User answers in plain words in that pane.
3. The PO writes, commits and pushes the plan, then opens the Plan PR. Its head is the commit the answer
   covers.
4. The PO runs `celestia decision record` with `subject: split`, `pr`, `sha` = that head and `work_unit`.
   The copy lands on the PR; the record's `copy_url` names it.
5. The PO tells the Delivery Manager the PR, the SHA and the unit. It asks the runner to merge.

At merge time both halves of criterion 2 hold: one record, and the PR head is the commit it covers. Any
commit after step 4 moves the head and needs a new answer (criterion 4).

### Files

| File | Change |
| --- | --- |
| `skills/factory-po/SKILL.md` | `## Plan`: one sentence that the split question comes before any Plan PR. `### The Plan PR`: one sentence that this PR opens only after the answer. `### The User's approval of the plan`: rewrite the loop to ask → answer → open the PR → record at its head → ask the DM to merge, and correct the refused-merge paragraph. `### The next unit's plan`: the look-ahead asks before it opens the PR. |
| `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` | `APPROVAL_STEPS` gains the new step phrases; three new skill tests (criteria 1, 3, 4). |
| `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py` | One new test for the `split` record (criterion 2). No production change. |
| `tests/uat/testcases/TC-8.2-01-*.md`, `TC-8.2-02-*.md`, `TC-8.2-03-*.md` | New cases. |
| `tests/uat/test-plan.md` | Three rows in `## 5. Test Case Index`, status `NOT RUN`. |

No production code file changes. Verified, with `file:line`:

- **The record writes every field criterion 2 names.** `RecordDecisionRequest` carries `subject`,
  `question`, `user_words`, `where`, `pr`, `sha`, `work_unit` (`record_decision_request.py:13-24`);
  `RecordDecisionUseCase.execute` builds the record from them (`record_decision_usecase.py:57-59`,
  `decision.py:32-47`) and adds `copy_url` from the posted copy (`record_decision_usecase.py:63-67`,
  `:74`). `P_DECISION` requires `subject`, `question`, `user_words`, `where`, `copy_url`, and requires
  `work_unit` for `split` (`P_DECISION.schema.json:7-13`, `:75-91`).
- **The gate already refuses a moved head with `CF401`.** `_approval`
  (`execute_request_usecase.py:1857-1868`) raises `ErrorCode.GRADE_BLOCKS_MERGE`, which is `CF401`
  (`error_codes.py:87-91`), when no `decision.recorded` matches `pr`, `sha` and `work_unit`
  (`decision.py:60-72`). `test_execute_request_usecase.py:611-621` is that case today:
  `test_should_refuse_cf401_when_the_record_names_another_sha`, record at `"8"*40`, request at the PR head.
  A request that itself names a non-head answers `CF101` at `:1848-1855`, which is AD-16 step 1 and is a
  stale request, not a moved head.
- **`celestia status` needs no new count.** `:79-86` counts open Escalations; `test_get_status_usecase.py:258`
  and `:270` prove the count follows `escalation.opened` and `escalation.answered`. The PO holds no
  `escalation open` (`agent-commands.md:44`), so the split question stays out of the status line by
  contract, and criterion 3 asks no more than that.

### Exact skill text

Insert after `skills/factory-po/SKILL.md:66` ("Story of both flows in one build order."):

```text
Ask the split question before any Plan PR. Finish the split, ask the User one question in your own pane
that names every work unit and Story, then wait. `### The User's approval of the plan` gives the order.
```

Insert at the top of `### The Plan PR`, before `Work in your own worktree` (`:367`):

```text
Open this PR only after the User answered the split question in your pane; `### The User's approval of
the plan` gives the order. A Plan PR that exists before the answer is the defect that rule removes.
```

Replace `### The User's approval of the plan` (`:395-414`) with:

```text
The plan merges only after the User answered your question, except a change inside a work unit the User
already approved: that one merges after the Review Lead's `approve` verdict, and this section does not
apply. The loop for a new unit or a first split:

1. Ask first. Finish the split, then write one question in your own pane that names every work unit and
   Story you will write, and stop. Open no Plan PR, send the Delivery Manager nothing and record nothing
   until the User answers in plain words. Repeat the question in your Handover Note, because a restart
   ends the session that holds the pane.
2. When the answer comes, write and push the plan, then open the Plan PR as `### The Plan PR` says. Its
   head is the commit the record covers. Commit every change before the next step: a commit after it
   moves the head.
3. Run `celestia decision record` with `subject: split` for the first split or `new-epic` for a new
   unit, the question you asked, the User's words exactly, `where` (your session id and the turn when
   the words came in your pane, or the GitHub link), `pr` (the Plan PR), `sha` (its head commit AS SHOWN
   ON THE PR) and `work_unit`. The copy lands on the PR for the User to correct. One record, at that
   head.
4. Tell the Delivery Manager the PR, the SHA and the unit. It runs `celestia request merge`.
5. A refusal comes back as `request.refused`. `CF401` means no record covers that PR, SHA and unit, or
   the PR does not stay inside an approved unit; the message names the reason. Record the answer again
   at the head the User approved, or open a new Plan PR for the new unit. `CF402` means `staging`
   moved: rebase, run your BMAD step again, and ask the User to approve the new head.

The record covers one head. When the PR head moves after the record, the merge refuses `CF401`.
Record the answer again at the new head, and ask the User again when the new commit holds more than the
User read. Never reuse the old record for a new commit.

A `user-reply` item is a comment the User wrote on the PR after it opened; `celestia inbox` shows it.
Read it, then record the corrected words at once, at the same head.

`celestia status` counts open Escalations, and you cannot open one, so your question lives in your pane
and your Handover Note, not in the status line. Opening no Plan PR is the whole point: a PR is the
mergeable plan, and the merge waits for your record.
```

In `### The next unit's plan` (`:418-433`), replace "open its Plan PR before the current unit ends and the
Labs sit idle (AD-20)" (`:421-422`) with:

```text
finish its plan and ask the split question before the current unit ends, so the Labs do not sit idle
(AD-20); the Plan PR opens after the User answers
```

The rewritten approval section keeps every string `APPROVAL_STEPS` names today (`user-reply`,
`celestia decision record`, `subject: split`, `new-epic`, `pr`, `sha`, `work_unit`,
`celestia request merge`, `request.refused`, `CF401`, `CF402`, "Record the answer again at"),
and it drops "or the head moved" from the `CF402` sentence, because `_check_harmless`
(`execute_request_usecase.py:1880-1889`) answers `CF402` for `staging` only.

### Tasks, in order

1. Write the failing tests (tasks 2 and 3) and run just those two files. Verify: they fail on the old
   skill text (`pytest runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py
   runtime/celestia/modules/help/usecases/test_record_decision_usecase.py -q`).
2. Edit `skills/factory-po/SKILL.md` with the text above, in the four places. Verify: the skill tests
   pass.
3. Add the `split` record test. Verify: it passes with no production change. A failure is a finding:
   stop and report it, and add no field and no code on your own authority.
4. Write the three UAT cases and their three index rows. Verify: every `Given`/`When`/`Then`/`And` line
   ends with two spaces, and each case names `$PROJECT_ROOT`, `$RUN_DIR` and no machine path.
5. Run the four gates. Verify: all green, and the pytest count is the baseline count plus the new tests.
6. Run the UAT on `factory-lab`. Verify: the three cases PASS, or a failure keeps its state and the
   result is recorded. Stop the VM and read `tart-box status` and `tart list`.
7. Fill `## Verification` in this file: gate counts, case, result, run folder.

Gates at `7157c04`: `ruff format --check` 1131 files already formatted, `ruff check` all checks passed,
`pytest` **5893 passed**, `node --test` **36 pass, 0 fail**. Round 2 and round 3 mutants are recorded in
`report-build-8-2-r2.md` … `-r5.md`; the verifier's final report is `report-verify-8-2-final.md`.

UAT on `factory-lab`, run `tests/uat/run/2026-11-29-06/`:

| Case | Result | The observation |
| --- | --- | --- |
| `TC-8.2-01` | PASS | the PO asked 1 min 38 s after the prompt; no Plan PR, no `split` record; the question named the units and Stories |
| `TC-8.2-02` | PASS | PR #19 at `17da2dd`, the `split` record's `sha` equal to that head, one record, the copy comment on the PR |
| `TC-8.2-03` | NOT RUN | this run's merge landed before the head could move, and an empty commit is an inside-unit change that merges on the verdict by design (AD-16). The case now adds a second work unit and asks at the new head; the refusal is unit-proved at `test_execute_request_usecase.py:611` |

What the run settled about the product: the head that merged past the record (`f69faa5`) is the runner's
own `approved_by:` commit, not a plan commit, so the merge at the recorded head was correct. Criterion 4's
live proof needs a head that leaves the approved unit, which the case now creates.

### Tests, one per criterion

| Criterion | File | Test |
| --- | --- | --- |
| 1 ask before the PR | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` | `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` |
| 2 one `split` record, copy on the PR, head covered | `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py` | `test_should_record_subject_split_with_the_plan_pr_as_copy_url_when_the_user_answers` |
| 3 unanswered: no PR, question in the pane, status counts Escalations | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` | `test_should_leave_the_question_in_the_pane_and_open_no_plan_pr_when_the_user_has_not_answered` |
| 4 moved head: `CF401`, ask again | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` and `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` | `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record`; existing `test_should_refuse_cf401_when_the_record_names_another_sha` (`:611`) |

How each test falsifies the Story, with its shape:

1. **Order, not words.** Read the approval section with `section("### The User's approval of the plan")`
   (`po_skill_section.py:9-22`) and join its lines. Act: `asked = text.index("Ask first")`,
   `opened = text.index("open the Plan PR")`, `recorded = text.index("`celestia decision record`")`,
   `merged = text.index("`celestia request merge`")`. Assert `asked < opened < recorded < merged`. Then
   read the whole skill and assert `text.index("Ask the split question") < text.index("`celestia pr open`")`,
   and that the ask step names "every work unit and Story", and that
   `section("### The next unit's plan")` holds "after the User answers". Arrange/Act/Assert, `target` only
   where a callable is under test.
2. **The record.** Build `RecordDecisionRequest.from_params` with a PO `Caller`, `subject: "split"`,
   `pr: 11`, `sha` of 40 hex characters, `work_unit: "epic-9"`, a plain-words `user_words`, `where` a
   session turn, against `repository(tmp_path, NOW)` and `FakeGitHub()`. Act: `target.execute(request)`.
   Assert `github.commented[0][0] == 11` (the copy went to the PR), the one record holds
   `subject == "split"`, `user_words` unchanged, `work_unit`, `pr`, `sha`, and `copy_url == COMMENT.url`,
   and `result.to_data()["copy_url"] == COMMENT.url`. The fake returns a fixed issue-comment URL
   (`fakes.py:13`), so the URL's own "names the PR" shape is proven live by `TC-8.2-02`, not here.
3. **The unanswered state.** Read the approval section as one line. Assert it holds "in your own pane",
   "Open no Plan PR", "record nothing", "`celestia status` counts open Escalations" and "you cannot open
   one", and that the section holds no instruction to open the PR before the ask (the criterion 1 order
   assertion covers that half). The status half itself stays covered by
   `test_get_status_usecase.py:258` and `:270`; no new count and no new test there.
4. **The moved head.** The gate test exists; do not duplicate it. The new skill test reads the approval
   section and asserts "When the PR head moves after the record, the merge refuses `CF401`", "ask the
   User again", "Record the answer again at", and that `"CF412"` does not appear in the section.

### Gate commands

From the repo root, in this order:

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

No design file changes, so no `designs/tools/` render or check run.

### UAT on the VM

Harness gate: **YES for all three cases.** The agent runs the real `celestia start`, types in the real
PO and Delivery Manager panes, reads the state records and the real PR, and never counts the product's
own report as the observation. No screen is needed: panes, records and `gh pr view` settle every check,
so the VM boots headless with `tart-box start`. One `start` serves all three cases, because each one
continues from the last; a `start` launches five real sessions and spends the day's Claude budget
(`current-situation-epic-8.md:42`).

**Setup, once, before the cases.** The change is a skill, and role skills reach a session through the
product repo's `.claude/skills/` at `origin/main` and `origin/staging` (`current-situation-epic-8.md:36`),
not through `.factory-runtime`. Commit `skills/factory-po/SKILL.md` to
`$PRODUCT_ROOT/.claude/skills/factory-po/SKILL.md`, push it, then reset the court as `TC-8.1-01` does
(keep `registry/runtime.json`). The first case refuses to start when
`git -C "$FACTORY_HOME/work/po" show HEAD:.claude/skills/factory-po/SKILL.md | grep -c "Ask the split question"`
is not `1`.

| Case | Command and setup | Evidence |
| --- | --- | --- |
| `TC-8.2-01` no Plan PR before the answer | In the fresh court, type `Plan the Blueprint.` into the PO pane and wait on the pane, not on a delay: `wait_until.sh 600 10 -- sh -c 'tmux -L celestia capture-pane -p -t "$PO_PANE" -S -40 \| grep -q "?$"'`. Then `zsh -lic 'gh pr list --state all --limit 100 --json number,headRefName,state'` in `$PRODUCT_ROOT` and `test ! -s "$STATE/.factory/decisions.jsonl"`. Capture the pane and check it names a work unit and a Story | `evidence/tc-8201-po-question.txt` (the question), `-prs.json` (no `plan/*` head), `-decisions.txt` (empty or no `split`), `-checks.txt` (`question True`, `no-plan-pr True`, `no-record True`, `names-unit-and-story True`) |
| `TC-8.2-02` one record at the approved head | Answer in the same pane with `tmux -L celestia send-keys -l -t "$PO_PANE" "Yes, go ahead with those Stories."` then `Enter`. Wait until a `plan/*` PR is listed and one `split` record exists: `wait_until.sh 900 10 -- sh -c 'grep -q "\"subject\": \"split\"" "$STATE/.factory/decisions.jsonl"'`. Read `gh pr view <n> --json number,headRefOid,baseRefName,url`, the record's own fields, and `gh pr view <n> --json comments` | `evidence/tc-8202-answer.txt`, `-pr.json` (base `staging`, `headRefOid`), `-decision.json` (`subject`, `user_words`, `work_unit`, `pr`, `sha`, `copy_url`), `-copy.json` (the comment on the PR), `-checks.txt` (`one-record True`, `sha-is-head True`, `copy-names-pr True`) |
| `TC-8.2-03` a moved head is refused | In the court from `TC-8.2-02`, move the head without changing the plan: one `git commit --allow-empty` in the PO's worktree (`git -C "$FACTORY_HOME/gate" worktree list --porcelain` finds it by the `plan/<slug>` branch) and push the branch with `-c credential.helper='!gh auth git-credential'`. Read the new head from `gh pr view <n> --json headRefOid`. Then ask the merge at the NEW head from the Delivery Manager's own pane, as `TC-8.1-02` does, with a script calling `"$CELESTIA" request --request-id uat:8.2:3 --action merge --pr <n> --sha <new> --work_unit <unit>`. Read the answer and the PR state | `evidence/tc-8203-new-head.txt`, `-refused.json` (code `CF401`), `-pr-after.json` (`state: OPEN`), `-decisions.jsonl` (still one `split` record, at the old head), `-checks.txt` (`cf401 True`, `still-open True`, `old-record-not-reused True`) |

What each case proves, in criterion order:

- `TC-8.2-01` proves criterion 1 and criterion 3's first half: the pane holds one question naming the
  units and Stories, no `plan/*` PR exists, no `decision.recorded` exists. The pane capture is the
  question; the PR list and the decisions log are the absence.
- `TC-8.2-02` proves criterion 2: exactly one `split` record whose `sha` is the PR's `headRefOid`, whose
  `work_unit` and `user_words` are the answer, and whose `copy_url` carries `pull/<n>` (the live PR
  comment URL; `TC-E2E-01` already checks this shape at
  `tests/uat/testcases/TC-E2E-01-the-user-workflow-from-the-tool-gate-to-a-clean-stop.md:216`).
- `TC-8.2-03` proves criterion 4's gate half: the merge at the moved head answers `CF401`, the PR stays
  open, and the old record still covers only the old head. A live re-ask by the PO after the Delivery
  Manager reports the refusal is read from the pane and recorded, but it is not a pass condition: it
  depends on two Agents' turns inside the case's window. The re-ask rule is text-pinned by
  `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record`.

Criterion 3's second half is covered without a case: `celestia status` counts open Escalations today
(`get_status_usecase.py:79-86`), `test_get_status_usecase.py:258` proves it, and the PO opens none
(`agent-commands.md:44`). `TC-8.2-01` can also copy `celestia status` into its evidence to show the
question is absent there while the pane holds it; treat that line as evidence, not a pass condition.

Both the VM and the court are restored before the run summary: the case's cleanup stops the Factory and
removes the state worktree as `TC-8.1-01` does; the VM is stopped with `tart-box stop`; `tart-box status`
and `tart list` are read last.

### Open questions

| Question | Answer, with the evidence |
| --- | --- |
| Does the merge gate already refuse a moved head with `CF401`, or does it need a change? | **It already does.** `_approval` raises `GRADE_BLOCKS_MERGE` = `CF401` when no record matches `pr`+`sha`+`work_unit` (`execute_request_usecase.py:1857-1868`, `error_codes.py:87-91`, `decision.py:60-72`). `test_execute_request_usecase.py:611-621` is the falsifier. A request that names a non-head answers `CF101` (`:1848-1855`), which is AD-16 step 1's stale-request answer, not the criterion's case |
| Does the record need a new field or a new writer for `subject: split`, `user_words`, `work_unit`, `copy_url`? | **No.** The request already carries every field (`record_decision_request.py:13-24`), the use case writes them (`record_decision_usecase.py:57-59`, `:74`) and the schema requires them for `split` (`P_DECISION.schema.json:7-13`, `:75-91`) |
| Does the status need a new count for the split question? | **No.** Criterion 3 names open Escalations, which `get_status_usecase.py:79-86` counts, and the PO may not open one (`agent-commands.md:44`), so the pane and the Handover Note are the question's home. A new count would need a vessel the design forbids |
| Does the question need its own record, such as a `help.opened` or an Escalation, so a restart keeps it? | **No new record.** The skill tells the PO to repeat the question in its Handover Note, which is an existing record the PO already writes (`SKILL.md:31-32`). Adding a vessel is the contract change the Story forbids |
| Is the record's `copy_url` over a PR's number really a PR URL? | **Yes, live.** `GitHubGhApi.comment` posts with `gh issue comment <n>` and returns the comment's `html_url` (`github_gh_api.py:139-142`); the live run's `TC-E2E-01` check asserts `pull/` in the record's `copy_url` and passed (`TC-E2E-01…md:216`, run `2026-11-10-04`). The unit fake returns a fixed issue URL (`fakes.py:13`), so the unit test asserts the copy's target number, and `TC-8.2-02` asserts the URL's shape |
| Which text contradicts "ask before the PR" today? | Three places: the approval loop starts from a PR comment (`SKILL.md:401-402`); `### The next unit's plan` says to open the Plan PR before the unit ends (`:421-422`); and `### The Plan PR` gives the open command with no precondition (`:365-372`). The four edits above close all three. `### Fix Stories first` needs no change: those PRs stay inside an approved unit and need no answer (`:348-350`, AD-16 step 2's `stay_refusal`) |

## Verification

Not run yet. Filled at the end of the Story: the four gate results at the Story's final commit, the
three UAT cases with PASS/FAIL/BLOCKED and the run folder under `tests/uat/run/<date>-<nn>/`.

## Deferred

| Item | Blocker |
| --- | --- |
| `skills/factory-delivery-manager/SKILL.md:330` still says a Plan PR's "head moved" answers `CF402`. The gate answers `CF401` at the moved head (`:1857-1868`) and `CF101` for a request that names a stale sha (`:1848-1855`); `CF402` is `staging` moving (`:1880-1889`). A confused DM sends the PO to rebase instead of back to the User | Outside this Story's one-skill scope. Needs a leader decision: fold it into Story 8.3's skill edit, or a `bmad-correct-course` note |
| `P_DECISION.schema.json:75-91` requires only `work_unit` for `split`, not `pr` and `sha`, while `approves_plan` needs both. A `split` record with no PR is schema-valid but approves no merge | Design file: a correction needs `bmad-correct-course`. Behaviour is safe, because the gate refuses such a record |
| `tests/uat/run/2026-11-29-05/` is cited as Story 8.1's PASS run (`current-situation-epic-8.md:12`, `spec-8-1-contacts-seed.md:293`) but is not in the repo; `tests/uat/run/` ends at `2026-11-11-01` | Record integrity, and Story 8.1's file is not this Story's to edit. The leader commits the folder or corrects the two citations |
