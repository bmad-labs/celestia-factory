---
id: SPEC-agents-finish-prs
companions:
  - user-call-rules.md
  - review-comment-flow.md
sources: []
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Agents finish their own PRs

## Why

**A pain to solve.** The User gets work that an Agent can do. Agents ask the User to merge or close a PR, assign the User, and the User gets a review request on every PR. In one product, the Operations Director asked the User three times to close its own PR, which a new version had replaced: no Agent has a way to close a PR. Review comments also stay open on GitHub after the fix, because no Agent answers "done" and nothing resolves them. The User then cannot see which PR needs a decision.

## Capabilities

- **CAP-1 Close your own PR**
  - **intent:** The Agent that opened a PR can close it without a merge when it is replaced, merged by another way, or not needed, and it says why on the PR.
  - **success:** The PR is closed, its last comment names the reason and the replacement if there is one, and the User got no mention, no assignment and no message. A request to close a PR of the User or of another Agent is refused.

- **CAP-2 Finish without the User**
  - **intent:** A PR that needs no decision of the User goes from open to merged by the work of the Agents only.
  - **success:** For each PR kind that `user-call-rules.md` gives to the Agents, the PR merges and its whole history on GitHub holds no assignment, no review request and no mention of the User.

- **CAP-3 Call the User only for a decision**
  - **intent:** The Factory calls the User only in the cases of `user-call-rules.md`, once per decision, on the place the decision is about.
  - **success:** The PR shows one comment with the question, the choices and the recommended choice, and the User is assigned. After the answer the assignment is gone. A PR text that mentions the User and is not such a question is refused, and nothing reaches GitHub.

- **CAP-4 Answer every review comment**
  - **intent:** The owner Agent answers each review comment in its own thread: done with the fixing commit, or a question, or a reason against it.
  - **success:** Before a new review starts, every open thread has a reply of the owner Agent that is newer than the last reply of the review Agent. When one has none, the review Agent sees that comment by number and asks the owner Agent, so no PR waits in silence. A "done" reply names a commit that is on the PR.

- **CAP-5 Settle and resolve**
  - **intent:** The review Agent reads each reply, checks it, replies, and resolves the thread when the point is finished.
  - **success:** A finished thread shows as resolved on GitHub. A thread with a wrong or missing fix stays open and has a reply that says what is missing. Only the review Agent's side resolves a thread.

- **CAP-6 No merge with an open point**
  - **intent:** The Factory merges a PR only when every review thread of the Factory is resolved.
  - **success:** A merge request on a PR with one open Factory thread is refused, and the refusal names the thread. The same request passes after the thread is resolved.

- **CAP-7 Show what calls the User by itself**
  - **intent:** The install tells the User when a setting of the repo calls the User on every PR.
  - **success:** On a repo whose `CODEOWNERS` gives all files to the User, the install prints one line that names the file, the effect and the remedy. It changes nothing in that file.

- **CAP-8 Set who approves, per grade**
  - **intent:** The User sets for each PR Grade who approves the merge: the Factory or the User.
  - **success:** With the defaults, a Gold PR merges without the User and a Silver PR asks the User. After the User changes one grade, the next PR of that grade follows the new value, and the other grade does not change. A Bronze PR never merges, and a config that names Bronze or an unknown value is refused.

## Constraints

- Every GitHub write goes through the runner with the App identity; an Agent never writes with `gh`.
- Each close, reply and resolve is safe to repeat: a second call with the same request changes nothing.
- The Factory closes only its own PRs and resolves only threads its review Agent opened. A thread or PR of the User stays open until the User ends it.
- User-only paths (AD-9), a change of scope, and a Release to `main` stay with the User. `director_merges_proposals` and the setting per grade are the User's: no Agent merges a change of them.
- A thread with no agreement keeps the limit of 10 exchanges, then becomes one question to the User (FR-10).
- A message that calls the User follows the plain in-place rule of FR-20.

## Non-goals

- No change of which paths are User-only.
- No merge to `main` of a Release without the User.
- No new channel to the User beside GitHub.
- No automatic close of a GitHub issue of the User.

## Success signal

- For one working day, every PR that is assigned to the User holds a question only the User can answer. No PR of an Agent waits for the User to close it, and no merged PR has an open review thread.

## Assumptions

- The owner Agent is the Agent that opened the PR: the Dev Agent for a Story, the PO for a plan, the Architect for a design, the Operations Director for a Proposal. Today the Delivery Manager answers for a Story PR.
- The daily issue `Blueprint Changed — <date>` stays assigned to the User, because the User asked for it.
- The review Agent is the Review Lead.
- The setting per grade covers a Story PR, the only PR kind with a grade. Proposals and design changes keep `director_merges_proposals`.
