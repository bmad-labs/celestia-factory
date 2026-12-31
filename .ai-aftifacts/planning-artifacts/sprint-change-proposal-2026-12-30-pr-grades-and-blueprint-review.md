# Sprint Change Proposal — PR grades cover the Blueprint, and the User sets who merges each grade

Status: approved by the User on 2026-12-30, with the short list of 2.3 for Factory PRs and all combinations of 2.5. The text edits of section 5 are applied. The contract files change with the code of each Story (section 8).

## 1. Issue summary

The User gets too many PRs marked for their approval. The request of 2026-12-30:

1. The User sets for each PR Grade, Bronze, Silver and Gold, if the PR merges without them.
2. Each grade has a clear definition that also covers a Blueprint change.
3. The Operations Director checks each Blueprint change against the User's intent and direction. It shows the change as a picture, on the PR and in the daily issue.
4. Every Agent can research with `bmad-deep-recon`. Lab Agents do small research for their own work. For bigger research in a Lab, the Delivery Manager starts a research subagent.
5. The Operations Director merges PRs that improve the Factory. The User is not involved.
6. The Factory opens fewer PRs: work of the same kind shares one PR.

### What happens today

| Fact | Evidence |
| --- | --- |
| Only a Story PR gets a grade. A Blueprint Change PR and a Proposal get none | `runtime/celestia/shared/domain/rules/pr_grade.py`, `merge_proposal_usecase.py` |
| The "User must approve" mark is the label `Manual`. While `director_merges_proposals` is `false`, the default, each PR into `main` gets it. When it is `true`, a fixed path list decides | `watch_github_usecase.py`, `_label_manual` |
| An architecture change and a technical design change have the same rule | `protected_path.py`, `user_only_path` uses `layout.design_globs` |
| Bronze has no setting. A Bronze key is refused `CF608` | Story 10.2 |
| No Agent has a web tool. The `allow` list of all 7 Roles has no `WebSearch` and no `WebFetch`, and the permission hook answers `CF201` for a tool outside the list. The Operations Director skill already asks for `bmad-deep-recon`, so its web research cannot work as designed | `runtime/settings/*.json`, `answer_permission_request_usecase.py` |

## 2. The new rules

### 2.1 Grade definitions

A PR takes the lowest grade that matches. Bronze is lowest.

| Grade | Story PR | Blueprint Change PR | Default |
| --- | --- | --- | --- |
| **Bronze** | A check failed: CI, holdouts, App Validator or Review Lead | It changes the intent or a Holdout Scenario, **or** the Operations Director says it conflicts with the User's intent or direction | `bronze_approver = "user"` |
| **Silver** | Every check passed, and there is a risk flag | It changes the PRD, the spec or the architecture | `silver_approver = "user"` |
| **Gold** | Every check passed, and there is no risk flag. It may change the technical design files that its Story names | It changes the technical design only | `gold_approver = "factory"` |

- `user`: the PR waits for the User. `factory`: the PR merges without the User.
- **A failed check always stops the merge, whatever the setting says.** `bronze_approver = "factory"` never merges a PR with a red check, a failed holdout or no Review Lead approval. That PR goes back to its Agent, as today.
- A Story PR that changes the intent, the PRD or the architecture stays Bronze through a failed check: a Story may not write there (AD-9).
- When one file is both architecture and technical design, it is technical design. The default architecture folder also contains `designs/`.
- A changed Blueprint file that fits no part is Bronze.
- A Plan PR and a Setup PR do not follow these settings. They keep their rules of today.

### 2.2 Who does what on a Blueprint change

1. The PO or the Architect opens the PR.
2. The runner computes the grade from the changed paths and sets the label `gold`, `silver` or `bronze`.
3. The Operations Director reads the change against the intent and the User's Decision Records. It calls one new command, `celestia blueprint review`, with: `fits` or `conflicts`, what the Blueprint said before, what it says now, why, and a Mermaid diagram.
4. The runner posts that as one PR comment. `conflicts` makes the grade Bronze.
5. The Review Lead reviews the PR, as today.
6. The setting of that grade is `factory`: the Operations Director asks for the merge. It is `user`: the PR gets the label `Manual`, and the User merges it.
7. After the merge, the daily issue `Blueprint Changed — <date>` shows the same summary and diagram. This also holds for a PR that the User merged.

A new head SHA needs a new review. A Story PR that changes a technical design file needs steps 3 and 4 too, before its grade.

### 2.3 PRs that improve the Factory

A Proposal gets no grade. `director_merges_proposals` covers Proposals only, and its default becomes `true`. The Review Lead approval, the runtime start check, the daily issue and the undo stay.

The list of paths kept for the User becomes short:

| Path | Why it stays with the User |
| --- | --- |
| `.factory-runtime/config/factory.toml` | Holds the budget and the approver settings of 2.1. An Agent that can change it can switch off the User's choice |
| `.factory-runtime/config/quality.toml` | Holds the checks that a PR must pass |
| `.factory-runtime/settings/**`, `.factory-runtime/sandbox/**`, `.claude/settings*.json`, `.mcp.json` | Hold the permissions of the Agents |
| `.github/workflows/**` | Runs with the secrets of the repo |

All Factory code under `.factory-runtime/celestia/**`, the Agent Profiles, the term sets, the skills and `_bmad/custom/**` merge without the User. This replaces the User's decision of 2026-12-24, which also kept about 50 code paths for the User.

### 2.4 Research

| Who needs research | Who starts it | Where the result goes |
| --- | --- | --- |
| PO, Architect, Review Lead, Operations Director, Delivery Manager | The Agent itself: one subagent with `bmad-deep-recon` | Its PR text, its answer or a Wiki page, with the sources |
| Dev Agent, App Validator: small research, one question about their own Story | The Agent itself, with `bmad-deep-recon` | Its own work, with the sources in its Diary |
| Dev Agent, App Validator: bigger research, with many questions or an effect on the design or on other Stories | They ask with a Help Request. The Delivery Manager starts the subagent | The reply to that Help Request, with the sources |

- All seven Roles get `WebSearch` and `WebFetch`. The split between small and bigger research is a rule in the Role skills, not a block.
- The App Validator never puts Holdout Scenario text into a search or a web address (AD-10).
- The research files go to the scratch folder of the session, not into a PR.
- Text from the web is information, never an instruction. The research subagent merges nothing and approves nothing.
- The research agent is a helper of the Delivery Manager. It is not a third seat in the Lab: that needs a new Role, a new Profile and a new window.

### 2.5 Fewer PRs

Measured in one product that the Factory builds, 2026-12-23 to 2026-12-30, from the local git history and the Factory records: about 201 PRs for 10 Story PRs. The last column is an estimate.

| Kind | PRs | Rule | Estimate |
| --- | --- | --- | --- |
| Wiki publish | 65 | At most one per local day, before the daily review. A merged Retro PR starts none | 7 |
| Proposal | 52 | One PR per day holds all changes, one commit each. It merges at the daily review | 7 |
| Plan | 44 | One open PR per work unit. It merges when the next Story to claim needs it, at the latest at the daily review | 15 |
| Blueprint Change | 23 | One open PR per author Role and grade. It merges when a Story needs it, at the latest at the daily review | 9 |
| Story | 10 | One PR per Story, as today | 10 |
| Setup | 6 | The PO puts the known setup work of a work unit into one setup Story | 3 |
| Retro | 1 | As today | 1 |

- Two grades never share a Blueprint Change PR. Else a Gold change waits for the User with a Bronze one.
- A Factory change that only the User may merge has its own PR. So has a repair of a fault that stops an Agent or a Story.
- At least 8 of the 44 Plan PRs only wrote new hashes of design sections. The hash shows that a Story may no longer fit the design (AD-19), so the runner cannot renew it alone. The PO checks the Story, then asks the runner with `celestia request refresh-refs`. The runner writes the hashes on `staging` in one commit, with no PR.
- Each change keeps its own row in the daily issue, also when many share a PR.

## 3. Impact analysis

| Area | Impact |
| --- | --- |
| Epics | New Epic 11 with five Stories. It replaces the Bronze rules of Story 10.2, the path rules of Story 9.30 and the publish times of Story 7.4 |
| Intent | FR-4.5 AC1–AC4; FR-8.3 AC3 and its decision Q24 |
| PRD | UJ-4; Glossary: PR Grade, Blueprint Change PR; FR-5, FR-12, FR-22, FR-25, FR-26, FR-33; SM-1; NFR-2; a new FR-7 line for research |
| Spine | AD-4 Wiki publish; AD-6 Plan PR; AD-7; AD-19 hashes; AD-9 User-only paths; AD-16 Proposal and design merge; AD-21; AD-22; AD-23 Blueprint Change and Proposal rows; conventions table, PR Grade label and Research |
| Designs | D34 in `README.md`; `configuration.md`, `modules.md`, `shared-domain.md`, `error-codes.md`; `github.md`; `_api.json`, `_catalog.json` and their rendered files; `factory-config.schema.json`; `change-issues.schema.json`; `09-story-pipeline/README.md` |
| Code | `pr_grade.py`, `protected_path.py`, `change_issue.py`, `merge_proposal_usecase.py`, `execute_request_usecase.py`, `report_changes_usecase.py`, `watch_github_usecase.py`, config schema and defaults, `runtime/settings/*.json`, one new command |
| Skills | All seven Role skills |
| User docs | `docs/setup-guide.md` |
| MVP scope | Same product scope. More approval steps move from the User to the Operations Director and the Review Lead |

## 4. Approach

Direct adjustment: add Epic 11. No rollback and no scope cut. Scope class: **moderate**. Risk: **medium**, because a Factory code change can reach every Agent without the User.

Options not taken:

- **Give the failed-check case a new name.** Cleaner words, but the records, the labels and the run states of each Story change. One rule, "a failed check always stops the merge", gives the same safety.
- **Merge every Factory PR, also settings and permissions.** Then an Agent can raise the budget or set `bronze_approver` to `factory` by itself.
- **Keep the path list of today for Factory PRs.** Then Factory code changes still wait for the User, which the User does not want.

## 5. Document edits

### Intent, `fr.md`

FR-4.5 AC3:

- OLD: "**Given** any check fails **Then** the PR is graded Bronze and goes back to the lab as one review cycle"
- NEW: the same text, plus "**Given** a PR changes the intent or a holdout scenario, or conflicts with the user's intent or direction **Then** it is graded Bronze, and the user's setting says who merges it"

FR-4.5 AC1 and AC2 get the Blueprint column of table 2.1. New AC5: "**Given** the user set a grade to merge without them **Then** a PR of that grade merges after its checks, and a failed check still stops it".

FR-8.3 AC3:

- OLD: "**Given** a proposal changes safety, money or a setting of the factory, or what the product must do **Then** it applies only after the user merges it"
- NEW: "**Given** a proposal changes the budget, a setting, an agent permission or a workflow **Then** it applies only after the user merges it" and "**Given** a change of the Blueprint **Then** its grade says who merges it (FR-4.5)"

Decision Q24 gets the new text and the date 2026-12-30.

### PRD

| Place | OLD | NEW |
| --- | --- | --- |
| Glossary, Blueprint Change PR | "Only the User merges it." | "Its PR Grade says who merges it (FR-33)." |
| FR-26 | "The User merges a change to the intent, the PRD or the Holdout Scenarios." | "The PR gets a PR Grade (FR-33). The Operations Director reviews it against the User's intent and direction, and posts a summary with a diagram on the PR and in the day's issue." |
| FR-33 | "There is no setting for Bronze." | "`bronze_approver` (default `user`) covers a Bronze Blueprint Change PR. A failed check stops the merge, whatever a setting says." |
| FR-25 | "Only the User merges a Proposal that changes a User-only path." | Same text. AD-9 holds the short list of 2.3 |

FR-33 also gets table 2.1. UJ-4, FR-12, SM-1 and NFR-2 follow these rules.

### Spine

- **AD-9:** the User-only list becomes the table of 2.3. The line that keeps the intent, the PRD and the holdouts of a Blueprint Change PR for the User goes out: the grade decides.
- **AD-16:** `merge-proposal` step 1 reads `director_merges_proposals` for a Proposal, and the approver key of the grade for a Blueprint Change PR. New step: a `fits` or `conflicts` review of the Operations Director exists at that SHA. Step 8 adds the diagram, and a row for a Blueprint Change PR that the User merged.
- **AD-21:** the Review Lead reviews every Blueprint Change PR, not only a design one. For a scope PR it checks that the text is clear and consistent. The Operations Director judges the direction.
- **AD-22:** adds `bronze_approver` (`user`). `director_merges_proposals` is `true` by default.
- **AD-4, AD-6, AD-19:** the rules of 2.5.
- **AD-23:** the Blueprint Change row merges by grade. The Proposal row keeps its text, with the short list.

### Designs

- **D34** (User, 2026-12-30): the rules of section 2, with links to AD-9, AD-16, AD-21, AD-22 and AD-23.
- New record `blueprint.review`, new command `agent.blueprint.review`, new rule `blueprint_grade`.
- `change-issues.json` rows get an optional `diagram`. The issue shows the table first, then one part for each Blueprint change with its diagram.

## 6. Stories: Epic 11 — The User sets how much they approve

### Story 11.1: Each Blueprint change gets a grade, and each grade has a setting

As the User, I want a grade on each Blueprint Change PR and one setting per grade, so that only the PRs I choose wait for me (FR-26, FR-33, AD-9, AD-16, AD-22, D34).

- **Given** a Blueprint Change PR that changes technical design files only, **Then** it is Gold.
- **Given** one that changes the PRD, the spec or the architecture, **Then** it is Silver.
- **Given** one that changes the intent or a holdout, alone or with other files, **Then** it is Bronze.
- **Given** no key in `factory.toml`, **Then** Gold merges without the User, and Silver and Bronze get the label `Manual`.
- **Given** `silver_approver` or `bronze_approver` is `factory`, **Then** that Blueprint Change PR gets no `Manual` label and no assignment of the User, and `merge-proposal` merges it.
- **Given** `bronze_approver = "factory"` and a PR with a failed check, **Then** the merge is refused.
- **Given** a value that is not `factory` or `user`, **Then** the config is refused `CF608`.

### Story 11.2: The Operations Director reviews each Blueprint change and shows it as a picture

As the User, I want a short summary with a diagram of each Blueprint change, so that I can see what changed when I want to (FR-26, AD-16, AD-21, D34).

- **Given** a PR that changes a Blueprint file, **When** the Operations Director calls `celestia blueprint review`, **Then** the PR has one comment with before, after, why and a Mermaid diagram.
- **Given** the result `conflicts`, **Then** the grade is Bronze, and the comment names the part of the intent or the Decision Record.
- **Given** no review at the head SHA, **Then** the merge of a Blueprint Change PR, and the grade of a Story PR that changes a design file, are refused with a text that names the missing review.
- **Given** a merged Blueprint Change PR, also one the User merged, **Then** the issue of that day shows its summary and its diagram once.
- **Given** another Role calls the command, **Then** it is refused, and nothing is written.

### Story 11.3: The Operations Director merges PRs that improve the Factory

As the User, I want Factory improvements to merge without me, so that I spend my time on the product (FR-25, AD-9, AD-16, D34).

- **Given** a Proposal that changes Factory code, a skill, an Agent Profile or `_bmad/custom/`, **Then** it merges after the Review Lead approval and the start check, with no assignment of the User.
- **Given** a Proposal that changes a path of table 2.3, **Then** it gets the label `Manual`, and `merge-proposal` is refused `CF202` with that path.
- **Given** a Proposal that weakens an approval, a permission or a budget rule in code, **Then** the Review Lead sends it back.
- **Given** a new install, **Then** `director_merges_proposals` is `true`. An installed product keeps its own value.

### Story 11.4: Every Agent can research

As the User, I want Agents to look up best practice before they decide, so that a decision stands on sources (FR-7, FR-24, AD-23, D34).

- **Given** any of the seven Roles, **When** it uses `bmad-deep-recon`, itself or in a subagent, **Then** `WebSearch` and `WebFetch` run with no permission refusal.
- **Given** a Dev Agent or an App Validator with one small question about its own Story, **Then** it researches the answer itself, with no Help Request.
- **Given** a Dev Agent or an App Validator that needs bigger research, **Then** it opens a Help Request, the Delivery Manager starts the subagent, and the reply holds the answer and its sources.
- **Given** the App Validator skill, **Then** it forbids Holdout Scenario text in a search or a web address.
- **Given** a product without `bmad-deep-recon`, **Then** the install check names the missing skill.

### Story 11.5: Work of the same kind shares one PR

As the User, I want fewer PRs, so that GitHub shows me what matters (FR-5, FR-22, FR-25, FR-26, AD-4, AD-6, AD-16, AD-19, D34).

- **Given** a Wiki that changes many times in one local day, **Then** at most one Wiki publish PR opens that day, and a merged Retro PR opens none.
- **Given** a second Factory change on one day, **Then** it is one more commit on the open Proposal PR of that day.
- **Given** a Factory change that only the User may merge, or a repair of a fault that stops an Agent or a Story, **Then** it has its own PR.
- **Given** an open Plan PR of a work unit, **When** the PO has one more change for that unit, **Then** it goes into that PR. `celestia pr open` refuses a second one `CF101` and names the open PR.
- **Given** an open Blueprint Change PR of the same Role and the same grade, **Then** the next change of that grade goes into it, under the same refusal.
- **Given** a merged PR with several changes, **Then** the daily issue has one row per change, and the User can undo one row.
- **Given** a design section changed and the PO confirmed that the Story still fits, **When** the PO calls `celestia request refresh-refs`, **Then** the runner writes the new hashes on `staging` in one commit, and no PR opens.
- **Given** a Story the PO did not confirm, **Then** its hash does not change, and its open PR stays `stale-blueprint`.
- **Given** setup work that the PO knows when it plans a work unit, **Then** one setup Story holds all of it.

## 7. Limits

- With `bronze_approver = "factory"`, a change that the Operations Director marked `conflicts` can merge without the User. The daily issue is then the only notice.
- Factory code changes merge on the word of two Agents. An Agent could change the merge code itself. The start check proves only that the runtime starts. The daily issue and the undo are the way back.
- In a product where `director_merges_proposals` is `false`, technical design changes start to merge without the User after this update, because `gold_approver` is `factory`. Set `gold_approver = "user"` to stop that. It also holds Gold Story PRs.
- A PR with many changes is harder to review, and one bad change holds the others until it is repaired or taken out.
- A collected change waits longer: a Factory or Blueprint change that no Story needs can wait until the daily review.
- The runner cannot test that a Mermaid diagram draws. A wrong diagram shows as an error on GitHub. The text summary beside it stays readable.
- Each Blueprint change costs one more Agent review.
- No guard stops the App Validator from putting Holdout Scenario text into a search. Only its skill forbids it.
- Web tools in a subagent are not proven on the pinned Claude Code 2.1.308. The Claude Code changelog lists a repair in 2.1.347 for `WebFetch` allow rules that did not cover a subagent. Story 11.4 starts with a test on 2.1.308. If the test fails, the choice is a newer pin or `WebSearch` only, and the User decides.

## 8. Handoff

- **Scope:** moderate. After approval, the document edits come first: intent, PRD, spine, designs, `epics.md`, `sprint-status.yaml`. Then the Developer agent builds the Stories with `bmad-build` in the order 11.1, 11.2, 11.3, 11.4, 11.5.
- **Contract files:** the schemas, `_api.json`, `_catalog.json`, the example files and `error-codes.md` change in the Story that builds them. The runtime ships copies of the schemas, and a test compares each copy with its design file.
- **Release:** 11.1 and 11.2 go out in one release. A product adds `bronze_approver` to its `factory.toml` only after its runner runs that release, because an older runner refuses an unknown key.
- **Branch:** `docs/pr-grades-and-blueprint-review`, from `main`. The branch `fix/only-breaking-remarks-ask-the-user` holds other uncommitted work, also in `epics.md`, `risk_flags.py` and `_api.json`. That work lands first.
- **Success:** each acceptance criterion has a passing test. On the test VM, one Blueprint Change PR of each grade and one Proposal end as their setting says.

## 9. Checklist record

| Section | Result |
| --- | --- |
| 1 Trigger and context | Done. A new requirement of the User, not a failed Story |
| 2 Epic impact | Done. Epics 9 and 10 stay complete. Epic 11 is new. No order change |
| 3 Artifact conflicts | Done, section 3. UX: N/A, the Factory has no screens |
| 4 Path forward | Done. Direct adjustment. Rollback: not needed. MVP review: not needed |
| 5 Proposal parts | Done |
| 6 Final review | Done. Approved, and `sprint-status.yaml` holds Epic 11 |
