# Story 9.25 round 2: leader triage (round 3 fix)

Base: `3d89ee8d`. Reports: `report-9-25-verify.md` (`## Round 2`), `review-9-25-edge-r2.md`,
`review-9-25-gap-r2.md`, `review-9-25-blind-r2.md` (pending).

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| W1 | edge M G1 | A group that does not fit ends the loop (`silver_review.py:209`), so a later small path is dropped even though it fits. | Skip a non-fitting later group (`continue`) and keep scanning; the marker counts the skipped flags. The first group keeps the prefix truncation. Test: the edge input (`a.py`, 100 `uv.lock` flags, `tests/test_x.py`) → the test path appears. |
| W2 | gap M F1 | `_prefix_that_fits` ignores `CONTEXT_QUOTE_CHARS`; 500 flags + a 25 000-char quote gives a 104-char context with 0 fences and 501 hidden — S3's failure returns. | Thread the quote cap through the prefix fit (the block must carry the truncated quote). Test: the 500-flag case yields at least one fence and one flag line, total ≤ `CONTEXT_CHARS`. |
| W3 | gap M F2 | The whole-line truncation branch (`:256`) is untested; a multi-line oversized quote ends mid-line (`+l…`). | Test: a multi-line quote over the cap ends with a complete diff line plus the marker, never a half line. |
| W4 | gap | The marker-before-quote order and the non-scalar `version` skip are unpinned. | Pin both with assertions. |

## After the fixes

Four gates with counts, verifier re-runs gates and mutants, then Blind + Gap review `3d89ee8d...<new head>`.
