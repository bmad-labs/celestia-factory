---
title: 'Questions about a PR stay on the PR, once, and the grade is a label'
type: 'feature'
created: '2026-12-24'
status: 'done'
baseline_commit: '086fed58a52886a32a887c7f937c5856e8fade69'
route: 'dispatch'
review_loop_iteration: 0
context: ['{project-root}/AGENTS.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A question about a PR reaches the User two times: as a PR comment and as a new issue. An Agent also posts the same question again after a restart or a push. The PR Grade is text inside a comment, so the PR list does not show it.

**Approach:** A question about a PR is one comment on that PR, and the User answers there. An issue is only for a topic with no PR. The runner keeps one open question comment per place and edits it while the User has not answered. The runner shows the PR Grade as a label on the PR.

## Boundaries & Constraints

**Always:**
- An Escalation that names a `pr` lives on that PR: its record holds `issue` = `pr`. An Escalation with no `pr` stays a GitHub issue, as today.
- The runner assigns the PR to the User when it asks there. An assignment sends a GitHub notice.
- An open Escalation from before this change stays on its issue until it closes. A new Silver question for the same PR goes on the PR, and the old issue closes.
- One question comment per PR or issue, whichever Agent asks. The User has not commented or reviewed since: the runner edits the comment. The User has: a new question gets a new comment.
- The labels are `gold`, `silver`, `bronze`. A PR has at most one. It shows the last grade; the next grade replaces it.
- A PR that only the User can merge carries the label `Manual`: an open Factory PR whose base is the main branch and whose branch starts with `blueprint/`, `proposal/` or `setup/`. A PR that is already open gets it too. It is separate from the grade label, so a Setup PR can carry both.
- A label or assignment that fails is logged and never blocks a grade or a question.
- The Silver question still says what to check and why. It does not name the grade.
- On a Setup PR (base is the main branch) the Silver question says that the User presses Merge after reply 1, because the runner never merges it (`execute_request_usecase.py:1381`). It never says that the Factory merges it.

**Never:**
- Never call `close_issue` with a PR number: `gh issue close` could close the User's PR.
- No change to who approves, to the grade rules, or to the Decision Record and its copy on the PR.
- No grade label for a Plan, Blueprint or Proposal PR: the Factory does not grade them.
- No `Manual` label on a PR that the Factory merges (Story, Plan, Retro, Wiki), or on a PR that the Factory did not open.
- No cleanup of comments that already exist on GitHub.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Silver grade | Story PR, first grade | One question comment on the PR, label `silver`, PR assigned, no issue | Label fails: log, grade stands |
| New SHA, no answer | Silver again | Same comment edited, old record `superseded by <sha12>` | Edit fails: `CF501`, nothing closes, retry is safe |
| New SHA after an answer | User wrote "2: change X" | New comment | As above |
| Grade moves | `silver` to `gold` | Label `gold` only | Log |
| Escalation with `pr` | DM rescue | Comment on the PR; the answer reaches the DM once | PR merged or closed: `CF101` |
| Another question is open there | Second Escalation on the same PR | Refused; the message names the open question | `CF101` |
| Escalation closes | Record `issue` = `pr` | Record closes, PR stays open | N/A |
| PR merges or closes | Open question on it | Record closes, no GitHub close call | Read fails: log, next loop retries |
| Agent repeats a question | `celestia comment` with `question: true`, no answer yet | Same comment edited | N/A |
| PR for the User to merge | Open Blueprint, Proposal or Setup PR to the main branch, no `Manual` label | Label `Manual` added, within one loop | Log; the next loop tries again |
| PR has `Manual` already | Next loop | No GitHub write | N/A |
| Retry of one `request_id` | Any of the above | Same answer, no second write | N/A |

</frozen-after-approval>

## Code Map

Paths are under `runtime/celestia/`.

- `modules/delivery/usecases/execute_request_usecase.py` -- `_grade`, `_ask_silver` (remove), `_escalate_silver`, `_reopen_silver`, `_close_superseded` (must close an old issue when `issue != pr`), and `_close_silver_escalations` near `:1549` (the merge path; it calls `close_issue`).
- `shared/domain/rules/silver_review.py` -- remove `review_comment` and its headings; `escalation_context` keeps the quotes and loses the grade name.
- `shared/domain/rules/escalation.py` -- `EscalationAsk._replies` says "this issue"; name the place.
- `shared/domain/entities/escalation.py` -- add `on_pr`: `pr is not None and issue == pr`.
- `modules/help/usecases/open_escalation_usecase.py` -- `_comment_issue` is the base for the PR path.
- `modules/help/usecases/close_escalation_usecase.py` -- both paths call `close_issue`; guard with `on_pr`.
- `modules/help/usecases/record_decision_usecase.py` -- `_copy_target` returns `escalation.issue`; correct for a PR, no change.
- `modules/observing/usecases/watch_github_usecase.py` -- `_watch_escalations` and `_watch_silver` would both report one answer; `_close_merged_silver` calls `close_issue`.
- `shared/domain/rules/github_writes.py` -- `comment_once`, `outside_action_key`; reuse for the question key.
- `shared/domain/apis/github_api.py`, `shared/api/impl/github_gh_api.py` -- add edit comment and set label. `assign` exists. `gh issue view <pr>` reads a PR's comments and state (`OPEN`, `CLOSED`, `MERGED`), checked on this repo.
- `shared/domain/rules/agent_command_catalog.py` -- generated from `_api.json`; run `tools/render_agent_commands.py`.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/apis/github_api.py`, `shared/api/impl/github_gh_api.py` -- add `edit_comment` (`gh api repos/<r>/issues/comments/<id> --method PATCH`) and `set_grade_label` (create the labels with `--force`, then `gh pr edit --add-label --remove-label`)
- [x] `shared/domain/rules/github_writes.py` -- add one `ask_once` rule: find the open question comment of a place, then edit or post
- [x] `shared/domain/entities/escalation.py`, `rules/escalation.py`, `rules/silver_review.py` -- `on_pr`, the place in the reply text, no grade name
- [x] `modules/help/usecases/open_escalation_usecase.py`, `close_escalation_usecase.py` -- ask on the PR, assign, refuse a second question or a closed PR, never close a PR
- [x] `modules/delivery/usecases/execute_request_usecase.py` -- one Silver ask, label on every grade and on a repeated grade request
- [x] `modules/observing/usecases/watch_github_usecase.py` -- one inbox item per answer; also read PR reviews for a PR question; end the watch on `MERGED`
- [x] `modules/observing/usecases/watch_github_usecase.py`, `OpenPull`, `open_pulls` -- the loop lists the open PRs already; also read `baseRefName`, `labels` and `isCrossRepository` there, and add `Manual` where the rule asks for it. One place covers new PRs, open PRs and a failed first try. Reuse `MAIN_PR_KINDS` for the prefixes
- [x] `modules/github_writes/` (`post_comment_request.py`, `post_comment_usecase.py`) -- optional `question` field
- [x] `skills/factory-*/SKILL.md` -- a question about a PR names `pr`; send `question: true`; the PO does not post an open question again at boot
- [x] Planning docs -- PRD FR-17, FR-19, FR-33 and the Inbox term; `epics.md` FR-17, FR-19 and the Story ACs that name the issue; a Decision line in intent `fr.md`; spine conventions row; `designs/README.md`, `modules.md`, `github.md`, `_api.json`, `P_ESCALATION_OPENED`, `07-sequences/03-grade-and-merge.puml`; then run the renderers
- [x] `tests/uat/` -- update `TC-5.8-01`, `TC-9.25-01`, `TC-5.5-02`; add one case for the edit and one for the label
- [x] Unit tests beside each file -- one test per matrix row

**Acceptance Criteria:**
- Given an open question on a PR, when any path ends that question, then no test records a `close_issue` call with the PR number.
- Given an open Escalation on an issue from the old version, when the new runner starts, then the User can still answer it there and it still closes.

## Implementation Notes

- `ask_once` takes 10 parameters, as `comment_once` does. It raises `QuestionOpen`; each use case answers `CF101`.
- An Agent comment with `question: true` is refused `CF101` when it would replace the question of an unanswered Escalation.
- Only a GitHub comment or review counts as "the User answered since". An answer in an Agent's pane does not: the next question then edits the old comment.
- `Manual` goes only on a PR whose author is the Factory App (`app/<slug>` in `gh pr list`), so a `setup/` branch the User opened gets no label.
- The UAT harness needed one stand-in more: the runner reloads through launchd, and a launchd process does not see the stand-in `gh`.

## Spec Change Log

## Review Triage Log

| Finding | Claim | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- |
| Blind 1, Verification other 1 | `Manual` task ticked, no code | medium | patch | The snapshot held no code for it. `needs_manual_label` and `add_manual_label` exist in the tree now. |
| Blind 2 | Silver question stays open after a Gold or Bronze grade | medium | defer | `_grade` closes earlier Silver records only on a Silver grade. The code before this change did the same. |
| Blind 3 | An answered Silver question blocks the DM's rescue | high | patch | `_ask_on_pr` refuses on `is_open`, and "2: change X" writes no Decision Record. A `silver-pr` record would approve the merge, so the skill cannot write one. |
| Blind 4 | `CF101` says "no answer yet" after the User answered | medium | patch | Same root cause as Blind 3. |
| Blind 5, Edge 6 | A repeated grade request at an old SHA puts the old label back | medium | patch | The `existing` branch of `_grade` labels with the grade of the requested SHA. |
| Blind 6 | A repeated grade at an old SHA edits the live question back | medium | patch | `_reopen_silver` reads the PR and compares only its state, not `head_sha`. |
| Blind 7, Edge 4 | Another Agent's plain question is replaced | low | reject | Real, and the intent asks for it: one question comment, whichever Agent asks. |
| Blind 8 | Inline comments are missing from a `user-reply` | false | reject | The item names the review and tells the Agent to read that review. |
| Blind 9 | The PR state is read before the key lookup | low | reject | Needs a lost record and a merge between two tries; a merged PR waits for no answer. |
| Blind 10 | `set_grade_label` makes four writes for each grade | low | reject | About 4 s for each grade; a label cache adds state. |
| Blind 11 | `_label_grade` catches only `FactoryError` | low | reject | `_call` turns a failed `gh` command into `FactoryError`; no other error was shown. |
| Blind 12, Edge 8 | `target: issue` with a PR number | low | reject | A wrong call by the Agent; the check costs one more GitHub read for each question. |
| Blind 13 | A PR question has no `factory:escalation` label | false | reject | The intent names the assignment as the signal. |
| Blind 14 | An edit sends no GitHub notice | medium | patch | GitHub sends no notice for an edited comment. `github.md` must say so. |
| Blind 15, Verification other 2 | UAT uses a stand-in for GitHub and misses some paths | medium | defer | A live try needs the User's repository. |
| Blind 16 | Two docstrings are not wrapped | low | patch | Direct correction. |
| Edge 1 | A second Agent gets the User's old answer | high | patch | The cursor holds the time of the last message and `new_comments` uses `>=`; the item is new for that reader. |
| Edge 2 | An answer before a retried record is not delivered | low | reject | Needs a failed local write after the comment, and an answer before the retry. |
| Edge 3 | After the default is used, another question replaces the Silver one | medium | defer | `is_open` is false after 24 awake hours; the Silver PR still waits. |
| Edge 5 | The User answers between the read and the edit | low | reject | A window of one or two GitHub calls; a second read makes it smaller, not zero. |
| Edge 7 | `question: true` on a merged PR | low | reject | The skills tell the Agent to read the PR state first. |
| Edge 9 | `close` is refused after the PR merged | medium | patch | The watch closes the record first, then the close that the skill asks for answers `CF302`. |
| Verification 1 | No test reads the body of the PATCH | medium | patch | Filed evidence: an empty body passes all tests. |
| Verification 2 | No test for an old issue that does not close | medium | patch | Filed evidence. |
| Verification 3 | No test for two readers on a parked Silver PR | medium | patch | Filed evidence. |
| Verification 4 | Setup PR words tested only with `main` | medium | patch | Filed evidence. |
| Verification 5 | The package name in the flag line has no test | medium | patch | Filed evidence. |

## Design Notes

- "Open question" means `Escalation.is_open` and no comment or review by the User on the PR since the question. An answered question does not block the next one, also when no Decision Record exists: "2: change X" writes none.
- The runner's own Silver question is never refused, because a refusal would block the grade. When another unanswered Escalation is open on that PR, the Silver question gets its own comment and does not overwrite the other one.
- A question comment carries a hidden question mark in its marker, so any Agent's call finds it. "The User answered since" compares the User's comments and reviews with the time the question comment was created.
- An edit keeps the keys of the earlier requests in the marker. A late retry of an older `request_id` then finds its key and does not write the older text back.
- The Escalation layout is the one body for the Silver question. `review_comment` and the code that only it uses go away.
- `factory.toml` `main_branch` names the main branch; a Setup PR is a PR whose base is that branch.
- PR #21 (`fix/restart-reads-new-profiles`) is separate work. Do not touch the launch code here.
- Do not commit, push, or write to GitHub. The four commands and the design checks run locally only. `pytest -n 8` with `--with pytest-xdist` shortens the full run.
- The User approved the edits of the PRD, spine, design package, `epics.md` and intent `fr.md` that the tasks name, and no other planning edits. Keep company and product names of real users out of the repo; examples use `acme/shop`.

## Verification

**Commands:**
- The four commands in `AGENTS.md` "Commands" -- expected: all pass
- The checks in `designs/tools/README.md` -- expected: no new problem

**Manual checks:**
- UAT cases on the VM. If the VM is not reachable, record them as NOT RUN.

**Results, 2026-12-24:**
- UAT on `factory-lab`, run `tests/uat/run/2026-12-24-01/`: `TC-5.8-01` PASS, `TC-5.5-02` PASS, `TC-9.25-01` PASS (from the source tree), `TC-pq-01` PASS, `TC-pq-02` PASS.
- Second run, `tests/uat/run/2026-12-24-02/`, with the `Manual` label in the code: `TC-pq-02` PASS, `TC-pq-03` PASS.
- The cases use a stand-in `gh`. No case ran against real GitHub.
- Design checks: one problem in `05-claude-code-integration/hook-io.examples.json`, a file this change does not touch. All others pass.
