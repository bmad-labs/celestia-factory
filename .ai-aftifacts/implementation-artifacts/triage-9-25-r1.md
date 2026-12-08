# Story 9.25 round 1: leader triage

Base: `9775006e`. Reports: `report-9-25-verify.md`, `review-9-25-blind-r1.md`, `review-9-25-edge-r1.md`,
`review-9-25-gap-r1.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| S1 | blind H, edge F3 | `silver_review.py:123-125` cuts the PR comment at `COMMENT_CHARS` with a plain slice: with 2000 flags on one path (1159 lines) the cut leaves 0 fences and drops `ACTION`; in a smaller case it ends mid-quote with the fence open. | Cut on a whole-line boundary, close an open fence, and always keep `ACTION` last. When the flag lines alone exceed the budget, keep a prefix of them and put the "… and N more" marker before the quote, so the reader sees a closed block and the ask. Test: 2000 flags on one path → length ≤ `COMMENT_CHARS`, exactly one closed fence (or none, if no quote fits), the last line is `ACTION`, the marker names the dropped flags. |
| S2 | blind M, edge M F1 | Numbers are the input positions, but Markdown renumbers a list: flags `1.` and `3.` render as 1 and 2 while the recommendation line says `**1, 3**`. | Number the flags in print order (1..n across groups) and use those numbers in the recommendation lines. Update the tests that pinned the old order (`test_…:441` asserts `["1","3","2"]`). |
| S3 | edge F2 | A first quote longer than `CONTEXT_CHARS` leaves `kept` empty, so every later path is dropped. | Truncate one over-long quote (drop trailing lines, close the fence, add a marker) so the first block still fits; a later path that fits is still kept. Test: a 25 000-char first quote plus a small second path → both appear, the total ≤ `CONTEXT_CHARS`. |
| S4 | edge F4 | `risk_flags.py:368-371` drops a `[[package]]` row whose `version` is not a string; the old code stringified it, so a numeric version silently vanishes. | Stringify every scalar field it reads; test a lock row with a numeric version. |
| S5 | gap M | The `_fits` estimate including the "… and N more" marker is untested (mutant survives). | Test: 14 paths × a 1 392-char quote → total ≤ `CONTEXT_CHARS` and ends with the marker naming 3. |
| S6 | blind M | "… and N more" hides 117 of 200 flags from the issue body. | **Rejected as designed:** the 20 000-char cap and the marker are the spec's contract; the marker names the count. Recorded. |
| S7 | blind M | An `editable = "packages/foo"` workspace member still flags itself. | **Rejected per the approved Q2(a):** only the exact root is skipped. Add one test that a workspace member is still flagged, so the decision is pinned. |
| S8 | blind M | `_package_lock` keeps only `node_modules/` keys, hiding npm-workspace packages. | **Pre-existing and out of scope** (it predates this Story and the spec records it). Deferred with that reason; a new Story owns it. |
| S9 | blind low | Test-helper precision, a pyproject with no name, a pathless blank line, doc wording. | Fix the two cheap ones (the docstring wording of the cap and a pyproject with no `[project].name` test). Reject the rest as low. |

## After the fixes

Four gates with counts, then the same verifier re-runs the gates and the mutants, and three fresh reviewers read
`9775006e...<new head>`.
