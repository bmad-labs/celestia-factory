# Triage — Story 9.11, round 1

Base `6d9e69c` (clauses 11-13 at `b1c6633`); reviewed head `1057388`.
Sources: `report-verify-9-11-r1.md`, `review-blind-hunter-r1-s9-11.md`,
`review-edge-cases-hunter-r1-s9-11.md`, `review-verification-gap-finder-r1-s9-11.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| T1 | blind, edge | high | `watch_github_usecase.py:336/342/347` append without the `find_by_request_id` guard used at `:245`. A User edit of the newest comment reuses the key with new `text`, `append` raises `CF104` before the cursor save, and the whole watch loop wedges forever. | Mirror `_watch_issues:245` in `_append_item`, `_append_plan_item` and `_report_silver`: on `REQUEST_ID_REUSED`, keep the first record when the content differs only by the body, or key the item by comment id plus its `updatedAt`. Test an edited comment: one item, cursor advances, no exception. |
| T2 | gap, blind | high | `github_gh_api.py:315` merges without `gh pr ready`; a draft Plan PR (RD-6) can never merge and the split flow dead-ends. No test refuses a draft. | Add the `gh pr ready <n>` egress row (clause 14, landing now), read `isDraft` in `read_pr`, and have the merge call `gh pr ready` first when the PR is a draft. The merge fake refuses a draft until ready; a test proves the ready call then the merge. |
| T3 | edge | medium | `quoted` caps lines, not characters: one 300 KB minified line gives a 300,227-char context (schema cap 20,000) and a PR comment over 65,536, so a Silver PR can never be graded. | Cap by characters as well as lines; keep the line and character bounds in named constants. Test one huge line. |
| T4 | blind | medium | `open_pull_request_request.py:57` accepts any `draft`/`assignee` value; a non-boolean or an empty login reaches `gh`. | Validate `draft` as a boolean and `assignee` as a non-empty login; refuse `CF101` with the field name. Test both. |
| T5 | blind | medium | `skills/factory-po/SKILL.md:73` contradicts the draft-PR rule, and a test pins the old text. | Fix the skill text and the test to the draft Plan PR with the read-back and question at the top. |
| T6 | blind | medium | The `CF208` message sends every Role to `escalation.open`, which the PO cannot use. | Design clause 15 (landing now): one sentence naming the Role's own path. Update the hook test. |
| T7 | blind | medium | `skills/factory-delivery-manager/SKILL.md` still tells the DM to read GitHub or an excerpt. | Remove the GitHub read; the words now arrive in the item `text`. |
| T8 | blind | medium | Inline review comments are unread; only `reviews[].body` reaches the item. | Read the inline comments of a review (`reviews[].comments` or `review_comments`) and include their bodies in the `user-review` text. Test one review with one inline comment. |
| T9 | blind | low | The 4000 cut is silent. | End a cut text with a short marker inside the cap. Test 4001 characters. |
| T10 | gap | medium | AC2's deny is tested on `review-lead` only. | Test every rendered `--settings` template: each denies `AskUserQuestion` with `CF208`. |
| T11 | gap | medium | AC4 proves one flag, not Escalation #44's two. | A test with two flags quotes both codes and two recommendations. |
| T12 | gap | low | The UAT is `NOT RUN` while the case says control and observation exist. | Accepted: the live leg needs a court and a real App comment; the case says so. Keep `NOT RUN`. |
| T13 | gap | low | AC3's "question at the top" has only skill-text proof. | Accepted for this Story; the live court case is the execution proof. Record it. |

## Not fixed here

T2 and T6 need design clauses 14/15; both are landing before the fix commit.
