# Sprint Change Proposal — the Operations Director updates the Factory and the design

Status: approved by the User on 2026-12-24. The document edits of section 4 are applied.

## 1. Issue summary

The Operations Director writes each change to the Factory itself, but only the User could merge it. On 2026-12-24 the User merged 35 PRs by hand in one product: 22 Proposals, 8 Blueprint Change PRs and 5 Setup PRs. SM-1 wants the User to be interrupted rarely.

The User decided on 2026-12-24:

- The Operations Director has the role and the responsibility to update the Factory itself.
- Safety and money stay with the User (option A).
- Design changes merge without the User too: architecture and technical design (option B). The intent, the PRD and the holdouts stay with the User.
- One issue per day, "Blueprint Changed", lists every change of that day for the User's review.

This replaces the decision Q24 of the intent, "the user approves every change to factory rules, agent settings and skills".

Two facts shape the design:

- An installed product holds no Factory tests, because the installer copies none. A merged Proposal is untested code that runs every Agent.
- Each deployed runtime restarts every Agent. 22 merges in one day are up to 22 restarts.

## 2. Impact analysis

| Area | Impact |
| --- | --- |
| Epic 9 | Two new Stories, 9.29 and 9.30. No other Story changes |
| Intent | FR-8.3 AC3 and its Q24 decision |
| PRD | UJ-4, §4.8, FR-25, FR-26, the "dark factory" line, SM-1, NFR-2 |
| Spine | AD-1, AD-7, AD-9, AD-14, AD-16, AD-21, AD-22, AD-23 |
| Designs | D32 in `README.md`; `configuration.md`, `modules.md`, `shared-domain.md`, `_api.json`, `_catalog.json`, `github.md`, `macos-host.md`, `factory-config.schema.json`, `change-issues.schema.json` |
| Skills | `factory-operations-director`, `factory-review-lead`, `factory-architect`, `factory-po` |
| MVP scope | Same scope. One approval step moves from the User to the runner's checks |

## 3. Approach

Direct adjustment: two Stories in Epic 9, 9.29 first, because it bounds the risk of 9.30. No rollback and no scope cut. Scope class: moderate. Risk: medium, because a wrong merge can stop every Agent.

1. The Operations Director opens a Proposal PR, or the Architect opens a design PR and tells the Operations Director.
2. The runner compares the changed paths with the User-only paths (AD-9). One match: the PR gets the label `Manual` and waits for the User.
3. No match: the Operations Director asks the Review Lead, who reviews the head and submits a verdict.
4. After `approve`, the Operations Director requests `merge-proposal`. The runner makes the checks of AD-16 in their order and merges at that head.
5. The runner writes the change into the day's issue. The User's comment there goes to the Operations Director, who opens a revert when the User asks for one.
6. The deploy follows the start check, at most once per 60 minutes. A runtime that does not complete a loop in 3 starts is replaced by the last good one.

**The User keeps control.** The label `Manual` on a PR holds it for the User. `director_merges_proposals = false`, the default, returns to the old flow.

**Measured on the PRs of 2026-12-24.** 16 of the 22 Proposals and 7 of the 8 Blueprint Change PRs would merge without the User.

**Limit of the User-only list.** It stops an honest mistake, not an Agent that wants to go around it. The Review Lead sends back a change that weakens an approval, a permission or a budget rule from any file. The hard wall is the post-MVP GitHub rulesets and the VM (AD-7, AD-15).

### Options not taken

- Merge everything, with no User-only path: an Agent could raise the budget or remove an approval rule.
- One collected Proposal PR for the User: fewer PRs, but the User still approves each one.
- One merge time per hour: the merges would wait too. The interval between two deploys gives the same few restarts.

## 4. Detailed change proposals

The edits stand in the documents of section 2, and git shows each one before and after. The rules live in one place each: the User-only paths and the deploy interval in AD-9, the launcher in AD-1, the merge checks in AD-16, the review in AD-21, the issue in `github.md`, the acceptance criteria in Stories 9.29 and 9.30.

## 5. Implementation handoff

- **Scope:** moderate. The Developer agent builds both Stories with `bmad-build`, 9.29 first.
- **Switch:** the shipped default is `false`. The User sets it to `true` in the product's `factory.toml`.
- **Success:** each acceptance criterion has a passing test; the way back and one `merge-proposal` run on the test VM against the scratch repo; the count of PRs the User merges falls to the User-only ones.
- **Not in this change:** Setup PRs and changes of the intent, the PRD or the holdouts still wait for the User.
