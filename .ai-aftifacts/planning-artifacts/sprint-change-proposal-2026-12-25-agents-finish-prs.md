# Sprint change proposal: Agents finish their own PRs

Date: 2026-12-25. Status: approved by the User on 2026-12-25. Scope: moderate. Contract: `.ai-aftifacts/specs/spec-agents-finish-prs/SPEC.md`.

## 1. Issue

The User gets work that an Agent can do: close an old PR, merge a safe PR, look at a PR that needs no decision. Review comments stay open on GitHub after the fix.

## 2. Evidence

- No `celestia` command closes a PR. The Operations Director asked the User three times to close its own replaced Proposal.
- No runtime code resolves a review thread. The record `review.thread` has a design and no code that writes it: the rule "no grade while a thread is not agreed" (FR-10) is only a sentence in a Role skill.
- The owner Agent replies only when it does not agree with a finding. A fixed finding gets no answer.
- A `CODEOWNERS` line for all files makes GitHub ask the User for a review of every PR. The Factory itself asks for none.

## 3. Changes

### 3.1 Close a PR (CAP-1)

New command `celestia pr close`, method `agent.pr.close`: `request_id`, `number`, `reason`, optional `replaced_by`.

- Roles: PO, Architect, Operations Director, Delivery Manager.
- The runner closes a PR only when the Factory opened it and its body names the caller as its Agent. The Delivery Manager may also close a `story/*` or a `setup/*` PR, because a Dev session ends before its PR does. Else `CF303`.
- A PR with a question that the User did not answer yet is refused (`CF101`): the Agent waits for the answer.
- The runner posts the reason as one comment, then closes the PR. A repeated call changes nothing.

### 3.2 Call the User (CAP-2, CAP-3)

- The watch removes the assignment of the User when the question on that PR has its answer, or when its Escalation ended. A PR that only the User can merge (`Manual`, a draft) stays assigned.
- A comment, a PR text, an issue or a verdict that mentions the User's login is refused with `CF101`, except a comment with `question: true`.
- The Role skills say it once: finish your own PR; never ask the User to merge or close it when `user-call-rules.md` gives it to the Agents.

### 3.3 Review comments (CAP-4, CAP-5, CAP-6)

| Step | Who | How |
| --- | --- | --- |
| Finding | Review Lead | `celestia review verdict`, as today |
| Answer | the Agent that owns the PR; for a Story PR the Dev Agent | `celestia comment` with `in_reply_to`: `Done in <commit>`, or a question, or a reason |
| Settle | Review Lead | `celestia comment` with the new field `resolves: <comment_id>`: one reply, then the thread is resolved |

- `resolves` is for the Review Lead only, and only for a comment of its own finding. On an inline comment the runner calls the GraphQL mutation `resolveReviewThread`. A comment at PR level has no thread: the runner hides it with `minimizeComment` and the classifier `RESOLVED`.
- A Dev Agent with a question replies in the thread and tells the Delivery Manager, who asks the Review Lead. The Delivery Manager still contests a finding as FR-10 says.
- `celestia pr show` lists the open findings of the PR, and for each one who wrote last. The Review Lead reads it before each review, so a finding with no answer is seen.
- An `approve` verdict and each merge (Story, Plan, Retro, Proposal, design) are refused with the new code `CF415` `REVIEW_COMMENT_OPEN` while one finding is open. The message names it. A comment of the User does not count here: it has its own path.
- GitHub holds the state, so the record `review.thread` goes away.

### 3.4 Who approves, per grade (CAP-8)

Two new keys in `factory.toml`, which only the User can change:

| Key | Default | Meaning |
| --- | --- | --- |
| `gold_approver` | `"factory"` | `"factory"`: a Gold Story PR merges by itself. `"user"`: it waits for the User, with the same question a Silver PR has |
| `silver_approver` | `"user"` | `"user"`: a Silver Story PR waits for the User. `"factory"`: it merges after the approve verdict of the Review Lead, with no question |

- Any other value is refused (`CF608`). There is no key for Bronze: it never merges.
- The runner reads the key at the grade and at the merge. An open question ends when a change of the key makes it needless.
- With `silver_approver = "factory"`, a change of a technical design file in a Story PR also merges without the User.
- A Setup PR does not change: the User merges it.

### 3.5 Install notice (CAP-7)

`npx celestia-factory install` prints one line when a `CODEOWNERS` file gives `*` to an owner: the file, the effect and the remedy. It changes nothing in the file.

## 4. Document edits

| Artifact | Change |
| --- | --- |
| PRD FR-10 | the owner Agent answers every comment; the Review Lead resolves it; no merge with an open comment |
| PRD FR-12, FR-33 | "Gold merges by itself, Silver after the User" becomes the default of the two keys |
| Spine AD-16 | merge step 1 names the two keys and `CF415`; the Plan, Retro and Proposal steps name `CF415` |
| Spine AD-22, AD-23 | the two keys; Story row "a changed design file always needs the User" becomes "is Silver" |
| Spine conventions table | the assignment ends with the answer; only the Agent that opened a PR closes it |
| `designs/README.md` | decision D33; the record `review.thread` leaves the catalog |
| `error-codes.md`, `configuration.md`, `modules.md`, `shared-domain.md`, `github.md` | the new code, keys, use case, rule and GitHub calls |
| `03-ingress-api` | `agent.pr.close`; `resolves` in `agent.comment`; open findings in `agent.pr.show` |
| `epics.md` | one new Epic with the three Stories below |

## 5. Stories, in this order

1. **Own PRs and calls:** 3.1, 3.2, 3.5.
2. **Who approves, per grade:** 3.4.
3. **Review comments:** 3.3. Its first step proves on the scratch repo that the Factory App may resolve a thread and hide a comment. When GitHub refuses, the design comes back to the User.

## 6. Limits

- An Agent can still write "please merge" in a comment with no mention. The skill forbids it; no program checks the meaning of a text.
- An open PR with old findings needs one settle round before it can merge.
- A product with Factory `config/` files from before keeps today's behaviour: both keys have a default.

## 7. Handoff

Developer. Done when each capability of the SPEC has a test, all tests pass and the design checks report no new problem.
