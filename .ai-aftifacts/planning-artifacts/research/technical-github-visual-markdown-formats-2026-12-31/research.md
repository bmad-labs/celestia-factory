---
title: 'technical research: GitHub visual markdown formats'
type: 'technical'
topic: 'GitHub visual markdown formats'
decision: 'Which formats, pictures and rules the Factory uses for PR descriptions, comments and issues on GitHub, so that a person understands them correctly and fast'
source: 'native run'
status: complete
preset: 'standard'
validation: 'normal'
created: '2026-12-31'
updated: '2026-12-31'
---

# Technical research: GitHub visual markdown formats

**Decision this research serves:** which formats, pictures and rules the Factory uses for PR descriptions, comments and issues on GitHub, so that a person understands them correctly and fast.

**The ready formats are in [formats.md](formats.md).** This report gives the reasons.

## Executive summary

**Use pictures, but do not replace the text with them.** Put the answer in the first line. Then add one small picture that shows the change. Fold the proof away.

```mermaid
flowchart LR
    accTitle: The shape of a good message
    accDescr: The answer comes first, then the reader's task, one picture, a small table, and closed details.
    a["Answer<br/>(1 line)"] --> b["Your turn<br/>(what to do)"] --> c["One picture<br/>(the change)"] --> d["Small table<br/>(change, reason)"] --> e["Details<br/>(closed)"]
    classDef first fill:#ffe08a,stroke:#8a6100,stroke-width:3px,color:#000000
    class a first
```

Three findings decide this:

1. **The order of the text helps more surely than a picture.** Reading experts advise it, and the good bots that we found do it [3][25][26]. Short, scannable and neutral web text scored 124% higher in usability [1]. Without headings and marks, people read mostly the top and the left side [2].
2. **A picture alone does not make a review faster.** PRs with pictures did not merge faster than similar PRs without them [5]. In a test on requirements documents, a sequence diagram beside the text did not help 38 students find more problems [6]. In lessons, pictures work better with their words close to them [4].
3. **GitHub has hard limits.** Users report that the GitHub app shows Mermaid as source text; we did not test it [19][20]. A GitHub App, such as the Factory's bot, cannot use GitHub's image upload [21]. An alert box does not work inside a fold-out block or a list [16][37].

**First steps for the Factory:** put the question first in each question to the User, and add a before and after picture to each PR description. Section 6 has the full list.

**Biggest caveat:** no study tested Mermaid pictures in PRs, or tired readers, or readers who are not native English speakers. Much of the evidence comes from lessons, web pages and requirements documents. Nobody has measured these formats as a whole.

## 1. What GitHub can show

| Element | Works in PRs, issues and comments? | Watch out |
| --- | --- | --- |
| Mermaid picture | Yes [17] | The app showed source text in user reports since 2022; the last one is from January 2026 [19][20]. We did not test it today |
| Alert box (`> [!NOTE]`) | Yes [16] | Use one or two at most. Not inside a list or `<details>` [16][37] |
| `<details>` block | Yes, with Markdown inside [18], but no alert box [37] | Leave an empty line after `</summary>`. In 2020, a closed block broke Mermaid sizes on GitLab, and a repair was proposed [33]. For GitHub we found no proof |
| Table, task list, `diff` block | Yes [37] | — |
| Colour sample, for example `#ff0000` in backticks | Yes, only in issues, PRs and discussions [16] | — |
| `<picture>`, image width | Yes [16][37] | — |
| Inline SVG, `data:` image, `style`, `class` | **No, GitHub removes them** [37] | — |

**Dark mode.** Several projects report that a light box colour without a text colour makes Mermaid labels hard to read [32]. *(We saw only summaries of these reports.)* Set `color:` each time you set `fill:`.

**Screen readers.** `accTitle` and `accDescr` give a Mermaid picture a title and a description [36]. We did not test this on GitHub.

**Size.** The longest text for a PR or an issue is 65,536 characters. This comes from tests by users, not from GitHub's documents [23].

## 2. When a picture helps

```mermaid
flowchart LR
    accTitle: Which picture to choose
    accDescr: One fact needs a sentence. Exact values need a table. Steps, branches and conversations need different diagrams.
    q{"What must the reader see?"}
    q -->|"one fact"| s["Write one sentence"]
    q -->|"exact values or choices"| t["Use a table"]
    q -->|"a changed process"| b["Draw before and after"]
    q -->|"a rule with branches"| f["Draw a flowchart"]
    q -->|"who talks to whom"| d["Draw a sequence diagram"]
    q -->|"how the screen looks"| i["Show two screenshots"]
```

**What the evidence says for pictures.** The first three results come from lessons, not from PRs.

- Words near the picture beat words far from it: 22 of 22 tests, median effect 1.10 (a large effect) [4].
- Removing extra material helps: 23 of 23 tests, median effect 0.86 [4].
- A mark on the important part helps, but less: 24 of 28 tests, median effect 0.41 [4].
- Flowcharts beat written code logic for rules with branches, in a study with 82 students [7]. *(We saw only a summary of this study.)*

**What the evidence says against them**

- PRs with pictures took a median of 18.4 hours to merge, and similar PRs without pictures took 15.2 hours. The difference is not significant (p = 0.111) [5]. After the first answer, PRs with pictures took longer: 5.9 against 3.4 hours (p = 0.042), but the effect is very small. The study is about images and videos. It does not mention Mermaid.
- In requirements documents, a sequence diagram beside the text gave no better result in finding problems (p = 0.159). It did change how well students explained the problems (p = 0.005), but the gain depended on the reader's abilities [6].
- About one third of the picture links in PRs could not be opened later [5]. Mermaid does not have this problem, because its source is in the text.

**Tables.** The format must fit the task [8]. For exact values we choose a table; this is our judgment.

**Size of a picture.** Use as few elements as possible, one start and one end, and labels that start with a verb. Split a process model above 50 elements [9]. That limit is for business process models, not for PR pictures. For a PR we choose 3 to 8 boxes; this number is a judgment, not a measured limit. The other end matters too: we found four bot diagrams, all in test-like repos of one author. Each had 2 boxes and 1 arrow, so a sentence says the same [27].

**Access for all.** Colour must not be the only signal. Text needs a contrast of 4.5 to 1. Use real text, not a picture of text [15].

## 3. What good teams and bots write

| Example | First line | Folded away | Learn from it |
| --- | --- | --- | --- |
| CodSpeed | "Merging this PR will **not alter performance**" [25] | Warnings, with their number | The heading is the answer to "can I merge?" |
| Archon factory bot | "ready for a maintainer after round 2, project checks passed" [26] | Fixed findings | It also says what it did **not** check |
| Codecov | — | — | By default, it edits its one comment and does not add new ones [24] |
| Copilot review | Findings on top since November 2026 [29] | Old findings | Empty sections are removed |

**Noise is a central problem of bots** [11]. In interviews, one developer said that people pay less attention to a bot that repeats itself [12]. The guidelines ask for a short overall result, a next step and no greetings. Their prototype keeps only the latest information of each bot [11].

**PR descriptions.** Google asks for a first line that says what the change does, then the problem and the reason [28]. PRs that say which feedback they need were 64 to 72% more likely to be merged [10]. This is a link, not a proven cause. Angular's template asks for the current behaviour, then the new behaviour [31].

**Review comments.** AI review comments with code are acted on more. In one study, 4.2% of the AI comments without code led to a change, and 23.2% of those with much code did. People's comments did better in both groups: 71.2% and 89.9% [13]. In another study, 75.5% of the AI comments with a code suggestion were resolved, and 64.6% without one [14]. These are links, not proven causes.

**Questions.** Decision templates share four parts: the question, the owner, the deadline and the options side by side. One of them also states what happens with no answer [34].

**Bug issues.** The Next.js form asks for a way to repeat the bug, then "current vs. expected", then the versions [30].

## 4. How a bot can show an image

| Way | Private repo | Verdict |
| --- | --- | --- |
| Mermaid in the text | Works | **First choice** |
| Image file in the repo, linked as `../blob/<branch>/<path>?raw=true` | Probably works: GitHub promises it only for images of *another* private repo [16] | **Second choice**, for screenshots |
| GitHub's own upload (`gh ... --attach`) | — | **Not possible for a GitHub App.** The server answers 404 [21]. Since October 2026 the tool itself no longer blocks Apps [35], but the server still refuses them |
| Image on another server | The image must be public, and anyone with the link can see it [22] | Do not use for private work |
| Inline SVG or `data:` image | Removed by GitHub [37] | Not possible |

GitHub documents the link form of the second way for issues, PRs and comments. We did not test it from a bot in a private repo.

## 5. What only the combination shows

- **The picture is a helper, never the carrier.** Studies show mixed gains, and the app can show source text. Both lead to the same rule: the text must be clear without the picture.
- **"Fold the proof" and "show a picture" collide.** Fold-out blocks reduce noise, but we cannot promise that Mermaid works in a closed one. So the picture stays open and small, and the long proof is folded.
- **One edited comment needs a good first line.** The reader sees only the latest state, so that state must be in the first line.

## 6. Recommendations for the Factory

The Factory already does much of this: it draws small pictures with a marked step, sets text colours, uses reply tables, and folds technical details. These are the gaps, best first:

| # | Change | Where | Basis |
| --- | --- | --- | --- |
| 1 | **Put the question first.** Today the text of a question starts with the background, and the question comes after it. An issue has the question in its title, but a question on a PR has no title | `Escalation.body` in `runtime/celestia/shared/domain/rules/escalation.py` | Medium: expert advice and good examples [3][25] |
| 2 | **Give the PR body the before and after picture and a "Your turn" line.** Today the body is a summary, then `## Built` and `## Decided`. The general writing rules ask for a before and after and a picture, but the PR step does not name them | `skills/factory-dev/SKILL.md` | Medium: Angular asks for before and after in words [31]. The picture is our judgment [5] |
| 3 | **Show the state in one edited comment for each PR.** Today only an open question to the User is edited in place (`ask_once`). Other comments are added each time, and so are Blueprint reviews | `comment_once` in `github_writes.py` | Medium [11][12][24] |
| 4 | **Do not put Mermaid in closed blocks** until a test shows that it works. The issue of the day does this now | `change_issue.py` | Weak: known only from GitLab [33] |
| 5 | **Add `accTitle` and `accDescr`** to each picture that the runner draws | `user_message.py`. The Operations Director writes the Blueprint pictures, so its skill needs the rule too | Medium [15][36] |
| 6 | **Allow "no picture".** Ask for 3 to 8 boxes, or a sentence | The role skills, and the record schema: a before and after picture can have 10 boxes today, and an Escalation must have steps | Medium [4][9][27] |

These change the design, so they go through `bmad-correct-course` first.

## 7. Open questions

| Question | How to answer it |
| --- | --- |
| Does GitHub draw Mermaid in a closed `<details>` block? | Post one test comment in a scratch repo and look at it |
| Does the GitHub app draw Mermaid today? | Open the same comment on a phone |
| Does an image from the repo show in a private repo, when a bot posts the link? | The same test comment |
| Which Mermaid version does GitHub use? | Put a `mermaid` block with only the word `info` in the test comment |
| Do these formats help you? | Try them on five real PRs, then compare |

We found no usable source on formats for status updates. Format 4 uses the general rules only.

## Sources

"Page" means that we read the source page. "Summary" means that we saw only a search summary, so the claim is weaker.

| # | Supports | Publisher | Published | Accessed | Confidence |
| --- | --- | --- | --- | --- | --- |
| [1] | Short, scannable, neutral text: +124% usability | [Nielsen Norman Group](https://www.nngroup.com/articles/concise-scannable-and-objective-how-to-write-for-the-web/) | 1997-01 | 2026-12-31 | medium (page; old, 51 people) |
| [2] | People read the top and the left side | [Nielsen Norman Group](https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/) | 2017-11 | 2026-12-31 | high (page) |
| [3] | Conclusion first | [Nielsen Norman Group](https://www.nngroup.com/articles/inverted-pyramid/) | 2018-02 | 2026-12-31 | high as advice (page; no measurement) |
| [4] | Words near pictures, less extra material, marks | [Cambridge University Press, Mayer and Fiorella](https://www.cambridge.org/core/product/identifier/9781139547369%23C03520-12-1/type/BOOK_PART) | 2014 | 2026-12-31 | medium (abstract page; lessons, not PRs) |
| [5] | Pictures in PRs, merge time, dead links | [arXiv 2611.23289](https://arxiv.org/html/2611.23289v1) | 2026-11 | 2026-12-31 | medium (page; new preprint) |
| [6] | Sequence diagram beside a requirements text | [arXiv 2601.16009](https://arxiv.org/html/2601.16009) | 2026-01 | 2026-12-31 | medium (page; 38 students) |
| [7] | Flowcharts for branches | [Scanlan 1989, listing](https://www.bohrium.com/paper-details/structured-flowcharts-outperform-pseudocode-an-experimental-comparison/812459651546218496-2675) | 1989 | 2026-12-31 | low (summary) |
| [8] | The format must fit the task | [Vessey and Galletta, INFORMS](https://ideas.repec.org/a/inm/orisre/v2y1991i1p63-84.html) | 1991 | 2026-12-31 | medium (abstract page) |
| [9] | Few elements, one start and end, 50 elements | [Mendling, Reijers, van der Aalst](https://www.vdaalst.com/publications/p574.pdf) | 2010 | 2026-12-31 | medium (page; process models) |
| [10] | Naming the wanted feedback | [arXiv 2602.14611](https://arxiv.org/html/2602.14611) | 2026-02 | 2026-12-31 | medium (page; a link, not a cause) |
| [11] | Rules for GitHub bots | [arXiv 2211.13063](https://ar5iv.labs.arxiv.org/html/2211.13063) | 2022-11 | 2026-12-31 | medium (page; opinions of practitioners) |
| [12] | Bot noise | [arXiv 2103.13547](https://ar5iv.labs.arxiv.org/html/2103.13547) | 2021-03 | 2026-12-31 | medium (page; 12 interviews) |
| [13] | AI comments with code are acted on more | [arXiv 2508.18771](https://arxiv.org/html/2508.18771) | 2025-08 | 2026-12-31 | high (page) |
| [14] | AI comments with a suggestion are resolved more | [arXiv 2607.21997](https://arxiv.org/html/2607.21997) | 2026-07 | 2026-12-31 | medium (page; small effect) |
| [15] | Colour, contrast, real text | [W3C, WCAG 2.2](https://www.w3.org/TR/WCAG22/) | 2024-12 | 2026-12-31 | high (page) |
| [16] | Alerts, colour samples, `<picture>`, image links | [GitHub Docs, basic syntax](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax) | living page | 2026-12-31 | high (page) |
| [17] | Where Mermaid works | [GitHub Docs, diagrams](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams) | living page | 2026-12-31 | high (page) |
| [18] | Fold-out blocks | [GitHub Docs, collapsed sections](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/organizing-information-with-collapsed-sections) | living page | 2026-12-31 | high (page) |
| [19] | The GitHub app shows Mermaid source | [github/markup issue 1771](https://github.com/github/markup/issues/1771) | 2024-01 | 2026-12-31 | medium for 2024 (page) |
| [20] | The same, on phones | [GitHub Community 11595](https://github.com/orgs/community/discussions/11595) | 2022, last post 2026-01 | 2026-12-31 | medium (page; user reports) |
| [21] | A GitHub App cannot upload an image | [cli/cli issue 14309](https://github.com/cli/cli/issues/14309) | 2026-09 | 2026-12-31 | high (page; open, updated 2026-12-29) |
| [22] | Images from other servers | [GitHub Docs, anonymized URLs](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/about-anonymized-urls) | living page | 2026-12-31 | high (page) |
| [23] | 65,536 characters | [github-limits](https://github.com/dead-claudia/github-limits) | 2024 | 2026-12-31 | medium (page; tests by a user) |
| [24] | Codecov edits its comment | [Codecov Docs](https://docs.codecov.com/docs/pull-request-comments) | 2025-11 | 2026-12-31 | high (page) |
| [25] | Heading as the answer | [CodSpeed on aiohttp](https://github.com/aio-libs/aiohttp/pull/14998#issuecomment-8251772148) | 2026-12 | 2026-12-31 | high for this example (page) |
| [26] | Status report of a bot | [Archon PR 8828](https://github.com/coleam00/Archon/pull/8828#issuecomment-8250779417) | 2026-12 | 2026-12-31 | high for this example (page) |
| [27] | Bot diagrams with 2 boxes | [PR-Agent prompt](https://raw.githubusercontent.com/The-PR-Agent/pr-agent/main/pr_agent/settings/pr_description_prompts.toml) and [PRs of one author](https://github.com/ManPratap/export-service-a2/pull/5) | 2026-12 | 2026-12-31 | low (4 test-like PRs) |
| [28] | Order of a change description | [Google eng-practices](https://google.github.io/eng-practices/review/developer/cl-descriptions.html) | living page | 2026-12-31 | high (page) |
| [29] | Copilot review layout | [GitHub Changelog](https://github.blog/changelog/2026-11-06-copilot-code-review-api-management-and-review-overview-updates/) | 2026-11 | 2026-12-31 | high (page) |
| [30] | Bug form | [Next.js](https://raw.githubusercontent.com/vercel/next.js/canary/.github/ISSUE_TEMPLATE/1.bug_report.yml) | living page | 2026-12-31 | high (page) |
| [31] | Current behaviour, then new behaviour | [Angular PR template](https://raw.githubusercontent.com/angular/angular/main/.github/PULL_REQUEST_TEMPLATE.md) | living page | 2026-12-31 | high (page) |
| [32] | Text colour in dark mode | [talos-argocd-proxmox PR 4079](https://github.com/mitchross/talos-argocd-proxmox/pull/4079) and others | unknown | 2026-12-31 | medium (summary; several projects) |
| [33] | Mermaid in a closed block on GitLab | [GitLab MR 23662](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/23662) | 2020-01 | 2026-12-31 | low for GitHub (page) |
| [34] | Parts of a decision request | [MangoApps](https://www.mangoapps.com/templates/sites/decision-escalation-brief), [Atlassian](https://www.atlassian.com/software/confluence/templates/decision) | unknown | 2026-12-31 | low (page; vendors) |
| [35] | Fix in the GitHub tool | [cli/cli PR 14804](https://github.com/cli/cli/pull/14804) | 2026-10 | 2026-12-31 | high (page; merged) |
| [36] | Title and description in Mermaid | [Mermaid docs](https://github.com/mermaid-js/mermaid/blob/develop/packages/docs/intro/syntax-reference.md) | living page | 2026-12-31 | high for Mermaid (page) |
| [37] | Own test of GitHub's text renderer | [GitHub Markdown API](https://api.github.com/markdown), result in `digests/d1-probe-github-markdown-api.md` | 2026-12 | 2026-12-31 | high (own test of the service, not of a posted comment; does not cover Mermaid) |

## When to check again

| Claim | Published | Check again | Now |
| --- | --- | --- | --- |
| The GitHub app shows Mermaid source | 2026-01 | 2026-02-01 | **Too old: check first** |
| 65,536 characters limit | 2024-01 | 2024-07-01 | **Too old: check first** |
| A GitHub App cannot upload an image | 2026-12 | 2027-01-01 | Current |
| Alerts, removed tags, image links | 2026-12 | 2027-06-01 | Current |
| Layout of the review bots | 2026-12 | 2027-06-01 | Current |
| AI comments with code are acted on more | 2025-08 | 2027-08-01 | Current |
| Pictures in PRs do not speed up the merge | 2026-11 | 2028-11-01 | Current |

The next date for a current claim is 2027-01-01. One test comment on GitHub settles the two old claims and most open questions.
