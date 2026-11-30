# Build report — PO step 6, round 3: the release at an unmoved head

**Branch**: `fix/po-merge-request-after-record`, base `808116f`, heads `5dd4d37`, `1a23d5c`  
**Verifier**: F1 — the round 2 release sentence asked for a second record at the same head, which
`SKILL.md:468` and `:495` forbid and `_approval` (`execute_request_usecase.py:1856-1862`) ignores.

## Fix

The hold lives in the User's words, not in a record field, so the record that was just written still
covers the PR, that head and the unit.

| Release | What step 6 now says |
| --- | --- |
| Head has not moved | The record already covers that PR, head and unit, so send the merge request at that head and write no second record. The PR stays open until then. |
| Head has moved | Commit and push, record the answer at the new head (no record covers it, so a new `request_id` is right), then send the merge request there. |

Deleted: "record it, with a new `request_id` when the words changed". `skills/factory-po/SKILL.md:476-482`.

Round 2 kept unchanged: the Delivery Manager is told at once unless the words hold; a "not yet"/"I read
the PR first"/"let me look" stands; the PR copy is a correction, not an approval gate.

## Tests

| Test | Change |
| --- | --- |
| `test_should_send_the_merge_request_at_the_recorded_head_when_the_hold_lifts` (new) | Same-head release sends the merge request and writes no second record; moved head records at the new head. Asserts "when the words changed" is absent. |
| `test_should_hold_the_merge_request_when_the_users_answer_says_to_wait` | Release expectation replaced with the same-head and moved-head sentences. |
| `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` | Unchanged: `asked < answered < opened < recorded < delivery < merged`. |

## Mutation

| Mutation | Result |
| --- | --- |
| Put back the round 2 release sentence ("record it, with a new `request_id` when the words changed"). | The new test failed (`assert ['the record already covers …'] == []`), and the hold test failed on the same missing release phrases. Skill restored. |

## UAT case

`TC-8.2-03` is the moved-head path, so its fresh record stays. The reason is corrected: the second answer
records because no record covers the new head, not because the words changed.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1,136 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | **5,985 passed** in 367.44 s (baseline 5,982 + 3 new tests) |
| `node --test "installer/**/test_*.mjs"` | 36 tests, 36 pass, 0 fail |

## Files

- `skills/factory-po/SKILL.md`
- `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`
- `tests/uat/testcases/TC-8.2-03-a-moved-head-is-refused.md`
- `.ai-aftifacts/implementation-artifacts/report-build-po-step6-r3.md`

`AGENTS.md`, the design folder, `epics.md` and production Python are untouched. The VM was not started.
