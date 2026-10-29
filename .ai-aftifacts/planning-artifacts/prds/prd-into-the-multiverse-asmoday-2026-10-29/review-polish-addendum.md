# Polish log: addendum.md

Date: 2026-10-29. Review: `bmad-review` with lenses `structure`, then `prose` (reader: humans; style: Microsoft Writing Style Guide). Structure model: Strategic/Context, used as a reference. Purpose: give the architecture and technical-design steps the detail and sources the PRD leaves out.

Word count: 1,216 before, 1,387 after (+171). The growth comes from the new video-key line, clearer full sentences, and FR cross-references. The duplicate merges removed about 60 words.

## Edits applied (15)

| # | Section | Pass | Change |
|---|---|---|---|
| 1 | Intro | structure + prose | Turned the fragment into a full sentence. Added a video-key line (V-FOCUS, V-HARNESS, V-DARK, V-ORG, V-SKILL), copied from `reconcile-videos.md`. H and J used the keys without defining them. |
| 2 | A | prose | Split the long agent-teams bullet into short sentences. Marked the options as open (PRD §9 Q2). |
| 3 | A | prose | Factory Missions bullet: active voice ("a script can exercise the app"). |
| 4 | B | structure | Added a one-line pointer to K, which maps the same parts to BMAD-METHOD. |
| 5 | B | structure (MERGE) | The "Lab build loop" row repeated K's "Lab run" row. Moved its unique details into K and left a pointer. |
| 6 | C | structure + prose | Heading "(proposal)" became "(suggested)", because Proposal is a glossary term (an Administrator PR). Moved the Anthropic "references, not retelling" point next to the `refs` field it explains. Rewrote the bullets as full, active sentences. |
| 7 | D | prose | Added commas to separate the three layers. Split the `index.md` / `log.md` line. Rephrased the "single-maintainer assumption" fragment. |
| 8 | E | prose | Split the Cognition bullet. Linked the reply path to FR-10 (the Leader contests comments). Changed "User Decision Record" to the glossary term "Decision Record" (FR-18). |
| 9 | F | structure (MERGE) + prose | Merged J's "Held-out check" item into F with the V-HARNESS 4/14 → 13/14 figure. Changed "held-out scenarios" to "held-out past cases" and noted that they are not Holdout Scenarios. This removes the clash with the glossary term and matches FR-25 and `reconcile-videos.md` G7. Noted that FR-25 holds this as an `[ASSUMPTION]`. Split the rollback point into its own bullet. Rewrote the LangSmith, Bugbot and ACE bullets as plain sentences. |
| 10 | G | prose | Rewrote "~4x chat tokens" as full sentences. Split the Matt Pocock sentence. Linked the cost baseline to SM-6. |
| 11 | H | structure (MERGE) | Merged J's "Environment readiness" item into the scorecard bullet. "Could become a start check in FR-1" was out of date, because FR-1 now has that check. |
| 12 | J | structure (MERGE) | Replaced "Environment readiness" and "Held-out check of Proposals" with one-line pointers to H and F. Tightened "FR-22 sets the evidence rule". |
| 13 | K | structure (MERGE) | The "Lab run" row now includes B's details: `blocked` with a reason, a stop after 5 non-converging review rounds, and the saved patch. |
| 14 | K | prose | Added a blank line before the Notes list so it renders as a list. |
| 15 | K | prose | "Upgrade BMAD-METHOD before building the Factory" read as a settled decision. It now says the target version is still open (PRD §9 Q5). |

Facts, sources, URLs, file names, skill names, statuses and numbers are unchanged. Section letters A–K are unchanged.

## Findings not applied

| Finding | Pass | Reason |
|---|---|---|
| B "Split Blueprint" names `bmad-create-epics-and-stories` / `bmad-sprint-planning`, but K names `bmad-agent-po` (Sofia) for the same job. | structure (QUESTION) | This is a content choice, not a wording problem, and `bmad-agent-po` is not installed yet (PRD §9 Q5). Left for the architecture step. |
| B "Release retro / Administrator input" and K "Epic close" both map to `bmad-retrospective`. | structure (MERGE) | Each row is one line. They use different triggers (Release vs Epic), and a pointer would not be shorter. |
| J "Trust ladder" is a not-in-v1 idea and could move to H. | structure (MOVE) | The brief allows only reordering inside a section and merging duplicates. This item is not a duplicate. |
| A heading "(for architecture)" repeats the purpose of the whole addendum. | structure (CUT) | Minor. Headings left as they are to keep the letters and anchors stable. |
| G "cheaper model for picking": what is picked is unclear. | prose | The sources do not say what "picking" means. Guessing ("picking the next ticket") could change the meaning. |
| H "(Port video)" could use the key V-ORG. | prose | This is a source label. The brief says not to change sources. |
| K uses "ticket", "epic" and "story" in lowercase rather than Story / Epic. | prose | These cells describe BMAD-METHOD's own terms in a mapping table, so its wording is correct there. |
| A "Leader → Lab → Supervisor → Administrator hierarchy" does not match the PRD roles (the Administrator does not sit under the Supervisor). | prose | Changing it would change content. Flagged for the architecture step. |
| K note "a useful size limit for Stories" (500 lines). | prose | It is already non-binding wording. The PRD sets no size limit, and the note does not claim one. |
