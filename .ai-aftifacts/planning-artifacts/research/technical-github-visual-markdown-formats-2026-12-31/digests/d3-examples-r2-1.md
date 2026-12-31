# Digest d3, round 2: real examples of visual formats in PRs, comments and issues

Accessed for every source: 2026-12-31.

Evidence levels:

- **raw**: a raw file or GitHub API answer was fetched. The WebFetch tool passes text through a small model, so a quote is what that model returned. It was not compared byte for byte.
- **page**: a rendered page or paper was fetched, same limit.
- **search snippet only**: the page was not opened.

Long papers were read to character 100000 only. The last 18000 to 29000 characters (end of paper) were not read.

## Q1. Mermaid diagrams in real PRs

### C1. PR-Agent `/describe` asks for a small left-to-right flowchart, and for no diagram when none is relevant
- Source: https://raw.githubusercontent.com/The-PR-Agent/pr-agent/main/pr_agent/settings/pr_description_prompts.toml
- Publisher: The-PR-Agent (open source, started by Qodo). pub_date: unknown (main branch)
- Level: raw. Confidence: high. Class: pattern
- Excerpt: "valid mermaid LR flowchart"; "concise and easy to read"
- Rules in the prompt:
  - Declare nodes first: `nodeID["node description"]`.
  - Then links: `nodeID1 -- "link text" --> nodeID2`.
  - Always put node text in double quotation marks.
  - Leave the field empty if no diagram is relevant.
  - No numeric limit on nodes.

### C2. PR-Agent layout in real PR bodies: five headings, diagram before the file table
- Source: https://api.github.com/search/issues?q=%22Diagram+Walkthrough%22+%22flowchart+LR%22+in:body+type:pr&per_page=4 (first result: https://github.com/ManPratap/export-service-a2/pull/5)
- Publisher: GitHub user repos. pub_date: 2026-12-23
- Level: raw. Confidence: medium. The 4 results come from one author, in repos that look like test repos (`export-service-a1`, `export-service-a2`), created within minutes. They show the tool's layout, not how a real team uses it.
- Class: pattern
- Heading order: User description → PR Type → Description → Diagram Walkthrough → File Walkthrough
- Diagram size: all 4 are `flowchart LR` with 2 nodes and 1 edge.
- Excerpt (PR 5, "Move the API off port 8080"):

```
flowchart LR
  A["Config file"] -- "Updates default port" --> B["Port 9000"]
```

- Reading (inference, not from the source): a 2-node diagram says no more than one sentence. A bot needs a minimum-content rule, not only "leave empty if not relevant".

### C3. CodeRabbit adds a sequence diagram only for component interactions, and it can be turned off
- Source: https://docs.coderabbit.ai/pr-reviews/walkthroughs
- Publisher: CodeRabbit (vendor). pub_date: unknown
- Level: search snippet only. Confidence: medium. Class: pattern
- Paraphrase: diagrams appear for PRs that change component interactions (API calls, event flows, async workflows). They are Mermaid and render inline. Setting `sequence_diagrams`, default on.

### C4. Newer CodeRabbit Review draws a diagram per layer, only where a visual is useful
- Source: https://docs.coderabbit.ai/pr-reviews/coderabbit-review.md
- Publisher: CodeRabbit (vendor). pub_date: unknown
- Level: search snippet only. Confidence: medium. Class: pattern

### C5. The Archon factory PR has no Mermaid diagram; it uses tables and collapsed details
- Sources: https://api.github.com/repos/coleam00/Archon/pulls/8828 and https://api.github.com/repos/coleam00/Archon/issues/8828/comments
- Publisher: coleam00/Archon, author `archon-factory[bot]`. pub_date: 2026-12-31
- Level: raw. Confidence: high for "no Mermaid" in the PR body and both comments. Class: pattern
- PR title states the behaviour, not the code: "A workflow file placed directly in a pack folder is reported, with the path it belongs at"
- PR body and report comment order: see "Layout skeletons seen".
- The report's top heading is the verdict: "Factory report: ready for a maintainer after round 2, project checks passed"
- It names what was not checked: "Not checked by the factory's own rounds"

## Q2. Which AI review comments get acted on

### C6. Concrete code in the comment has the strongest link with a code change
- Source: https://arxiv.org/html/2508.18771v2 ("Does AI Code Review Lead to Code Changes? A Case Study of GitHub Actions")
- Publisher: arXiv, Sun et al. pub_date: 2025-08-26 (v1); v2 April 2026 (date from search snippet)
- Level: page. Confidence: high. Class: evidence
- Data: 16 AI review actions, 178 repos, 22,326 AI comments. Factor model on 3,879 comments. Associations, not causes.
- Numbers:
  - Code-to-text ratio: 4.2% addressed with no code, 23.2% with ratio above 0.52 (ρ = 0.89).
  - Multiline code block: ρ = 0.67.
  - Shorter comment: weak effect only (ρ = −0.24).

### C7. Comments on the exact hunk are addressed more than file-level comments
- Source, publisher, date, level: as C6. Confidence: high. Class: evidence
- Numbers: hunk-level tools 6.5% to 19.2%; file-level tools 0.9% to 4.2%; human comments 60%.
- Authors recommend: inline comments tied to specific code, concrete multiline suggestions, and a filter that removes vague comments before posting.

### C8. An inline suggestion is the strongest predictor of a useful comment; length and writing quality matter little
- Source: https://arxiv.org/html/2607.21997v2 ("Go Home Copilot, You're Drunk")
- Publisher: arXiv, Cynthia et al. pub_date: 2026-07-29 (v2)
- Level: page. Confidence: medium. The page's stated date range and totals looked inconsistent in the fetched summary; check the paper before you quote the dataset.
- Class: evidence
- Data: 54,713 comments by Copilot, Cursor and Codex, 341 Python repos.
- Numbers:
  - Inline suggestion: OR = 1.62; useful 75.5% with, 64.6% without.
  - Length: median 405 characters (not accepted) against 356 (useful); effect negligible.
  - Rule-based explanation, benefit and example: positive. Text that only states the issue: negative.
- Common reasons for no acceptance: Intentional Design Decision (112), Incorrect Suggestion (67).

### C9. When developers reply to CodeRabbit, more than half of the replies reject the review
- Source: https://arxiv.org/html/2607.03316 ("Is Agentic Code Review Helpful?")
- Publisher: arXiv, Lin et al. pub_date: 2026-07-23 (v2)
- Level: page. Confidence: high. Class: evidence
- Quote: "36.4% were accepted and 7.3% triggered discussion, while 56.3% were rejected."
- Data: 31,073 reviews that got a reply, 10,191 PRs, 239 repos.
- Limit: tests comment category only. It does not measure length, snippet, line placement or tone as predictors.
- "Visual representation" is one of three categories with 60.0% to 87.5% acceptance, but with only 5 to 8 samples each. Do not use it as evidence for diagrams.

### C10. AI suggestions are adopted far less than human ones
- Source: https://arxiv.org/html/2603.15911v1
- Publisher: arXiv. pub_date: 2026-03 (from the arXiv id)
- Level: search snippet only. Confidence: medium. Class: evidence
- Numbers: 16.6% against 56.5%, over 278,790 review conversations in 300 projects.

## Q3. Formats that ask for a decision

### C11. A DACI page opens with a facts table and is titled as the question
- Sources: https://www.atlassian.com/software/confluence/templates/decision and https://www.atlassian.com/team-playbook/plays/daci
- Publisher: Atlassian (vendor). pub_date: unknown
- Level: search snippet only. Confidence: medium. Class: pattern
- Paraphrase: top table has status, impact, driver, approver, contributors, informed, due date, outcome. Then each option with pros and cons.
- Title form in the snippet: "DACI: [Question we're trying to answer]?"
- No separate "recommendation" field was seen in the snippets. Not confirmed on the template.

### C12. An escalation brief puts request and deadline near the top and states the default
- Source: https://www.mangoapps.com/templates/sites/decision-escalation-brief
- Publisher: MangoApps (vendor template, marketing). pub_date: unknown
- Level: search snippet only. Confidence: medium. Class: pattern
- Paraphrase of its example: if no decision is made by Thursday 12 June, the default is Option A.
- Order: request and deadline → options compared → dated recommendation.

### C13. Async decision guides ask for one question, one named owner and a response deadline
- Source: https://ones.com/blog/what-to-include-in-an-asynchronous-cross-team-decision-tracking-template/
- Publisher: ONES (vendor blog, marketing). pub_date: unknown
- Level: search snippet only. Confidence: low to medium. Class: pattern

### C14. "Silence means approval" is used for RFCs only when the team has written that rule down
- Source: https://theluckystrike.github.io/remote-work-tools/async-decision-making-with-rfc-documents-for-engineering-teams
- Publisher: personal site. pub_date: unknown
- Level: search snippet only. Confidence: low. Class: pattern

Parts that recur across C11 to C13: question, owner, deadline, options compared. Recommendation and default appear in C12, not in every format.

## Q4. Real templates

### C15. kubernetes/kubernetes PR template: six question-style headings, guidance hidden in HTML comments
- Source: https://raw.githubusercontent.com/kubernetes/kubernetes/master/.github/PULL_REQUEST_TEMPLATE.md
- Publisher: Kubernetes. pub_date: unknown (master)
- Level: raw. Confidence: high. Class: pattern
- No check list was reported. The type is a bot command such as `/kind bug`.
- Every section has an explicit empty value: write "N/A" for no issue, "NONE" for no release note.
- The release note sits in a fenced block labelled `release-note`.
- It has an "AI usage disclosure" section that asks for YES or NO and how AI was used.

### C16. angular/angular PR template: current behaviour, then new behaviour, then breaking change
- Source: https://raw.githubusercontent.com/angular/angular/main/.github/PULL_REQUEST_TEMPLATE.md
- Publisher: Angular. pub_date: unknown (main)
- Level: raw. Confidence: high. Class: pattern
- 3-item check list (commit message, tests, docs), then a 9-item type list, then a Yes/No list for breaking change.
- HTML comments hold the instructions, so they do not render.

### C17. vercel/next.js bug form: reproduction link first, "Current vs. Expected" in one field
- Source: https://raw.githubusercontent.com/vercel/next.js/canary/.github/ISSUE_TEMPLATE/1.bug_report.yml
- Publisher: Vercel. pub_date: unknown (canary)
- Level: raw. Confidence: high. Class: pattern
- Top-level keys: `name`, `description`, `type: Bug`, `body`. No `labels` key.
- Six required fields; "Additional context" is optional.

## Q5. Status updates

No usable evidence. The one source opened (Atlassian incident templates) returned navigation text only. See "Looked for, not found".

## Contradictions

- **Acceptance rate.** C9 says 36.4% accepted. C8 says 54.8% to 72.9% resolved. They count different things: C9 counts only reviews that got a reply; C8 counts resolved comments.
- **Length.** C6 abstract lists "concise" as a trait that helps. Its own numbers show a weak effect, and C8 finds a negligible one. Code in the comment matters more than a low word count.
- **Diagram type in PR-Agent.** The prompt file asks for a flowchart. A search snippet of another PR-Agent doc calls the `pr_agent:diagram` marker a sequence diagram. The prompt file and the 4 real bodies agree on flowchart.
- **Brief against source.** The brief lists the Archon report as a Mermaid example. It has none.

## Layout skeletons seen

PR-Agent `/describe` body (C2):

```
User description
PR Type
Description
Diagram Walkthrough     (mermaid flowchart LR)
File Walkthrough
```

Archon PR body (C5):

```
Problem and outcome
Review guidance
Solution
Behavior change
Validation
Links
Proof
```

Archon factory report comment (C5):

```
# Factory report: <verdict>, <checks state>
Rounds                                   (table)
What round 1 returned (fixed)            (collapsed)
What the item asks for                   (table: requirement, result)
How each was checked                     (collapsed)
Not checked by the factory's own rounds  (bold label)
Notes that do not hold the change
Noticed beside the item, for follow-up   (collapsed)
The project's own checks and reviews
```

kubernetes PR template (C15):

```
What type of PR is this?
What this PR does / why we need it:
Which issue(s) this PR is related to:
Special notes for your reviewer:
Does this PR introduce a user-facing change?   (fenced release-note block)
AI usage disclosure:
```

angular PR template (C16):

```
PR Checklist                                   (3 boxes)
PR Type                                        (9 boxes)
What is the current behavior?                  (Issue Number: N/A)
What is the new behavior?
Does this PR introduce a breaking change?      (Yes / No boxes)
Other information
```

next.js bug form (C17):

```
(intro text)
Link to the code that reproduces this issue    required
To Reproduce                                   required
Current vs. Expected behavior                  required
Provide environment information                required
Which area(s) are affected?                    required, multi-select
Which stage(s) are affected?                   required, multi-select
(canary guidance text)
Additional context                             optional
```

## Leads

- https://docs.coderabbit.ai/pr-reviews/walkthroughs.md : full walkthrough layout and settings. Not opened.
- https://dev.to/amartyajha/why-sequence-diagrams-help-focus-code-analysis-2jn3 : opinion on sequence diagrams in review. Not opened.
- https://dev.to/drakulavich/awk-awk-add-a-diagram-greptile-style-pr-diagrams-minus-the-saas-2hni : a PR diagram made without a vendor. Not opened.
- https://docs.bito.ai/ai-code-reviews-in-git/interaction-diagram : another vendor's diagram. Not opened.
- https://slab.com/library/templates/roblox-how-to-make-good-decisions-async : a company's async decision template. Not opened.
- https://playbook.platformdev.amdigital.co.uk/Ways-of-Working/Toolkit/Decision-Records/Decision-Record-Template/ : a decision record template. Not opened.
- https://www.atlassian.com/dam/jcr:f6b56375-3d78-496a-857e-ca47e89816ce/DACI-Decision-template.pdf : DACI template file; the search result had a `/ko/` path. Not opened.

## Looked for, not found

- A real CodeRabbit comment with a sequence diagram. The Archon PR's CodeRabbit comment says "Review skipped" (bot author). Raw layout and size stay unverified.
- User feedback on PR diagrams, useful or noise. One search found vendor text only. This is absence in one search, not proof that no complaints exist.
- A PR-Agent diagram from an active team's repo. The search returned one author's apparent test repos.

Not looked for, because the budget ended:

- Sourcery reviewer's guide.
- A third PR template (react or vscode). Only two PR templates and one issue form were read.
- Amazon one-pager and "disagree and commit".
- GitHub Projects status updates and Google SRE incident templates.
