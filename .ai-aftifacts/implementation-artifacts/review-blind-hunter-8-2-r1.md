# Review — Blind Hunter — Story 8.2, round 1

**Lens:** `blind-hunter`. Judge the diff as the instruction an Agent follows at run time.
**Target:** `git diff 81a3a61..6fcce09` on `feat/8-2-po-asks-first`.
**Head:** `6fcce09` — `feat(po): ask the split question before the Plan PR opens`.
**Environment:** `current-situation-epic-8.md`. Host macOS, repo working tree. VM not started.

**Scope read:** `skills/factory-po/SKILL.md`, `skills/factory-delivery-manager/SKILL.md`, the four test
files, the three UAT cases, `tests/uat/test-plan.md`. Contract sources read: `epics.md:2065-2085`
(Story 8.2), `ARCHITECTURE-SPINE.md` AD-16 `:456-470`, `execute_request_usecase.py:704-760`,
`:1848-1868`, `decision.py:60-72`, `record_decision_request.py:13-42`, `record_decision_usecase.py:112-131`.

**Gates run by me:** `pytest` on the four touched test files → `37 passed in 0.19s`. I did not run the
full suite, ruff, or node. No VM run, no UAT.

## Counts

| Severity | Count |
| --- | --- |
| High | 2 |
| Medium | 8 |
| Low | 6 |

## Findings

### High

- **H1** `skills/factory-po/SKILL.md:448` — "and one Plan PR whose read-back the User approves." — Fix:
  this is the look-ahead path, where defect D3 happened. It orders the read-back approval after the PR
  opens, two sentences after `:442-443` says "the Plan PR opens after the User answers". Write "and one
  Plan PR, opened after the User answers, whose read-back the User has read".
- **H2** `skills/factory-po/SKILL.md:370` — "Open this PR only after the User answered the split question
  in your pane" — Fix: the precondition is unconditional, but `### Fix Stories first` (`:351`) and the
  `main` → `staging` sync (`:485`) open a Plan PR inside an approved unit with no User answer (AD-16
  "Plan PR merge" step 2, FR-32). Scope it: "… unless the PR stays inside a work unit the User already
  approved". `## Plan:68` has the same absolute wording ("before any Plan PR").

### Medium

- **M1** `skills/factory-po/SKILL.md:419` — "Tell the Delivery Manager the PR, the SHA and the unit." and
  `:425` "When the PR head moves after the record, the merge refuses `CF401`." — Fix: name which SHA.
  The recorded SHA is stale after a move, and `_check_pr` (`execute_request_usecase.py:1850-1855`) then
  raises `INPUT_INVALID` = `CF101` (`error_codes.py:22-28`), not `CF401`. Step 5 (`:420-423`) maps no
  `CF101`, so the PO dead-ends on the code its own sequence produces. Say "the current PR head" and add
  "`CF101` means the request named an older SHA: read the head and request again at it".
- **M2** `skills/factory-delivery-manager/SKILL.md:329` — "A record that covers another head answers
  `CF401` too: the PR head moved after the User answered, so the PO asks the User again and records the
  answer at the new head." — Fix: the DM passes "that `sha`" from the PO (`:318-320`), so a moved head
  answers `CF101`, not `CF401`; the DM has no `CF101` recovery and retries. Also "asks the User again"
  is unconditional here, while the PO skill asks again only "when the new commit holds more than the
  User read" (`factory-po/SKILL.md:426`). Name both codes and match the condition.
- **M3** `skills/factory-po/SKILL.md:379` — "The PR body is the read-back the User approves" — Fix: under
  the new order the User approves the question before the PR exists. Write "the read-back the User
  approved before this PR opened; the body reports it".
- **M4** `skills/factory-po/SKILL.md:421` — "Record the answer again at the head the User approved" —
  Fix: the User never approves a head now; the PO records at the head. Write "at the head you recorded,
  or at the new head after the User reads the new commit".
- **M5** `skills/factory-po/SKILL.md:430` — "Read it, then record the corrected words at once, at the
  same head." — Fix: a second record at the same head contradicts "One record, at that head" (`:417-418`)
  and `approves_plan` returns the first match (`decision.py:60-72`), so the stale words still approve.
  Say what a correction is: a new record only after a commit at a new head, or a comment that changes no
  record. This is a design call; flag it to the leader.
- **M6** `skills/factory-po/SKILL.md:409` — "Repeat the question in your Handover Note, because a restart
  ends the session that holds the pane." — Fix: it names no command or scope, and Boot (`:31-32`) gives
  `--scope checkpoint` only "when the runner asks". An Agent waiting for an answer may defer the note and
  lose the question. Write "Before you stop, run `celestia handover write --scope checkpoint` with the
  question and the records you read."
- **M7** `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:83-99` — expected
  "Open no Plan PR", "record nothing" — Fix: phrase-only. The order test (`:71-77`) compares "Ask first"
  with the lowercase "open the Plan PR", so the negative rule may move after step 2 and both tests still
  pass. Add `assert asked < approval.index("Open no Plan PR") < opened`.
- **M8** `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py:237` — name
  `…with_the_plan_pr_as_copy_url…`, assertion `:271` `record.fields["copy_url"] == COMMENT.url` — Fix:
  `COMMENT.url` is `https://github.com/acme/shop/issues/57#issuecomment-1003` (`fakes.py:13`), an issue
  URL, so the test proves the copy target number only. AC 2's "`copy_url` naming the Plan PR" has no
  automated assertion. Give this test a fake that returns a `pull/11` URL, or rename it.

### Low

- **L1** `skills/factory-po/SKILL.md:415-416` — "`where` (your session id and the turn when the words
  came in your pane, or the GitHub link)" — Fix: no command or environment variable names a session id
  (`session_environment.py:49` has `FACTORY_AGENT_ID`, no session id). Name the source, or accept "the
  PO pane, turn N".
- **L2** `skills/factory-po/SKILL.md:414` — "Run `celestia decision record` with `subject: split` …" —
  Fix: the call description never names `request_id`, which `RecordDecisionRequest.from_params` requires
  (`record_decision_request.py:32`). Pre-existing in both places; add it here.
- **L3** `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_plan.py:81` — expected
  "`CF402`: `staging` moved past the branch point" — Fix: this is a substring of the old text too
  ("…, or the head moved"), so it does not guard the removal. Add
  `assert "or the head moved" not in plan`.
- **L4** `tests/uat/testcases/TC-8.2-01-no-plan-pr-before-the-answer.md:41` and
  `TC-8.2-02-one-record-at-the-approved-head.md:34` — "`designs/06-data-modeling/P_DECISION.schema.json`"
  and "`designs/06-data-modeling/decision.schema.json`" — Fix: `P_DECISION.schema.json` lives in
  `designs/02-factory-records/`; `06-data-modeling/` holds no `decision.schema.json`.
- **L5** `runtime/celestia/shared/files/repositories/test_po_skill_next_plan.py:33` — name
  `test_should_open_the_next_units_plan_pr_when_the_last_story_is_claimed` — Fix: the test now pins the
  opposite order ("the Plan PR opens after the User answers"). Rename to "ask before the next unit's Plan
  PR".
- **L6** `.ai-aftifacts/implementation-artifacts/report-build-8-2.md:41` — "`copy_url` equal to the PR
  comment URL" — Fix: the fake returns an issue URL (`fakes.py:13`). Say "the comment URL the fake
  returns; the PR shape is TC-8.2-02's".

## The six questions

1. **Ambiguous step, or a way to open the PR first?** No path to the PR first inside the approval loop
   itself. Two ambiguities do remain: which SHA step 4 gives the DM (M1), and the unanswered restart
   state (M6). The unconditional precondition (H2) is the reverse defect: it blocks a Plan PR that needs
   no answer.
2. **Surviving sentence that says the User answers on the PR?** Yes: `:448` (H1), `:379` (M3), plus
   "the head the User approved" `:421` (M4) and "approve the new head" `:423`. The copy sentence
   (`:417`, `:429-430`) is about correction, not approval, and is consistent.
3. **Do the pinned step names match the steps an Agent reads, in order?** Yes for the four anchors: "Ask
   first" (step 1) → "open the Plan PR" (step 2) → "`celestia decision record`" (step 3) →
   "`celestia request merge`" (step 4), `APPROVAL_STEPS` phrases all present. Step 5 and the moved-head
   paragraph are not order-pinned, and `APPROVAL_STEPS` still calls "`user-reply`" a step though it is
   now a correction note.
4. **Does the DM sentence break another DM instruction?** Yes: the DM's own `:318-320` passes the PO's
   `sha`, so `CF401` for "another head" is unreachable from the DM's call; the moved head answers
   `CF101`, which the DM section does not map (M2).
5. **Does `decision record` name the fields the use case accepts?** Yes for all five: `subject`, `pr`,
   `sha`, `work_unit`, `user_words` ("the User's words exactly"), plus `question` and `where`. The
   required `request_id` is not named (L2, pre-existing).
6. **Does a test assert a phrase so a reorder passes?** Yes: M7 (the no-PR rule is phrase-only) and M8
   (the copy URL is not the PR shape the name claims). L3 is a weak phrase pin, not an order test.

## Smell check on this diff

- **Duplicated Code** — `skills/factory-po/SKILL.md:379` and `:448` both state that the User approves the
  read-back; both are stale after the change, and fixing one leaves the other (H1, M3).
- **Divergent Change** — `skills/factory-po/SKILL.md` now carries two approval models: the numbered loop
  (question first) and the surviving read-back sentences (PR first).
- No Dead Code, no Speculative Generality. No production Python changed.

## Verification and limits

- Verified: the four touched test files pass (37 tests). Read the named contract files.
- Not verified: full suite, ruff, node, UAT, any VM state. No production behaviour exercised beyond the
  unit tests.
- Nothing left running: no VM start, no background process.
