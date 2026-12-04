# Triage — Story 9.11, round 3 (final targeted)

Base `6d9e69c`; reviewed head `7d641b1`.
Sources: `report-verify-9-11-r3.md`, `review-blind-hunter-r3-s9-11.md`,
`review-edge-cases-hunter-r3-s9-11.md`, `review-verification-gap-finder-r3-s9-11.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| Q1 | blind, edge | high | A `ready_pr` failure (`CF501`/`CF502`) is stored as the final `request.refused` under the DM's deterministic id; `_outcome_of` replays it, so a retry never calls `ready_pr` again. The test hides it with a non-canonical id. | Do not replay a transient GitHub failure as a final outcome: a retry with the same id re-executes. Test the canonical id twice: two ready attempts, then the merge. |
| Q2 | blind, edge | high | A draft Story PR is refused after `_done_commit` pushed the `done` commit, and the refusal skips `_hand_back`, stranding the run at `merging`. | Check the kind/draft before `_done_commit`; a refused Story draft hands the run back to `claimed` and pushes nothing. Test the branch head and the run state. |
| Q3 | gap | high | The ready-before-push test does not move the fake head on `_approve`, so moving `_ensure_ready` after `_approve` stays green. | Assert `origin/plan/<slug>` still equals the old head after a ready failure; the mutation must fail. |
| Q4 | edge | medium | An upgrade re-announces every historical inline comment to the DM. | Start the inline cursor at "now" on the first read; test a seeded history writes no items. |
| Q5 | edge | medium | A permanent inline fault pins the cursor and re-reads N times per loop with no ceiling. | Count retries per review in memory; after a named cap write one health row and leave the review for the next upgrade. Test the cap. |
| Q6 | edge, blind | medium | Inline-comment keys can collide with PR-comment keys; an unparseable/numeric-missing review id is dropped silently. | Prefix inline keys (`review-comment:<id>`); a missing id skips the review and retries, never `()`; test both. |
| Q7 | edge, blind | medium | The total context cap cuts inside the last quote and drops its recommendation; the cap test derives from the constant. | Cut at a flag boundary with a `… and N more` marker; the test uses a literal 20,001. Test 13 flags. |
| Q8 | edge, blind | low | `review_comment` is uncapped (44 flags = 68,370 > 65,536); the inline item `ref` is the PR, not the discussion permalink; `ValueError` is not caught in the inline read. | Cap the comment body; use the `#discussion_r<id>` permalink; catch `ValueError`. Tests for the cap and the ref. |
| Q9 | gap | low | The Story record still quotes the old `CF208` sentence; T12 has no owner. | Update the record and add the owner. |

## Process note

Three review rounds are done. This batch is followed by a verifier-only confirmation and a leader diff
read; no fourth lens set, because every high names its mechanism and the verifier mutates each one.
