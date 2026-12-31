# Digest d2-reading, round 2, part 1: reading, pictures, tables, diagrams, bot comments

All sources accessed 2026-12-31. 7 pages opened with useful content.

How to read the "Read" field:

- **page**: page opened in this run through WebFetch. WebFetch returns answers and quotes through a small model. Check a quote against the page before you publish it.
- **abstract page**: only abstract or summary opened. Full text not read.
- **excerpt only**: seen only in a WebSearch result summary. Page not opened. Do not use as a firm number.

"Reading for the bot" lines are inference by this researcher, not claims of the source.

## Q1. When a picture beats text

### C1. Words and picture placed together beat words and picture apart

- Claim: Spatial contiguity supported in 22 of 22 experimental tests, median effect size 1.10. Temporal contiguity: 9 of 9, median 1.22.
- Source: https://www.cambridge.org/core/product/identifier/9781139547369%23C03520-12-1/type/BOOK_PART (Mayer and Fiorella, chapter in The Cambridge Handbook of Multimedia Learning, pp. 279-315)
- Publisher: Cambridge University Press. pub_date: 2014 (online 2014-08-05)
- Confidence: medium-high for the number; medium for transfer to GitHub (multimedia lessons, not PR text)
- Class: evidence. Read: abstract page
- Quote: "supported in 22 out of 22 experimental tests, yielding a median effect size of 1.10"
- Reading for the bot: put labels inside the diagram, and put the explaining sentence directly beside it.

### C2. Extra material removed gives better learning (coherence)

- Claim: Supported in 23 of 23 tests, median effect size 0.86.
- Source, publisher, pub_date: same as C1
- Confidence: medium-high. Class: evidence. Read: abstract page
- Quote: "supported in 23 out of 23 experimental tests, yielding a median effect size of 0.86"
- Reading for the bot: no picture, badge or detail that does not serve the reader's decision.

### C3. Cues that point at the important part help, less strongly (signalling)

- Claim: Supported in 24 of 28 tests, median effect size 0.41.
- Source, publisher, pub_date: same as C1
- Confidence: medium. Class: evidence. Read: abstract page
- Quote: "supported in 24 out of 28 experimental tests, yielding a median effect size of 0.41"
- Contradiction: a search excerpt of another Mayer chapter (UNH-hosted PDF, https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf) gives 26 of 28 tests and 0.70. Excerpt only. Direction agrees, size does not.

### C4. Redundancy result is about spoken plus printed text, not about picture plus text

- Claim: Graphics plus narration beat graphics plus narration plus printed text: 16 of 16 tests, median 0.86.
- Source, publisher, pub_date: number same as C1. Definition from the 2021 edition chapter (Fiorella and Mayer, pp. 185-198, online 2021-11-19): https://www.cambridge.org/core/books/cambridge-handbook-of-multimedia-learning/principles-for-reducing-extraneous-processing-in-multimedia-learning/F29A19FCD34C542806F736E0661C05F5
- Confidence: high that it does not transfer directly. Class: evidence. Read: abstract page (both)
- Quote (2014): "supported in 16 out of 16 experimental tests, yielding a median effect size of 0.86"
- Contradiction: UNH-hosted chapter excerpt gives 8 of 12 tests and 0.10 for captions added to narrated graphics. Excerpt only.
- Reading for the bot: a PR has no narration. Do not cite this principle as proof against a caption or text beside a diagram.

### C5. A diagram helps through search and recognition, and only when built for it

- Claim: Larkin and Simon (1987) separate diagrammatic from sentential representations. Value depends on how easy it is to search and to recognise relevant information. Diagram must be constructed to use these features.
- Source: Cognitive Science 11, pp. 65-99. Listing: https://www.bibsonomy.org/bibtex/10cdf89e38b0bfc129df03d1f4d9999be/michael ; full text PDF: https://mechanism.ucsd.edu/bill/teaching/F12/cs200/Readings/larkin.whyadiagramissometimesworth.1987.pdf
- Publisher: Cognitive Science (journal). pub_date: 1987
- Confidence: medium. Class: evidence (theory, no effect size). Read: excerpt only
- Excerpt text: "To be useful a diagram must be constructed to take advantage of these features"
- Note: "groups information needed together" came from a secondhand slide deck in the search result.

### C6. Interesting but irrelevant details reduce learning (seductive details)

- Claim: Meta-analysis of 58 studies, more than 7,500 students (Sundararajan and Adesope, Educational Psychology Review, 2020): learners with seductive details scored lower. Effect described elsewhere as small to moderate.
- Source: https://news.wsu.edu/press-release/2020/03/19/seductive-details-inhibit-learning (university press release)
- Publisher: Washington State University. pub_date: 2020-03-19
- Confidence: medium. Class: evidence. Read: excerpt only
- Excerpt text: "performed lower on learning outcome measures than those who learned without the extraneous information"
- Contradiction: 2021 study, https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8442593/ , excerpt: "Results did not reveal a consistent detrimental effect of high-interest details on core content recall and transfer". Excerpt only.

### C7. Decorative pictures: near zero effect. Pictures that show the content: often help

- Claim: 2025 meta-analysis, 42 studies, 158 effect sizes, pictures added to text-based test items. Decorative pictures: little to no overall effect. Representational pictures: often supported performance.
- Source: not confirmed. Search result did not tie the claim to one URL. Candidates: https://link.springer.com/article/10.1007/s10648-025-10112-5 and https://link.springer.com/doi/10.1007/s10648-024-09883-0
- Publisher: Springer (probable). pub_date: 2025 (from excerpt)
- Confidence: low-medium. Class: evidence. Read: excerpt only
- Excerpt text: "decorative pictures exert little to no effects overall"
- Contradiction inside topic: another 2025 excerpt speaks of "the negative effects of informative pictures". Open both before use.

## Q2. Software diagrams versus text, controlled experiments

### C8. Sequence diagram added to text did not improve finding of issues

- Claim: 38 master's students, crossover. F1 for issue detection: text 0.471 (SD 0.145), text plus UML sequence diagram 0.457 (SD 0.116). Main effect not significant (p = 0.1587).
- Source: https://arxiv.org/html/2601.16009v1 (Broccia, Vegas, Ferrari)
- Publisher: arXiv preprint. pub_date: 2026-01-22
- Confidence: medium-high (small sample, students, preprint). Class: evidence. Read: page (first 100,000 of 112,719 characters)
- Quote: "UML diagrams may not universally improve requirements inspection accuracy."

### C9. Same study: justification quality changed with the diagram, and depended on reader ability

- Claim: UML main effect on justification accuracy significant (p = 0.0054, effect size 12.2%). Median was 4 on a 0-4 scale for both treatments. Three-way interaction with mental rotation and working memory: p = 0.0013, effect size 13%. Better justification under UML only when both abilities were high. Interaction on F1 was not significant at 0.05 (p = 0.0774).
- Source, publisher, pub_date: same as C8
- Confidence: medium. Class: evidence. Read: page
- Quote: none captured; numbers as returned from the page
- Reading for the bot: a tired reader has less working memory to spend, so a diagram must not be the only carrier of a fact. This is inference; the study did not test tired readers.

### C10. Related work reported by the same paper: mixed

- Claim: Albayrak (2009): UML raised total defects reported, not correct ones. Ghafory (2021): correct-fault counts similar; text-only group reported more incorrect faults; diagram group finished in less time.
- Source, publisher, pub_date: same as C8 (secondary report; originals not opened)
- Confidence: medium. Class: evidence. Read: page (as retold by C8)

### C11. Structured flowcharts beat pseudocode for conditional logic

- Claim: Scanlan (1989), 82 MIS majors, three complexity levels. Flowcharts gave better comprehension, and needed less time at each complexity level.
- Source: https://www.bohrium.com/paper-details/structured-flowcharts-outperform-pseudocode-an-experimental-comparison/812459651546218496-2675 (listing of the paper)
- Publisher: listing site; original paper by Scanlan. pub_date: 1989
- Confidence: medium. Class: evidence. Read: excerpt only
- Contradiction: Shneiderman (1982), https://www.cs.umd.edu/users/ben/papers/Shneiderman1982Control.pdf , excerpt: detailed flowcharts ineffective; data structure descriptions or diagrams more helpful than pseudocode or macro flowcharts. Scanlan criticised the earlier studies: only correctness measured, programs too simple.
- Reading for the bot: flowchart for branching logic, not for a straight list of steps.

### C12. Sequence diagrams helped mainly able, experienced readers

- Claim: Family of five experiments (Abrahão, Gravino, Insfran and others), students and professionals. Sequence diagrams improved comprehension of functional requirements mainly for high ability and more experience.
- Source: https://iris.unibas.it/retrieve/dd9e0b50-85ca-1e84-e053-3a05fe0aa940/PrintedPaper.pdf (probable match in search result)
- Publisher: university repository copy. pub_date: not seen
- Confidence: low-medium. Class: evidence. Read: excerpt only
- Agrees with C9 in direction.

### C13. Use case diagram added to text improved comprehension

- Claim: Improvement in familiar and unfamiliar domains. Level of diagram detail made no significant difference.
- Source: https://zenodo.org/records/1331437/files/4046.pdf
- Publisher: Zenodo copy. pub_date: not seen
- Confidence: low-medium. Class: evidence. Read: excerpt only

## Q3. Tables, graphs, prose

### C14. Match the format to the task (cognitive fit)

- Claim: 128 MBA students. Performance improved markedly for symbolic tasks when representation matched the task. Matching skills added only small effects. Participants preferred tables to graphs.
- Source: https://ideas.repec.org/a/inm/orisre/v2y1991i1p63-84.html (Vessey and Galletta, Information Systems Research 2(1), 63-84)
- Publisher: INFORMS; abstract on RePEc. pub_date: 1991
- Confidence: medium-high. Class: evidence. Read: abstract page
- Quote: "our research can be viewed as investigating the fit of technology to task,"

### C15. Table for one exact value, graph for a comparison

- Claim: In that 1991 study, tables gave higher accuracy and faster times than line graphs for reading single values. Graphs did better for comparing differences between pairs of points.
- Source: https://www.frontiersin.org/articles/10.3389/fpsyg.2013.00980/full (later review)
- Publisher: Frontiers in Psychology. pub_date: 2013
- Confidence: medium. Class: evidence. Read: excerpt only
- Contradiction: https://core.ac.uk/download/301364301.pdf , excerpt: tables more accurate than graphs for spatial questions also, against the theory.
- Reading for the bot: table is the safe default for facts, states and counts. Chart only when the message is a trend or a difference.

## Q4. Diagram size and layout

### C16. Split a model above 50 elements; one start event

- Claim: 7PMG (Mendling, Reijers, van der Aalst, 2010, Information and Software Technology), as listed in a university lecture: decompose a model with more than 50 elements; use one start event. In that lecture's priority order, decomposition is second after "Model as structured as possible".
- Source: lecture in the search result, URL not tied to the claim (candidate https://is.muni.cz/el/fi/jaro2014/PV207/um/06_bestPractice.pdf?lang=en). Paper: https://www.vdaalst.com/publications/p574.pdf ; record: https://research.tue.nl/en/publications/seven-process-modeling-guidelines-7pmg/
- Publisher: lecture slides; paper by Elsevier journal. pub_date: 2010 (paper)
- Confidence: medium. Class: pattern. Read: excerpt only
- Excerpt text: "Decompose a model with more than 50 elem"
- Reading for the bot: 50 is a limit for trained process modellers with a full canvas. A diagram in a PR needs a much lower limit. No source read here gives that lower number; set it as a project choice.

### C17. Verb-object labels

- Claim: 7PMG includes verb-object activity labels, for example "enter count results".
- Source: search result for the same query; candidate https://ceur-ws.org/Vol-554/epk2009-paper03.pdf (opened, but returned as unreadable binary)
- Publisher: CEUR-WS (candidate). pub_date: 2009 or 2010, not confirmed
- Confidence: medium. Class: pattern. Read: excerpt only
- Excerpt text: "the action is captured as a verb and used in the imperative form of the verb at the beginning of the label"

### C18. Few elements, few paths per element; layout evidence is thin

- Claim: BPM 2009 tutorial summary repeats few elements and few routing paths per element, and says the two can conflict. Another source says only a few studies tested how layout features change understanding.
- Source: https://column2.com/tag/bpm2009/page/2/ ; layout and flow direction: https://ar5iv.labs.arxiv.org/html/1602.02992
- Publisher: conference blog; arXiv. pub_date: 2009; 2016 (from arXiv id)
- Confidence: low-medium. Class: pattern. Read: excerpt only

## Q5. Answer first, and what people read

### C19. Unformatted text gets the F-pattern: top and left side only

- Claim: Fixations concentrate at top and left. Occurs when text has little or no web formatting, the user wants to be efficient, and the user is not interested enough to read every word. Default when no strong cue leads the eye. Pattern identified in 2006, checked again in 2017. Example heatmaps on the page: more than 45 people, and 47 people.
- Source: https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/ (Kara Pernice)
- Publisher: Nielsen Norman Group. pub_date: 2017-11-12, last reviewed 2026-08-19
- Confidence: high for the pattern; the page gives no percentage of text read. Class: evidence. Read: page
- Quote: "The F-pattern is the default pattern when there are no strong cues to attract the eyes towards meaningful information."

### C20. Countermeasures to the F-pattern

- Claim: Most important points in first two paragraphs. Headings that stand out and start with the most informative words. Bold key terms. Group related content. Bullets or numbered lists. Descriptive link text. Cut unneeded content.
- Source, publisher, pub_date: same as C19
- Confidence: high. Class: pattern. Read: page
- Quote: "Do the work for the users instead of forcing them to exert effort and take bad shortcuts."

### C21. Conclusion first (inverted pyramid)

- Claim: Conclusion first, then details in falling importance. Reader can stop at any point and still have the main point. First sentence of each paragraph carries the most. Add a summary or key-point list.
- Source: https://www.nngroup.com/articles/inverted-pyramid/ (Amy Schade)
- Publisher: Nielsen Norman Group. pub_date: 2018-02-11
- Confidence: high as advice. Page cites no measured effect. Class: pattern. Read: page
- Quote: "The first sentence of every paragraph should be the most important."

## Q6. Bot comments on GitHub

Base for C22 to C25: https://ar5iv.labs.arxiv.org/html/2211.13063 , "Guidelines for Developing Bots for GitHub" (Wessel, Zaidman, Gerosa, Steinmacher). Publisher: arXiv. pub_date: 2022-11 (from arXiv id; ar5iv page shows an unrelated "2019"). Method: survey of 205 contributors and 23 maintainers, interviews with 21 practitioners, design fiction sessions with 32 participants. Read: page. The guidelines come from what people said, not from a measured effect on reading.

### C22. Short overall result, link to detail

- Claim: G#1: report overall result, point to sources for more. G#5: state what the bot does, for example in a footnote or link.
- Confidence: high. Class: pattern
- Quote: "conciseness over completeness"

### C23. Pass or fail goes in a status check, not in one more comment

- Claim: G#2: use status checks for overall outcomes.
- Confidence: high. Class: pattern
- Quote: "overloading pull requests with additional comments"

### C24. Every message carries a next step, in direct words

- Claim: G#3: pair outcome with concrete next step. G#4: no greetings, thanks or other human-like filler.
- Confidence: high. Class: pattern
- Quote (participant): "if it is not actionable, then it is not useful."

### C25. One current entry per bot, grouped by category, details expandable

- Claim: Mediator bot prototype. S#1: one dedicated place for bot information. S#2: only the most recent information of each bot, so each bot appears once in a summary table, with full comments expandable. S#3: group into categories such as "warnings" and "information". G#6: configurable notifications.
- Confidence: medium-high (prototype design strategy). Class: pattern
- Quote: "warnings" and "information" (category names)
- Reading for the bot: one comment, edited in place, summary table on top, details in a collapsed section. "Edit in place" is this researcher's reading of S#2, not the paper's wording.

## Contradictions

- Diagram versus text for software: C11 and C13 for diagrams; C8 finds no detection gain; C9 and C12 say gain depends on reader ability; Shneiderman (1982) finds detailed flowcharts ineffective.
- Mayer effect sizes differ between chapters: signalling 0.41 or 0.70; redundancy 0.86 or 0.10 (second value of each pair is excerpt only).
- Seductive details: 58-study meta-analysis negative; 2021 study finds no consistent harm. Both excerpt only.
- Tables versus graphs for spatial questions: theory says graph, one excerpt says table more accurate.

## Leads

- https://www.vdaalst.com/publications/p574.pdf : 7PMG paper itself. Needs a PDF text tool for the exact G1 to G7 wording.
- https://ar5iv.labs.arxiv.org/html/1602.02992 : flow direction in process models, readable HTML.
- https://link.springer.com/article/10.1007/s10648-025-10112-5 and https://link.springer.com/doi/10.1007/s10648-024-09883-0 : picture meta-analysis candidates (C7).
- https://www.frontiersin.org/articles/10.3389/fpsyg.2013.00980/full : open text on tables versus graphs.
- https://iris.unibas.it/retrieve/dd9e0b50-85ca-1e84-e053-3a05fe0aa940/PrintedPaper.pdf : five-experiment family on sequence diagrams.
- https://link.springer.com/article/10.1007/s11251-023-09632-w : 2023 paper on seductive details, reviews effect size.
- NN/g "How Little Do Users Read" (linked from the inverted pyramid page): likely home of a percentage of text read. Not opened.

## Looked for, not found

- Exact text of all seven 7PMG guidelines. "One end event" and edge crossings not confirmed in any source seen.
- A maximum diagram size for a non-expert reader or for a PR.
- Measured effect of inverted pyramid. NN/g page gives none.
- Percentage of page text read. Not on the two NN/g pages opened.
- Prior-knowledge effect with a number for pictures versus text. Mayer abstracts do not mention it.
- Study of pictures versus text with tired readers or non-native English readers. No query was spent on it; none appeared in results.
- Prose versus table experiment. Results covered tables versus graphs only.

## Not done

- Wessel CSCW 2021 noise paper not opened: budget spent. Q6 rests on arXiv 2211.13063 alone.
- https://link.springer.com/article/10.1023/A:1009797801907 answered with a login redirect. Not read.
- Budget: 20 tool calls used, 7 useful pages opened of 14 allowed.
