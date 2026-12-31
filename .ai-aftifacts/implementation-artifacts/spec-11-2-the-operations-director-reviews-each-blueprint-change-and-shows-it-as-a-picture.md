---
title: 'Story 11.2: The Operations Director reviews each Blueprint change and shows it as a picture'
type: 'feature'
created: '2026-12-30'
status: 'done'
baseline_commit: '522312f8723030229848caaa56371561daccc912'
route: 'dispatch'
review_loop_iteration: 0
context: ['{project-root}/.ai-aftifacts/implementation-artifacts/epic-11-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No Agent checks a Blueprint change against the User's direction, and the User has no quick way to see what a change does.

**Approach:** The Operations Director calls the new command `celestia blueprint review`. The runner posts one PR comment with a diagram, uses the answer in the grade, and shows the summary and the diagram in the daily issue after the merge.

## Boundaries & Constraints

**Always:**
- Input: `request_id`, `pr`, `sha`, `result` (`fits` or `conflicts`), `before`, `after`, `why`, `diagram`, and `conflicts_with` (the part of the intent or the Decision Record). `conflicts_with` is required with `conflicts` and refused with `fits`.
- One review per PR and head SHA. The record comes first, then the comment. A retry with the same input posts no second comment.
- A new head needs a new review.
- The review never replaces the Review Lead verdict, a check, the User-only paths or the User's setting.
- A PR that the User merged without a review still gets a row in the daily issue: its title, and the text that no review exists.

**Never:**
- No new setting. No automatic merge by the review. No removal of `Manual`: after a repaired conflict the User removes it, as today.
- No list of changes in `merge-proposal` (Story 11.5). No change of the User-only list (Story 11.3).
- No Mermaid renderer in the runner: it checks the form of the diagram, not its drawing.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Fits | open `blueprint/` PR at `sha` | record, one comment, answer `{pr, sha, grade, url}`; grade from the files | N/A |
| Conflicts | the same, `conflicts` | grade and label `bronze`; the comment names `conflicts_with` | N/A |
| Story PR with a design file | `fits` | record and comment; no label | N/A |
| Story PR, `conflicts` | the Delivery Manager asks for the grade | Bronze, `failed_checks` names the conflict; back to the Lab | N/A |
| No review at the head | `merge-proposal`, or `grade` of a Story PR with a design file | nothing merges, no grade is written | `CF304` names `celestia blueprint review`, the PR and the SHA |
| Story PR with no design file | `grade` | as today | N/A |
| Wrong Role | any other Role | nothing is written | `CF201` |
| Wrong PR | closed, moved head, or no Blueprint file | nothing is written | `CF101` names the cause |
| Other input, same PR and SHA | second call | first review stays | `CF104` |
| Bad text | a code fence in the diagram, an unknown diagram kind, a mention of the User | nothing is written | `CF101` names the field |
| Cut call | the record exists, the comment does not | the retry posts the comment | N/A |
| Merged by the Factory or the User | the next loop | one row, one closed block with summary and diagram, never twice | a failed read is tried on the next loop |

</frozen-after-approval>

## Code Map

- `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py` -- the pattern: file per PR and SHA, `CF104` on other input, marker search with `bot_login`, `refuse_mention`. Do not change it.
- `runtime/celestia/modules/delivery/usecases/pr_merge.py` -- `approved_verdict` is the pattern for "the review at this SHA or `CF304`"; both the merge and the Story grade use the new helper.
- `runtime/celestia/shared/domain/rules/blueprint_grade.py` -- add the review result; `conflicts` is Bronze. Callers: `merge_proposal_usecase.py` `_approved_grade`, `watch_github_usecase.py` `_grade_blueprint_changes`.
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:482` -- `_grade`: the review check stands beside `approved_verdict`, before any write; only the technical design globs count, not `change_proposal`.
- `runtime/celestia/shared/domain/rules/pr_grade.py` -- `_failed` lists each Bronze cause; add the conflict.
- `runtime/celestia/shared/domain/rules/change_issue.py` -- `Change`, `body`, `with_change` (one row per PR). The intro says "You approved none of them": wrong for a PR the User merged. GitHub refuses a body over 65536 characters.
- `runtime/celestia/modules/delivery/usecases/merge_proposal_usecase.py` -- `_add_change`; order of checks: AD-16.
- `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` -- `open_pulls` lists open PRs only. Keep the open Blueprint PR numbers in `github-watch.json`; a number that left the list and has `merged_at` gets a row on the day of its merge. An old file with no such key stays valid.
- `runtime/celestia/shared/domain/rules/user_message.py:49` -- how the runner writes Mermaid today.
- Contracts: `designs/02-factory-records/_catalog.json` + new `P_BLUEPRINT_REVIEW.schema.json`, `designs/03-ingress-api/_api.json`, `designs/06-data-modeling/change-issues.*` and `github-watch.*`; each schema has a runtime copy that must be equal. Generated files come from `render_records.py` and `render_api.py`.
- `runtime/celestia/shared/domain/rules/{agent_command_catalog,turn_outcome}.py`, `modules/delivery/delivery_{controller,module}.py`, `apps/runner_app.py` -- where a command is registered.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/blueprint_review.py` + test -- record path, comment text, key, diagram check -- one place for the merge, the grade, the watch and the issue
- [x] Record and command contracts, rendered files, runtime schema copies, `agent_command_catalog.py`, `turn_outcome.py` + tests -- the kind `blueprint.review` and the method `agent.blueprint.review`, Operations Director only
- [x] `runtime/celestia/modules/delivery/usecases/review_blueprint_usecase.py`, its request and presenter, controller, module, `runner_app.py` + tests -- the command
- [x] `blueprint_grade.py`, `pr_grade.py`, `pr_merge.py`, `merge_proposal_usecase.py`, `execute_request_usecase.py`, `watch_github_usecase.py` + tests -- grade and refusal
- [x] `change_issue.py`, `report_changes_usecase.py`, `github_watch.py`, `watch_github_usecase.py`, both snapshot schemas + tests -- the row and the closed block, also for a PR the User merged
- [x] `skills/factory-{operations-director,delivery-manager,architect,po}/SKILL.md` + prose tests -- when to review, how to compare with the intent and the Decision Records, one diagram example; the Delivery Manager asks for the review before the grade of a Story PR that changes a design file
- [x] `docs/setup-guide.md` -- where the User reads the summary and the diagram
- [x] `tests/uat/test-plan.md`, `tests/uat/testcases/TC-11.2-01-*.md`; `TC-11.1-01` gets a review before each merge -- proof on the VM

**Acceptance Criteria:**
- Given a review of the old head, when a new commit arrives, then the merge is refused until a review of the new head exists.
- Given two Blueprint merges on one day, when the loop ends, then the one issue shows two rows and two blocks.
- Given `.factory/` files of the release before, when the new runtime starts, then it reads them.

## Implementation Notes

- `runtime/celestia/shared/domain/rules/blueprint_review.py` holds the review once: path, key, text, diagram check. The merge, both grades, the watch and the daily issue read it there.
- Texts are stored on one line. An open code mark on another line can then not hide a mention of the User.
- `CF401` (the grade waits for the User) comes before `CF304` (no review), as AD-16 orders the checks.
- `github-watch.json` has the optional key `blueprint_prs`; a row in `change-issues.json` has the optional object `review`. A file of the release before has neither and still reads.
- A PR that has a row leaves `blueprint_prs` before the first GitHub read of the loop, so a closed issue never gives a second row.
- The issue body stays under 60000 characters. A picture that does not fit is left out, and one line names its PR.
- A `blueprint/` PR that holds only the change proposal can be reviewed, because it has a grade. One with no Blueprint file gets `CF101`.
- A PR that opens and merges between two loops of the watch is never seen open, so it gets no row.

## Spec Change Log

## Review Triage Log

Sources: B = blind hunter, E = edge-case hunter, V = verification gap. Pass 1.

| Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- |
| B1, E6: a row dated more than 7 days back opens an issue that the next loop drops | low | reject | Needs a runner that was off for 7 days, and only for a PR the User merged. The fix needs a new date in the file |
| B2: a review of an earlier head does not show when the User merges a newer one | medium | patch | "Update branch" on GitHub makes a new head. The text says that no review exists; it must say that none exists for the merged version |
| B3, B4: the comment stays missing when its first post fails and the retry has other words | medium | patch | `_record` raises `CF104` before `_comment`. The refusal must first post the comment of the stored review |
| E7: the same, after the PR moved or merged | low | reject | A new head gets a new review and comment; a merge right after a failed call is rare |
| B5: no way out of a wrong review | medium | patch | One review per SHA is frozen. The skill and `CF104` must name the way: a new commit |
| B6: the skill and the guide do not say that `Manual` stays after a repaired conflict | medium | patch | Only the spec says it |
| B7: the PO and Architect skills give no step for a conflict | medium | patch | They say `bronze` and nothing else |
| B8: `CF401` does not name the conflict | medium | patch | A design-only PR is Gold by its files, so the reader cannot see why it is Bronze |
| B9: `bronze_approver = "factory"` also merges a conflict | medium | patch | FR-33 wants it. The guide does not say it and no test holds it |
| B10: two texts promise a row for each Blueprint change | medium | patch | A Story PR gets no row; the criterion names a Blueprint Change PR only |
| B11: the schemas accept `fits` with `conflicts_with` | low | reject | One writer, and it checks the rule |
| B12: only the last 200 decisions are read | medium | patch | 200 is the maximum of `records tail`; `records search` reads all |
| B13, E5: a PR that opens and merges between two loops gets no row | low | reject | The User would have to merge within a minute of the opening. Needs a new GitHub read in each loop |
| B14: a diagram with a header only passes | low | reject | The spec asks for a check of the form only; a diagram on one line is valid Mermaid |
| B15, V-other 2: the VM runs are missing; no test of another Role | medium | patch | The VM run follows this review. The Role test joins V1 |
| E1: a `blueprint/` PR with no Blueprint file: the merge asks for a review and the review refuses | low | patch | The stop is right, the two texts contradict each other. `CF101` must say that the PR is on the wrong branch |
| E2, E3: a text that starts with a fence mark hides a mention or a record id from the check | medium | patch | The check reads the field alone; the comment puts `**Before:**` in front, so the fence is no fence there |
| E4: one unreadable review file stops the whole watch loop | medium | patch | `read` raises `ValueError` or `OSError`; `_grade_blueprint_changes` catches `FactoryError` only |
| E8: the new files are not on the User-only list | low | reject | The frozen block forbids a change of the list; Story 11.3 takes the Factory code off it |
| E9, V-other 1: two docstrings say "merged without the User" | low | patch | Stale by this change |
| V1: no test calls the command through the built runner | medium | patch | Two wrong wirings survived |
| V2: no test reads the `--json` field list of `gh pr list` | medium | patch | The list without `headRefOid` survived; real `gh` would then stop the watch |
| V3: the size test reads the constant it must protect | medium | patch | A limit of 90000 survived |
| V4: no custom layout in the Story grade test | medium | patch | `DEFAULT_LAYOUT` survived |
| V5: no test for a PR that the Factory did not open | medium | patch | Two broken guards survived |
| V6: the escape is tested for one text of four | medium | patch | Three breaks survived |
| V7: three failure paths of the watch have no test | low | patch, reject | The unreadable file joins E4. The two others need a disk fault on the cursor file |

## Verification

**Commands:**
- `ruff format --check`, `ruff check`, `pytest`, `node --test` as AGENTS.md section 9 names them -- expected: all pass
- `render_records.py`, `render_api.py`, `check_api.py`, `check_data.py`, `check_records_negative.py` from `designs/` -- expected: 0 problems

**Manual checks:**
- `TC-11.2-01` and `TC-11.1-01` on the VM. Render the skill's example diagram once with a real Mermaid tool.

**Results:**
- `ruff format --check`, `ruff check`: pass. `pytest`: 9266 passed. `node --test`: 122 passed.
- `check_records_negative.py`, `check_api.py`, `check_data.py`, `check_gh.py`: 0 problems.
- The example diagram of the Operations Director skill renders in the Mermaid Chart tool.
- `TC-11.2-01`, `TC-11.1-01`, `TC-9.30-01`, `TC-pq-03`: PASS on the VM (`tests/uat/run/2026-12-30-04/`).
