# Story 9.19 round 2: leader triage

Base: `0e4234ad` (code `74e0235e`). Reports: `review-blind-hunter-r2-s9-19.md`,
`review-edge-cases-r2-s9-19.md`, `review-verification-gap-r2-s9-19.md`, `report-verify-9-19.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R2-19-1 | BH H1 | A `/clear` rebind sets `last_stop_at=None`, so `since=started_at` (the old session's start); an Escalation from before the clear lets a new pane question pass. | On the rebind set `last_stop_at=now`, `last_outcome_at=None`, `turn_blocks=0`. Test: a pre-clear Escalation does not allow a post-clear question; a post-clear Escalation does. |
| R2-19-2 | BH M1 | `_is_prose` drops heading lines, so `## Should I park it?` no longer blocks. | A heading with a question counts; strip the `#` markers and test. |
| R2-19-3 | EC2-1, EC2-2, BH F8 | The trailing-block parser still misses `~~~` fences, indented code, pipe-less tables, footnote continuations and inline quoted spans. | One last-prose-paragraph parser: drop ` ``` ` and `~~~` fences, 4-space code, `>` quotes, table rows and separators (with or without pipes), footnote definitions/continuations, and inline quoted spans; headings are prose. Table tests for each. |
| R2-19-4 | EC2-4 | `_escalated` lost its fault guard; a corrupt escalation log raises and the hook fails open. | Catch the read fault, log one warning, treat as no Escalation (the question blocks, the safe answer). Test. |
| R2-19-5 | VG low | The one-snapshot `_rows` fix has no test. | Pass the first session list; a test with a registry that returns two different lists proves one read. |
| R2-19-6 | EC2-3 | The tail cut can land inside a fence; the parser then drops the rest. | If the tail starts inside a fence, keep the last complete prose paragraph from the end, or scan fences from the tail's end; test a 26000-char message whose cut splits a fence. |
| R2-19-7 | BH lows | `_rows` runs twice at the eighth block, and `may_escalate` is duplicated. | Pass the rows to the eighth-block branch; one `may_escalate` helper. |

Accepted/deferred unchanged (BH F9, BH F13, EC F4, EC F7).

After: four gates, mutants for R2-19-1, R2-19-2, R2-19-3; commit; verifier re-run; a round-3 review.
