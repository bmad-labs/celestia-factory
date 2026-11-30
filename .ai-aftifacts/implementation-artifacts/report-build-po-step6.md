# Build report — PO step 6 is immediate

**Branch**: `fix/po-merge-request-after-record`, base `808116f`  
**Defect**: UAT run `2026-11-30-01`. The PO recorded the User's `split` answer at PR #24 head
`e98f4d3`, wrote a Handover Note about waiting for the User's read, and sent no merge request. No
`merge.requested` record exists.

## Fix

| Change | Where |
| --- | --- |
| Step 6 is now immediate and unconditional: tell the Delivery Manager **at once**, before the Handover Note and before writing to the User, with the PR, the 40-character SHA and the unit, saying it is the PR's current head. Adds: the record is the approval, so an open PR the User has not read is no reason to wait. | `skills/factory-po/SKILL.md:474-477` |
| Step 4 now says the copy on the PR is for the User to correct, **not an approval gate**, and that the PR does not wait for the User to read it. A correction arrives as a `user-reply` and is recorded again at the new head. | `skills/factory-po/SKILL.md:465-469` |

The ask → answer → one unit's PR → record at head → merge order in step 2 is unchanged.

## Tests

| Test | Pins |
| --- | --- |
| `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` | Order is now `asked < answered < opened < recorded < delivery < merged`; `delivery` is the phrase "Tell the Delivery Manager at once". |
| `test_should_call_the_copy_on_the_pr_a_correction_when_the_record_lands` (new) | The copy is "for the User to correct, not an approval gate", the PR "does not wait for the User to read it", and a correction "arrives as a `user-reply`, and you record it again at the new head". |
| `test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` | Phrase updated to "that 40-character SHA and the unit, and say it is the PR's current head" to match step 6. |

## Mutations

Each mutation was applied alone, the file test was run, and the skill was restored.

| Mutation | Result |
| --- | --- |
| Moved step 6's text after "It runs `celestia request merge` at that head." | `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` failed: `assert 3928 < 3889` (delivery after merge). |
| Removed ", not an approval gate" from step 4 | `test_should_call_the_copy_on_the_pr_a_correction_when_the_record_lands` failed at `assert missing == []`. |

## Gates

Run on the branch, after the restore:

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1,136 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | **5,983 passed** in 352.09 s (baseline 5,982 + 1 new test) |
| `node --test "installer/**/test_*.mjs"` | 36 tests, 36 pass, 0 fail |

## Files

- `skills/factory-po/SKILL.md`
- `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`
- `.ai-aftifacts/implementation-artifacts/report-build-po-step6.md`

`AGENTS.md` and the UAT run folders were left as found; they are not in the commit.
