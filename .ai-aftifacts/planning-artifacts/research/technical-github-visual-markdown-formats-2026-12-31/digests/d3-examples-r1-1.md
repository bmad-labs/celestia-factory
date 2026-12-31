# Digest d3: real examples and guidance (round 1, part 1)

Scope: visual formats for GitHub PR descriptions, comments and issues.
Accessed: 2026-12-31 for every source.

How each source was read (field `read`):

- `raw`: raw Markdown of a public PR body or comment, from the GitHub REST API. Quotes are exact.
- `page`: page fetched through a summarising fetch tool. Quotes were returned as quotes, not compared with the page by eye.
- `snippet`: search-result text only. The page was not opened. Confidence is never high.

Budget used: 13 sources opened, 20 tool calls. One real example per bot, so each layout claim says "seen in one example", not "always".

## Claims

### A. Guidance on descriptions

**A1**
- claim: First line says what the change does, in one short complete sentence written as an order. Then an empty line. Then the body with details.
- source: https://google.github.io/eng-practices/review/developer/cl-descriptions.html
- publisher: Google (eng-practices)
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: pattern
- read: page
- quote: "Complete sentence, written as though it was an order." / "Try to keep your first line short, focused, and to the point."

**A2**
- claim: The body gives the problem, why this approach is best, the shortcomings, and links to background (bug numbers, benchmarks, design documents).
- source: https://google.github.io/eng-practices/review/developer/cl-descriptions.html
- publisher: Google (eng-practices)
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: pattern
- read: page
- quote: "It might include a brief description of the problem that's being solved, and why this is the best approach. If there are any shortcomings to the approach, they should be mentioned."

**A3**
- claim: Short is not enough. Google lists short, empty first lines as bad examples.
- source: https://google.github.io/eng-practices/review/developer/cl-descriptions.html
- publisher: Google (eng-practices)
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: pattern
- read: page
- quote: "'Fix bug' is an inadequate CL description." Also listed as bad: "Fix build.", "Phase 1.", "Moving code from A to B."

**A4**
- claim: GitHub asks for three things in a description: why, what changed, where the reviewer must look. For many files, give a review order. Also say which kind of feedback is needed.
- source: https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/getting-started/helping-others-review-your-changes
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: medium
- class: pattern
- read: snippet
- quote: "Good context often explains why the change is needed, what changed, and where reviewers should pay special attention."

**A5**
- claim: The Microsoft playbook template starts with a work item link, then a Description section. The title must let other members understand the PR.
- source: https://playbook.microsoft.com/code-with-engineering/code-reviews/pull-request-template/ and https://playbook.microsoft.com/code-with-engineering/code-reviews/process-guidance/author-guidance/
- publisher: Microsoft
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: low (fragments only; full section list not seen)
- class: pattern
- read: snippet
- quote: "Give the PR a descriptive title, so that other members can easily understand what a PR is about."

**A6**
- claim: Conventional Comments puts the comment type first, then whether it blocks, then the subject. Reasons and next steps come after. Labels: praise, nitpick, suggestion, issue, todo, question, thought, chore, note. Decorations: (blocking), (non-blocking), (if-minor).
- source: https://conventionalcomments.org/
- publisher: Conventional Comments (community)
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: pattern
- read: page
- layout: `<label> [decorations]: <subject>` then empty line, then `[discussion]`

### B. Templates and issue forms

**B1**
- claim: The Next.js bug form has this order: reproduction link, steps, current vs. expected behaviour, environment, affected area, affected stage, additional context. Only "Additional context" is optional.
- source: https://raw.githubusercontent.com/vercel/next.js/canary/.github/ISSUE_TEMPLATE/1.bug_report.yml
- publisher: vercel/next.js
- pub_date: undated living doc (canary branch)
- accessed: 2026-12-31
- confidence: high
- class: ecosystem
- read: page
- quote: "Skipping this/providing an invalid link will result in the issue being closed."

**B2**
- claim: Free-text templates are often left at their default text, and check lists can be ticked without doing the work. Evidence is opinion and anecdote. No measured study was found.
- source: https://dev.to/miledi_delafer/pull-request-template-444 and https://dev.to/thawkin3/a-checklist-manifesto-the-importance-of-merge-request-templates-2jd6
- publisher: DEV Community (individual authors)
- pub_date: not checked
- accessed: 2026-12-31
- confidence: low
- class: behaviour
- read: snippet
- quote: "we still have a number of developers that do not enter any info in pull request template. They just leave it with the defaults."

**B3**
- claim: In a WordPress Gutenberg PR about a simpler template, a contributor said the check list is often ignored and only the most important boxes should stay. Outcome of that PR not checked.
- source: https://github.com/WordPress/gutenberg/pull/39229 (search result showed a redirect mirror of this address)
- publisher: WordPress/gutenberg contributors
- pub_date: not checked
- accessed: 2026-12-31
- confidence: low
- class: behaviour
- read: snippet

### C. Bot comments, real layout

**C1**
- claim: Codecov puts the result in the first lines after the heading, one status icon plus one plain sentence each. The `diff` block and the flags table are folded.
- source: https://github.com/aio-libs/aiohttp/pull/14998#issuecomment-8251621762
- publisher: codecov[bot] on aio-libs/aiohttp
- pub_date: 2026-12-31
- accessed: 2026-12-31
- confidence: high for this example
- class: ecosystem
- read: raw
- quote: ":white_check_mark: All modified and coverable lines are covered by tests." then `<details><summary>Additional details and impacted files</summary>`

**C2**
- claim: Codecov edits its comment by default. Two other modes exist: `once` and `new`. The team can also stop the comment when coverage did not change.
- source: https://docs.codecov.com/docs/pull-request-comments
- publisher: Codecov
- pub_date: updated 2025-11-11 (page front matter)
- accessed: 2026-12-31
- confidence: high
- class: ecosystem
- read: page
- quote: "`default`: update, if exists. Otherwise post new." / "`new`: delete old and post new." / `require_changes`: "`true` - Only post comment if there are changes in coverage"
- support: the comment in C1 was created 10:39:01Z and updated 10:45:58Z.

**C3**
- claim: Codecov offers a condensed layout (`condensed_header`, `condensed_files`, `condensed_footer`) and an option to hide project coverage. A November 2023 product update describes a shorter default with expandable details.
- source: https://docs.codecov.com/docs/pull-request-comments and https://about.codecov.io/blog/november-product-update-updates-to-the-pr-comment-and-filter-by-flag/
- publisher: Codecov (second page is vendor marketing)
- pub_date: 2025-11-11; November 2023
- accessed: 2026-12-31
- confidence: medium (config: page; product update: snippet)
- class: ecosystem
- read: page + snippet

**C4**
- claim: CodSpeed writes the verdict as the heading itself, in terms of the merge decision. Warnings are folded with a count in the summary line.
- source: https://github.com/aio-libs/aiohttp/pull/14998#issuecomment-8251772148
- publisher: codspeed[bot] on aio-libs/aiohttp
- pub_date: 2026-12-31
- accessed: 2026-12-31
- confidence: high for this example
- class: ecosystem
- read: raw
- quote: "## Merging this PR will **not alter performance**" and `<summary><b>1 warning</b></summary>`

**C5**
- claim: Greptile starts with a score heading, then impact, then one sentence on merge safety, then findings, then the summary. Severity is an image badge with alt text `P2`. Nothing was folded.
- source: https://github.com/Oudwins/zog/pull/299#issuecomment-8250118565
- publisher: greptile-apps[bot] on Oudwins/zog
- pub_date: 2026-12-31
- accessed: 2026-12-31
- confidence: high for this example
- class: ecosystem
- read: raw
- quote: "Confidence Score: 4/5" then "The PR appears safe to merge, with a non-blocking performance concern for long custom templates containing repeated opening braces."

**C6**
- claim: SonarQube Cloud shows a gate badge plus the bold text "Quality Gate passed", then two short groups (Issues, Measures) with one linked number per line. Nothing was folded. The small icons have empty alt text; the words beside them carry the meaning.
- source: https://github.com/privacybydesign/yivi-businesswallet/pull/556#issuecomment-8251138900
- publisher: sonarqubecloud[bot]
- pub_date: 2026-12-31
- accessed: 2026-12-31
- confidence: high for this example (a failed gate was not seen)
- class: ecosystem
- read: raw

**C7**
- claim: Vercel uses one table with one row per project: Project, Deployment (badge + word), Actions (Preview link), Updated (local time element). Its first visible line is a general sentence, not the result. The comment was edited after creation.
- source: https://github.com/hotreload60/whatsapp-crm/pull/89#issuecomment-8251770910
- publisher: vercel[bot]
- pub_date: 2026-12-31 (created 10:46:04Z, updated 10:46:48Z)
- accessed: 2026-12-31
- confidence: high for this example
- class: ecosystem
- read: raw
- quote: "The latest updates on your projects." then `| Project | Deployment | Actions | Updated |`

**C8**
- claim: Renovate's PR body shows a table (Package, Change `old → new`, Age badge, Confidence badge), folds release notes, then lists schedule and merge settings with one icon per line, and ends with a rebase checkbox. In this example a vendor notice in an IMPORTANT alert stood ABOVE the table, so news not about the change came first.
- source: https://github.com/vitejs/vite/pull/24591
- publisher: Renovate on vitejs/vite
- pub_date: updated 2026-12-24
- accessed: 2026-12-31
- confidence: high for this example
- class: ecosystem
- read: raw
- quote: "This PR contains the following updates:" and "🚦 **Automerge**: Disabled by config. Please merge this manually once you are satisfied."
- note: the body of https://github.com/vitejs/vite/pull/24590 was 32,842 characters long (length measured from the API result, text not read).

**C9**
- claim: Dependabot's body starts with one plain sentence that gives package, old version and new version. Commits are folded. The commands list is folded at the end. A compatibility badge is shown.
- source: https://github.com/cli/cli/pull/15446
- publisher: Dependabot on cli/cli
- pub_date: updated 2026-12-28
- accessed: 2026-12-31
- confidence: high for the start and the end of the body (the middle was not displayed)
- class: ecosystem
- read: raw
- quote: "Bumps github.com/charmbracelet/x/ansi from 0.12.1 to 0.12.2." (link markup removed)

**C10**
- claim: CodeRabbit's walkthrough is one comment, folded by default. Documented order: optional summary, changed files table, Mermaid sequence diagrams, effort score 1–5, merge risk, related issues, linked issue check, related PRs, labels, reviewers, status. Most parts have their own off switch. The sequence diagram is only for PRs that change component interactions. The poem is off by default.
- source: https://docs.coderabbit.ai/pr-reviews/walkthroughs
- publisher: CodeRabbit (vendor docs)
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: medium (documented, but no real walkthrough with a diagram was read)
- class: ecosystem
- read: page
- quote: "Every time CodeRabbit reviews a pull request, it posts a **walkthrough comment**." / "Diagrams are rendered inline in GitHub and GitLab."

**C11**
- claim: CodeRabbit posts a comment even when it did no review. In one example the skip notice was 3,583 characters and held run configuration, an autofix box, thanks and social share links.
- source: https://github.com/coleam00/Archon/pull/8828#issuecomment-8250686048 (a second case: https://github.com/Oudwins/zog/pull/299#issuecomment-8250069521)
- publisher: coderabbitai[bot]
- pub_date: 2026-12-31
- accessed: 2026-12-31
- confidence: high for these two examples
- class: ecosystem
- read: raw
- quote: "Review skipped" / "Bot user detected."

### D. Complaints and what vendors changed

**D1**
- claim: Users of AI review bots complain about noise. An issue on CodeRabbit's older open-source action said comments of the "LGTM" type were up to half of all review comments. An AWS Marketplace review said the noise stayed even at a lower setting.
- source: https://github.com/coderabbitai/ai-pr-reviewer/issues/482 and https://aws.amazon.com/marketplace/reviews/reviews-list/prodview-wkkkre4fgelwq
- publisher: users
- pub_date: not checked
- accessed: 2026-12-31
- confidence: medium
- class: behaviour
- read: snippet
- quote: "these comments sometimes make up 50% of all review comments left and really clutter up the PR."
- fixed since?: the issue is about the older action, not the current product. The vendor later added noise controls and Quiet mode (D2). Whether users now see less noise was not checked.

**D2**
- claim: CodeRabbit added a Quiet mode (`reviews.profile: quiet`). Review depth is the same; fewer findings are published inline. The Japanese version of the post says only critical and major findings go inline and the rest go in grouped sections of the summary. The summary says that Quiet mode is on.
- source: https://www.coderabbit.ai/blog/what-happens-to-explainability-after-trust-is-earned
- publisher: CodeRabbit (vendor marketing blog)
- pub_date: not checked
- accessed: 2026-12-31
- confidence: medium
- class: ecosystem
- read: snippet
- quote: "The PR conversation stays focused on the comments worth stopping for, and the summary notes that Quiet mode is on"

**D3**
- claim: GitHub changed the Copilot review overview in November 2026: findings at the top, effort level and survey moved to a footer, skipped and excluded files merged into one "Files not reviewed" section, empty sections left out, long lists show an overflow count. On a later review, findings not related to the recent change are collapsed and then hidden.
- source: https://github.blog/changelog/2026-11-06-copilot-code-review-api-management-and-review-overview-updates/
- publisher: GitHub Changelog
- pub_date: 2026-11-06
- accessed: 2026-12-31
- confidence: medium (page answered with a redirect; not opened)
- class: ecosystem
- read: snippet

**D4**
- claim: Before that, Copilot added High / Medium / Low labels and grouped similar comments (May 2026), and began to resolve its own comments when a later commit fixes them (September 2026).
- source: https://github.blog/changelog/2026-05-12-copilot-code-review-comment-experience-improvements/ and https://github.blog/changelog/2026-09-11-auto-resolution-and-analysis-updates-in-copilot-code-review/
- publisher: GitHub Changelog
- pub_date: 2026-05-12; 2026-09-11
- accessed: 2026-12-31
- confidence: medium
- class: ecosystem
- read: snippet
- quote: "Copilot code review now groups like comments together, so feedback is easier to review and less repetitive"

**D5**
- claim: Atlantis posts many plan comments on a long PR, and users complained. It has a `hide-prev-plan-comments` server setting. Which Git hosts it covers today was not checked.
- source: https://github.com/runatlantis/atlantis/pull/4495
- publisher: runatlantis/atlantis contributors
- pub_date: not checked
- accessed: 2026-12-31
- confidence: medium
- class: behaviour
- read: snippet
- quote: "a truly ungodly amount of comments during an extensive work on a PR"

### E. Decision, status, bug report

**E1**
- claim: MADR order: title (problem and solution), Context and Problem Statement, Decision Drivers (optional), Considered Options, Decision Outcome with Consequences and Confirmation (both optional), Pros and Cons of the Options (optional), More Information (optional). Options are lists of good, neutral and bad arguments. No picture or table is part of the template.
- source: https://raw.githubusercontent.com/adr/madr/develop/template/adr-template.md
- publisher: adr/madr
- pub_date: undated living doc (develop branch)
- accessed: 2026-12-31
- confidence: high for the headings; medium for "no picture or table" (full text not returned)
- class: pattern
- read: page
- inference: MADR records a decision after it is made. An open question to a person needs two more things that MADR has no heading for: the exact answer wanted, and what happens with no answer.

**E2**
- claim: A real automated status report puts the state, the next actor and the check result in the heading, then the outcome in two sentences, then "Nothing must change before this lands". Round history is a table. Closed findings are folded. A later table maps each request to a result and how it was checked. Total length was 9,818 characters.
- source: https://github.com/coleam00/Archon/pull/8828#issuecomment-8250779417
- publisher: archon-factory[bot] on coleam00/Archon
- pub_date: 2026-12-31 (created 10:00:11Z, updated 10:41:21Z)
- accessed: 2026-12-31
- confidence: high for the layout; no evidence on how well readers understand it
- class: ecosystem
- read: raw (first 3,800 characters displayed)
- quote: "## Factory report: ready for a maintainer after round 2, project checks passed"

**E3**
- claim: The recurring core of a bug report is: how to reproduce, current vs. expected behaviour, environment. In the Next.js form screenshots and logs go in the current/expected field.
- source: https://raw.githubusercontent.com/vercel/next.js/canary/.github/ISSUE_TEMPLATE/1.bug_report.yml
- publisher: vercel/next.js
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: medium (one form read, so "recurring" is not proved)
- class: pattern
- read: page

### F. Before / after

**F1**
- claim: GitLab added a before/after table to the screenshots section of its default MR template. A later change added an optional table with one row per screen width.
- source: https://gitlab.com/gitlab-org/gitlab/-/merge_requests/120905 and https://gitlab.com/gitlab-org/gitlab/-/merge_requests/151821
- publisher: GitLab
- pub_date: not checked
- accessed: 2026-12-31
- confidence: medium
- class: ecosystem
- read: snippet

**F2**
- claim: Zulip asks that before and after pictures match: same capture area and same UI state in both.
- source: https://zulip.readthedocs.io/en/12.2/contributing/presenting-visual-changes.html
- publisher: Zulip
- pub_date: undated living doc (version 12.2)
- accessed: 2026-12-31
- confidence: medium
- class: pattern
- read: snippet

**F3**
- claim: CiviCRM's PR template has "Before" and "After" parts for every change, not only for UI. Screenshots are expected for UI changes.
- source: https://lab.civicrm.org/dev/core/-/blob/master/.github/PULL_REQUEST_TEMPLATE.md
- publisher: CiviCRM
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: low (the "every change" part is read from a search summary)
- class: ecosystem
- read: snippet

**F4**
- claim: A `diff` block is used for numbers as well as code. Codecov shows base, head and change per row in one.
- source: https://github.com/aio-libs/aiohttp/pull/14998#issuecomment-8251621762
- publisher: codecov[bot]
- pub_date: 2026-12-31
- accessed: 2026-12-31
- confidence: high for this example
- class: ecosystem
- read: raw

## Patterns across the examples (inference from the claims above)

1. Result first: Codecov, CodSpeed, Greptile, SonarQube and the factory report. Counter-examples: Vercel (general sentence), Renovate (vendor notice).
2. Folded: evidence, long lists, release notes, closed findings, command help. Kept open: verdict, open findings, the action wanted.
3. Pictures are small status marks next to words. Of the bots read raw, none had a Mermaid diagram; only CodeRabbit's docs describe one, and only for interaction changes.
4. Vendors reduced noise in the same direction: fewer inline comments, severity labels, grouping, empty sections removed, old findings hidden.
5. Edited in place: Codecov is documented. Vercel, CodeRabbit, Greptile and the factory report have a later `updated_at` than `created_at`, which fits an edit but does not prove a one-comment rule.

## Contradictions

- Severity names at GitHub: the May 2026 changelog says High / Medium / Low; a GitHub blog post describes critical / moderate / low (https://blog.github.com/ai-and-ml/github-copilot/more-agents-fewer-blind-spots-inside-github-copilot-code-review/, snippet).
- Position of the answer: bots put the verdict first; MADR puts Decision Outcome after context, drivers and options.
- Folding: CodeRabbit folds the whole walkthrough by default; Greptile and SonarQube folded nothing.

## Layout skeletons seen

### 1. Codecov (raw, aiohttp 14998)

```
## Codecov Report
✅ <result sentence: changed lines>
✅ <result sentence: project, base to head>
✅ <result sentence: tests>
<details> Additional details and impacted files
  ```diff  base | head | +/-  ```
  | Flag | Coverage Δ | arrow |
</details>
☂ link to full report
📢 feedback link
```

### 2. CodSpeed (raw, aiohttp 14998)

```
## Merging this PR will **<effect>**
<details> <b>1 warning</b> … </details>
✅ 99 untouched benchmarks
⏩ 86 skipped benchmarks[^footnote]
---
<sub>Comparing <branch> (<sha>) with <base> (<sha>)</sub>
<button image, dark and light versions, with alt text>
```

### 3. Greptile (raw, zog 299)

```
Confidence Score: 4/5            [Retrigger] [View]
**[Medium impact]** <what the change reaches>
<one sentence: safe to merge or not, and the concern>
Findings
  1. [P2 badge] **<finding title>** <link>
Summary
  <one sentence> + bullets
<sub>Reviews (1) · Last reviewed commit · version</sub>
```

### 4. Renovate PR body (raw, vite 24591)

```
> [!IMPORTANT] <vendor notice>          ← not about the change
This PR contains the following updates:
| Package | Change (old → new) | Age | Confidence |
### Release Notes
<details> <package> … </details>
### Configuration
📅 Schedule · 🚦 Automerge · ♻ Rebasing · 🔕 Ignore
- [ ] rebase/retry
footer: generator and job log links
```

### 5. Factory status report (raw, Archon 8828; first 3,800 of 9,818 characters)

```
## Factory report: <state> for <who> after round <n>, <checks result>
<what works now, 2 sentences>
<what was fixed>
<Nothing must change | what must change>
### Rounds
| Round | Commit | Result | To change | Notes | What the builder did before it |
<details> What round 1 returned (fixed)
  **<finding>** `file:line`
  - What / Cost to leave / Reported by / Fixed in
</details>
### What the item asks for
| Asked | Result | Checked by |
```

### 6. Next.js bug form (page)

```
intro text
[input, required]    Link to the code that reproduces this issue
[textarea, required] To Reproduce
[textarea, required] Current vs. Expected behavior
[textarea, required] Provide environment information
[dropdown, required] Which area(s) are affected?
[dropdown, required] Which stage(s) are affected?
hint text
[textarea, optional] Additional context
```

## Leads

- Copilot overview change, new address after the redirect: https://blog.github.com/changelog/2026-11-06-copilot-code-review-api-management-and-review-overview-updates/
- Newer Copilot design post: https://blog.github.com/changelog/2026-09-18-copilot-code-review-an-improved-review-experience/
- Study of developer reactions to CodeRabbit: https://www.alphaxiv.org/abs/2607.03316.md (arXiv 2607.03316; title seen only)
- Paper returned by the search for PR description templates: https://arxiv.org/html/2602.14611v1 (content not seen)
- CodeRabbit noise guide: https://docs.coderabbit.ai/configuration/guides/reduce-noise.md
- User reactions to Codecov's comment change: https://gitlab.com/codecov-open-source/codecov-user-feedback/-/issues/4
- Zulip rules for before/after pictures (F2) and the GitLab MR template (F1): open both in full.
- SoundCloud on PR templates: https://developers.soundcloud.com/blog/pr-templates-for-effective-pull-requests

## Looked for, not found

- A real CodeRabbit walkthrough with a sequence diagram. The one fetch failed on a TLS certificate error in the script, then the budget was spent.
- A measured study that shows templates or check lists fail. Only opinions were found.
- A documented example of a before/after Mermaid diagram.

Not looked for (budget): Qodo / PR-Agent, Changesets, Terraform plan comments, the GitLab handbook text, RFC templates, a dedicated "decision request" format, a real open-source PR template read in full.
