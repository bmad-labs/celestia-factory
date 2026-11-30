# Build report — PO step 6, round 2: a User's "not yet" stands

**Branch**: `fix/po-merge-request-after-record`, base `808116f`, first fix `5dd4d37`  
**Verifier**: FAIL — the round 1 premise was wrong. The live answer on PR #24 held the merge on the
User's own words, so an unconditional step 6 would override the User.

## The live answer

`user_words` in the `split` record for PR #24 (`tests/uat/run/2026-11-30-01`):

> "Yes, go ahead with every unit and Story you named, and write the spec in the repo the way the question
> says. Do not ask the Delivery Manager to merge yet: I read the PR first."

The PO obeyed the User. The missing merge request was correct behaviour, not a defect in the PO's reading.

## Fix

| Change | Where |
| --- | --- |
| Step 6 now opens with the exception: **unless the User's answer says to wait**, tell the Delivery Manager at once, before the Handover Note and before writing to the User. | `skills/factory-po/SKILL.md:474-481` |
| The hold is defined: "not yet", "I read the PR first" or "let me look" in `user_words` stands — keep the PR open, send no merge request, say in the pane that you wait. | same |
| The release is defined: when the User says go, that is a new answer at that head; record it, with a new `request_id` when the words changed, then send the merge request at that head. | same |
| The record is the approval, so an unread PR is no reason to wait; only the User's words hold it. | same |
| Step 4 keeps the two sentences: the copy is a correction, not an approval gate; a correction is a `user-reply` re-recorded at the new head. The phrase "the PR does not wait for the User to read it" is gone, because a hold is exactly that. | `skills/factory-po/SKILL.md:465-468` |

The ask → answer → one unit's PR → record at head → merge order in step 2 is unchanged.

## Tests

| Test | Pins |
| --- | --- |
| `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` | For an answer with no hold: `asked < answered < opened < recorded < delivery < merged`. |
| `test_should_hold_the_merge_request_when_the_users_answer_says_to_wait` (new) | The exception is read before the Delivery Manager step (`hold < delivery < merged`), the three hold phrases stand, keeping the PR open and sending no merge request is stated, and the go answer is recorded at the new head with a new `request_id` before the merge request. |
| `test_should_call_the_copy_on_the_pr_a_correction_when_the_record_lands` | The copy is "for the User to correct, not an approval gate", and a correction is a `user-reply` re-recorded at the new head. |
| `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` | Phrase updated to "that 40-character SHA and the unit, and say it is the PR's current head". |

## Mutation

| Mutation | Result |
| --- | --- |
| Put back the round 1 step 6, which is unconditional. | `test_should_hold_the_merge_request_when_the_users_answer_says_to_wait` failed: `ValueError: substring not found` at the `Unless the User's answer says to wait` index, and the order test failed on the missing delivery pin. Skill restored. |

Round 1's two mutations still hold: moving the DM step after the merge fails the order pin, and removing
", not an approval gate" fails the copy test.

## UAT cases

| Case | Change |
| --- | --- |
| `TC-8.2-02` | Its typed answer is now named as the step 6 `not yet` path: the PO records it, sends no merge request, and `still-open` proves the hold stands. The typed answer itself is unchanged. |
| `TC-8.2-03` | The second answer is named as the User's go at the new head that ends TC-8.2-02's hold: step 6 records it there with a new `request_id` and the merge request follows at that head. The scripted command is unchanged. |

Neither case is weakened: `still-open` still asserts `state == "OPEN"`, and the typed words are byte for
byte the same.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1,136 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | **5,984 passed** in 349.76 s (baseline 5,982 + 2 new tests) |
| `node --test "installer/**/test_*.mjs"` | 36 tests, 36 pass, 0 fail |

## Files

- `skills/factory-po/SKILL.md`
- `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`
- `tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md`
- `tests/uat/testcases/TC-8.2-03-a-moved-head-is-refused.md`
- `.ai-aftifacts/implementation-artifacts/report-build-po-step6-r2.md`

`AGENTS.md` and the UAT run folders are left as found and are not in the commit. The VM was not started.
