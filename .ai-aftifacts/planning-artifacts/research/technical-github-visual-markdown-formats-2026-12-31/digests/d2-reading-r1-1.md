# Digest d2-reading-r1-1: how people read text and pictures in GitHub PRs, comments, issues

How to read this digest:

- **Part A**: page text was opened with WebFetch. WebFetch returns an extract made by a small model. Quotes are copied from that extract, not compared again with the page.
- **Part B**: search-result excerpt only. Page was not opened. Confidence is low. No numbers given there.
- Budget: 18 web calls, all used. 6 sources read.

## Part A. Claims from pages read

### Q1. Scanning and text

**A1**
- claim: Concise text, scannable layout and neutral tone each raised measured usability of a web text. Concise +58 %, scannable +47 %, objective +27 %, all three together +124 %, against a promotional control text. 51 users in this study.
- source: https://www.nngroup.com/articles/concise-scannable-and-objective-how-to-write-for-the-web/
- publisher: Nielsen Norman Group
- pub_date: 1997-01-01
- accessed: 2026-12-31
- confidence: medium (numbers are clear; study is old, web page text, not PRs)
- class: evidence
- quote: "scored 58% higher in measured usability when it was written concisely"

**A2**
- claim: "Scannable" in that study means: bullet lists, bold key words, photo captions, short sections, more headings.
- source: same as A1
- publisher: Nielsen Norman Group
- pub_date: 1997-01-01
- accessed: 2026-12-31
- confidence: high (definition); medium (transfer to GitHub)
- class: evidence
- quote: "used bulleted lists, boldface text to highlight keywords, photo captions, shorter sections of text, and more headings"

**A3**
- claim: Most users scan unfamiliar web text before they read it: 15 of 19 participants.
- source: same as A1
- publisher: Nielsen Norman Group
- pub_date: 1997-01-01
- accessed: 2026-12-31
- confidence: medium (small sample, old)
- class: evidence
- quote: "15 participants always approached unfamiliar Web text by trying to scan it before reading it."

### Q2. Pictures: when they help, when they do not

**A4**
- claim: PRs with an image, GIF or video in the description do NOT merge measurably faster. Hours to merge 18.36 (visual) against 15.22 (control), p=0.111. Time to first response also shows no significant difference (p=0.483). Compared: 891 visual PRs and 1,782 matched PRs without visuals.
- source: https://arxiv.org/html/2611.23289v1 (Hao, Hasan, Tian, Adams, "An Empirical Study of Visual Artifacts in Pull Request Descriptions")
- publisher: arXiv (preprint)
- pub_date: 2026-11 (PDF metadata: 2026-11-19)
- accessed: 2026-12-31
- confidence: medium (large data, matched; observational, new preprint)
- class: evidence
- quote: "Visual artifacts are thus associated with closer scrutiny of what users see, not with an overall faster review."

**A5**
- claim: Visual PRs get more discussion: 5.89 against 4.13 comments (+43 %), 1.58 against 1.35 reviewers (+17 %). Fixes to visual output after review: 4.7 % against 1.2 %. All effect sizes are small or negligible.
- source: same as A4
- publisher: arXiv (preprint)
- pub_date: 2026-11
- accessed: 2026-12-31
- confidence: medium (association, not cause)
- class: evidence
- quote: none returned beyond A4

**A6**
- claim: Before-state pictures are rare (6.8 % to 15.9 % by format). Authors suggest that PR templates ask for before-and-after views when existing behaviour or appearance changes.
- source: same as A4
- publisher: arXiv (preprint)
- pub_date: 2026-11
- accessed: 2026-12-31
- confidence: medium (prevalence measured; the benefit of before/after is a recommendation, not tested)
- class: pattern
- quote: "Visual artifacts therefore rarely give reviewers a visual baseline for the change."

**A7**
- claim: Do not put logs or errors in a picture. About 23.4 % of images show text such as logs, code or errors. Authors say to paste it as text, because text in an image cannot be searched and is not accessible.
- source: same as A4
- publisher: arXiv (preprint)
- pub_date: 2026-11
- accessed: 2026-12-31
- confidence: medium; agrees with WCAG 1.4.5 (A17)
- class: pattern
- quote: none returned (paraphrase)

**A8**
- claim: Linked media decays. About 33 % of visual URLs could no longer be retrieved (dead links or expired tokens).
- source: same as A4
- publisher: arXiv (preprint)
- pub_date: 2026-11
- accessed: 2026-12-31
- confidence: medium
- class: evidence
- quote: none returned (paraphrase)

**A9**
- claim: Bot pictures are mostly badges. Bots attach visuals to 57.0 % of their PRs; 95.7 % of those are SVG, mostly badges.
- source: same as A4
- publisher: arXiv (preprint)
- pub_date: 2026-11
- accessed: 2026-12-31
- confidence: medium
- class: evidence
- quote: none returned (paraphrase)

**Limit of A4 to A9:** study does not cover Mermaid diagrams or tables as categories. "Diagram" is only 2.1 % of sampled images. It cannot show that a Mermaid diagram helps or hurts.

### Q3. Diagram size

**A10**
- claim: No firm size limit exists for node-link diagrams. Survey of 152 studies: median graph tested has 18.5 nodes and 23 edges; three quarters use 100 nodes and 200 edges or fewer.
- source: https://ar5iv.labs.arxiv.org/html/1809.00270 (Yoghourdjian et al., "Exploring the Limits of Complexity")
- publisher: arXiv
- pub_date: 2018-09 (from arXiv ID)
- accessed: 2026-12-31
- confidence: high (what was tested); see A11 for the limit
- class: evidence
- quote: "Three quarters of studies use graphs with 100 nodes and 200 edges or less"

**A11**
- claim: The survey reports a rough upper threshold of 200 nodes and 10 % density. Authors read it as expert intuition, not controlled evidence. It is a ceiling for research graphs, not a target for a tired reader in a PR.
- source: same as A10
- publisher: arXiv
- pub_date: 2018-09
- accessed: 2026-12-31
- confidence: low as a design rule
- class: evidence
- quote: "Our findings, indicate a threshold at 200 nodes and 10% density."

### Q4. PR descriptions and bot comments

**A12**
- claim: Saying which type of feedback is wanted has the strongest link to merge: 64 to 72 % more likely to be merged. These PRs also have longer discussion and take slightly longer to close. Data: 80K PRs, 156 projects (these two counts come from the search excerpt).
- source: https://arxiv.org/html/2602.14611 (Pirouzkhah, Wurzel Gonçalves, Bacchelli, "The Value of Effective Pull Request Description", MSR 2026)
- publisher: arXiv / MSR 2026
- pub_date: 2026-02-16
- accessed: 2026-12-31
- confidence: medium (observational; PR data dates from June 2019)
- class: evidence
- quote: "64–72% more likely to be merged."

**A13**
- claim: A code explanation in the description is linked to 12 to 20 % higher chance of merge. Most other elements show negligible effect.
- source: same as A12
- publisher: arXiv / MSR 2026
- pub_date: 2026-02-16
- accessed: 2026-12-31
- confidence: medium
- class: evidence
- quote: "Most of the analyzed relationships showed negligible importance."

**A14**
- claim: What developers say they want differs from what is linked to outcomes. They rate purpose, reason and issue links as important in most PRs. They rate feedback type and review order lowest.
- source: same as A12
- publisher: arXiv / MSR 2026
- pub_date: 2026-02-16
- accessed: 2026-12-31
- confidence: medium (57 valid answers, 81 % from Europe). "Reason" was dropped from the outcome analysis (classifier precision 0.30), so its effect is unknown, not zero.
- class: evidence
- quote: "type of feedback needed and guidance on the order of file reviews were least frequently considered important"

**A15**
- claim: Effect of description length is unclear. This paper did not test it. It cites two earlier studies: one found no significant link to merge; one found that length explains 46.3 % of the variance in PR latency.
- source: same as A12 (second-hand; Zhang et al. 2022b, 2022c not opened)
- publisher: arXiv / MSR 2026
- pub_date: 2026-02-16
- accessed: 2026-12-31
- confidence: low
- class: evidence
- quote: "explaining 46.3% of the variance"

**A16**
- claim: Practitioners see repeated, dense and frequent bot comments as noise, and then pay less attention to the bot. They praise specific comments that name the exact lines and the next action. Authors suggest settings for the amount of information.
- source: https://ar5iv.labs.arxiv.org/html/2103.13547 (Wessel et al., "Quality Gatekeepers")
- publisher: arXiv
- pub_date: 2021-03 (from arXiv ID)
- accessed: 2026-12-31
- confidence: medium (noise findings come from 12 interviews, not an experiment)
- class: evidence
- quote: "[developers] pay less attention to it"; "these are the lines you edit that are not covered"

### Q5. Accessibility

Source for all rows of A17: https://www.w3.org/TR/WCAG22/ — publisher W3C — pub_date 2024-12-12 — accessed 2026-12-31 — confidence high — class standard. Quotes are the opening of each criterion; exceptions are not copied.

**A17**

| Claim | Criterion, level | Quote |
| --- | --- | --- |
| Every picture needs a text alternative with the same purpose | 1.1.1, A | "All non-text content that is presented to the user has a text alternative that serves the equivalent purpose" |
| Colour must not be the only signal | 1.4.1, A | "Color is not used as the only visual means of conveying information, indicating an action" |
| Text contrast at least 4.5:1 | 1.4.3, AA | "The visual presentation of text and images of text has a contrast ratio of at least 4.5:1" |
| Use real text, not a picture of text | 1.4.5, AA | "If the technologies being used can achieve the visual presentation, text is used to convey information" |
| Graphic parts (criterion's own list) at least 3:1 against adjacent colour | 1.4.11, AA | "The visual presentation of the following have a contrast ratio of at least 3:1 against adjacent color(s):" |

## Part B. Search excerpts only (page not opened, confidence low)

| # | Claim | Source | Publisher | pub_date | Class |
| --- | --- | --- | --- | --- | --- |
| B1 | Diagrams did not beat text: UML class diagrams and text comments gave similar comprehension benefit; both beat code alone (family of four experiments) | search result; most likely https://www.academia.edu/22417252/ (match of claim to URL not confirmed) | academia.edu copy | not seen | evidence |
| B2 | Results for software visualizations are mixed overall | search summary, no single URL confirmed | not confirmed | not seen | evidence |
| B3 | Extra interesting but irrelevant details have a small negative effect on learning; comprehension is hit most | https://www.eurekalert.org/news-releases/1127304 (press release) | EurekAlert | 2026 | evidence |
| B4 | Signalling (cues that mark key parts) improves learning | https://rex.libraries.wsu.edu/esploro/outputs/journalArticle/A-meta-analysis-of-signaling-principle-in/99900601052901842 | Educational Technology Research and Development | 2020 | evidence |
| B5 | Mayer: coherence, signalling, spatial and temporal contiguity have clear positive effects; redundancy effect is small | https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf | UNH copy of Mayer | not seen | evidence |
| B6 | Edge crossings hurt path-following more than finding a node | https://arxiv.org/pdf/0810.4431.pdf | arXiv | 2008 (from arXiv ID) | evidence |
| B7 | 7PMG: use few elements; split a model that is too large | https://www.vdaalst.com/publications/p574.pdf (PDF text not readable by the tool; rule text seen only on a flashcard site) | Information and Software Technology 52(2) | 2010 | pattern |
| B8 | GitHub's own advice: ordered headings, alt text, care with use and placement of emoji | https://github.blog/developer-skills/github/5-tips-for-making-your-github-profile-page-accessible/ | GitHub Blog | 2023-10-26 | pattern |
| B9 | Several emoji in a row, or emoji as bullets, disturb screen reader users, because each emoji name is read aloud | https://awesome-copilot.github.com/instruction/markdown-accessibility/ | community file, not official GitHub guidance | not seen | pattern |

## Contradictions

- Developers rate "feedback type" low, but it has the strongest link to merge (A12 against A14).
- Pictures in PRs go with more scrutiny, not with faster review (A4, A5). "Picture = faster" is not supported.
- Length: earlier studies disagree (A15).
- Diagram size: the 200-node figure (A11) and the much smaller modelling guideline (B7) answer different questions. Neither was tested on PR readers.

## Leads

- 7PMG paper, readable copy needed. Search excerpt gives a split point of 50 elements. Do not cite it before the paper is read. Dissertation with a 7PMG table: https://lume.ufrgs.br/bitstream/handle/10183/175028/001063588.pdf?sequence=1
- Graphical against textual design documents: https://link.springer.com/article/10.1007/s10664-019-09784-9 (fetch was redirected to a login page; content not checked, relevance is a guess).
- Bot noise theory, 21 practitioners (count from search excerpt): https://www.ime.usp.br/~gerosa/papers/CSCW2021Wessel.pdf
- Guidelines for GitHub bots: https://arxiv.org/pdf/2211.13063
- Reviewer-bot feedback on agent PRs, 2026; excerpt says relevance drops as volume grows: https://arxiv.org/pdf/2604.24450
- AI-agent PR descriptions and reviewer response: https://www.arxiv.org/pdf/2602.17084
- Multimedia learning overview of reviews (Noetel et al.): https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_journals_2657262139
- arXiv papers: use the `/html/` or ar5iv address. The `/pdf/` address was not readable by the fetch tool.

## Looked for, not found

- A tested node or edge limit for small diagrams in documents or PRs. Survey A10 says controlled studies are still needed.
- Text of the seven 7PMG guidelines from the paper itself.
- Any study of Mermaid diagrams or tables in PR descriptions.

Not searched (budget spent), so no conclusion:

- Inverted pyramid / answer first, F-pattern, eye-tracking numbers.
- Larkin and Simon original paper; only a mention in a search summary.
- Tables against graphs, comparison tasks.
- Layout direction (top-down against left-right).
- Studies with non-native English readers or tired readers.
- "60,000 times faster" myth: not met in this run.
