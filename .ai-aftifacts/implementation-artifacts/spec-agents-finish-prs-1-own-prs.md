---
title: 'Agents close their own PRs and call the User only with a question'
type: 'feature'
created: '2026-12-25'
status: 'done'
baseline_commit: 'dc8a838ae7cba77e7fcaad8b55ae9bcda0024c2b'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No Agent can close a PR, so Agents ask the User to do it. The User stays assigned after the answer, and a mention or a `CODEOWNERS` line calls the User with no question.

**Approach:** Sections 3.1, 3.2 and 3.5 of `sprint-change-proposal-2026-12-25-agents-finish-prs.md`, which the User approved: `celestia pr close`, an assignment that ends with the answer, a refused mention, and one line at install.

## Boundaries & Constraints

**Always:** The runner writes to GitHub, and a repeated call changes nothing. A PR that only the User can merge keeps its assignment.

**Never:** Close a PR of the User or of another Agent. Change `CODEOWNERS`. Change which paths are User-only.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Own PR replaced | open PR, marker names the caller, `replaced_by` | one comment with the reason and the new PR, then closed | N/A |
| Story PR | caller is the Delivery Manager, branch `story/*` | closed | N/A |
| Not the caller's PR | other marker, no marker, or author is not the Factory App | nothing written | `CF303` |
| Question waits | the User wrote nothing since the question on the PR | nothing written | `CF101` |
| Merged PR | state `MERGED` | nothing written | `CF101` |
| Repeated call | the PR is closed | nothing written, same answer | N/A |
| Mention | a comment without `question`, a PR text, a close reason or a verdict names `@<login>` outside code | nothing written | `CF101` |
| Answered question | the User wrote after the question, or its Escalation ended | the watch removes the assignment | logged, next loop tries again |
| PR waits for the User | label `Manual`, a draft, or a PR the User must merge | the assignment stays | N/A |
| `CODEOWNERS` | the file GitHub reads has a `*` line with an owner | the install prints one line | N/A |

</frozen-after-approval>

## Code Map

- `shared/domain/rules/github_writes.py` -- `ask_once` reads who answered; reuse for "does a question wait"; the PR marker names the owner Agent
- `shared/domain/rules/user_message.py` -- text checks; add the mention check
- `shared/api/impl/github_gh_api.py`, `shared/domain/apis/github_api.py`, `shared/domain/types/github_objects.py` -- `close_pr`, `unassign`, author of a PR, assignees and draft of an open PR
- `modules/github_writes/` -- new `ClosePrUseCase`; comment and PR text checks
- `modules/story/usecases/submit_verdict_usecase.py` -- the verdict's text check needs the config
- `modules/observing/usecases/watch_github_usecase.py` -- `_label_manual` reads each open PR; the assignment ends there
- `installer/install.mjs`, `skills/factory-*/SKILL.md`
- `designs/03-ingress-api/_api.json` -- source of the generated command catalog

## Tasks & Acceptance

**Execution:**
- [x] Rules, types and the GitHub adapter, with tests
- [x] `ClosePrUseCase`, controller, module, `runner_app.py`, contract and generated files
- [x] Mention check in comment, PR, close and verdict
- [x] The watch ends the assignment
- [x] Installer line, Role skills, design text and Epic

**Acceptance Criteria:**
- Given the matrix, when each row runs, then a test shows the result.
- Given the real `gh` 2.103.0, when it reads a PR of an App, then the author reads as the adapter expects.

## Implementation Notes

- The watch decides from the words on the PR, as `ask_once` does: any word of the User after the question ends the wait.

## Spec Change Log

## Review Triage Log

| Id | Layer | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| R-1 | blind, edge | Nobody but the User can close a `setup/*` PR | medium | patch | `dev` is no caller of `agent.pr.close`; the DM now closes `story/*` and `setup/*` |
| R-2 | blind, edge | The mention check misses `_@login_`, two backticks in two paragraphs, and a code span next to the mention; it refuses `@login/pkg` | medium | patch | each text ran through `mention_problem`; each is a test row now |
| R-3 | edge | The check reads the reason and the finding in another form than GitHub gets | low | patch | the verdict checks `inline_body`; the reason starts its own paragraph and ends with a closed fence |
| R-4 | blind, edge, verification | `issue open` and the Agent words of `decision record` could mention the User | medium | patch | both answer `CF101` now |
| R-5 | blind | A line the User adds under the PR text locks the opener out (`CF303`) | medium | patch | `pr_owner` reads the last marker anywhere in the text |
| R-6 | verification | No test for: a second question, a review as answer, a comment with more than one key, an ended Escalation at close, a failed reason, a change the Director merges, a mention in `cites` | medium | patch | table test of `question_waits` and one test per use case |
| R-7 | blind, edge | The installer misses `**` and `/**` | low | patch | `codeOwnersNote` reads the three patterns |
| R-8 | blind | The Dev, Review Lead and Validator skills do not name the mention rule; the DM skill does not say what happens to the Story after a close | low | patch | the rule is in the shared section of the seven skills |
| R-9 | blind, edge | A plain question that nobody needs any more still blocks the close until the User writes a word | low | defer | the approved Story says `CF101`; see `deferred-work.md` |
| R-10 | blind, edge | The watch ends an assignment that the User made on a PR with an answered question | low | accept | an open PR names no assigner; the User can use a label or a subscription |
| R-11 | blind, edge | A merge between the read and the close leaves the closing comment on a merged PR; an assignment made just before a question can end one loop early | low | accept | a window of about one second; no wrong merge and no lost notice, because GitHub sends the notice at the assignment |
| R-12 | blind | A merged or closed PR keeps its assignee when it ends before the next loop | low | accept | an ended PR sends no more requests |
| R-13 | blind | The split question of a draft Plan PR is in its text, so the PO can close that PR | low | accept | the close withdraws the question, and the comment says why |
| R-14 | edge | The fixed request id of the skill finds the old comment when a PR is reopened and closed again | low | accept | a reopened PR is rare; the PR still closes |

## Verification

**Commands:**
- The four commands of `AGENTS.md`, `check_api.py`, `check_data.py`, `check_settings.py`: all pass.

**Live reads with the real `gh` 2.103.0:** `gh pr view` and `gh pr list` with `--json author,assignees,isDraft` answer `app/<slug>` for a PR of an App, as the adapter expects. `gh pr close` with the token of the App closed a draft PR on the scratch repo.

**UAT:** no case. The harness needs a court with the new runtime and one PR per Role; no such run was made. The live proof of a close by an Agent is open.
