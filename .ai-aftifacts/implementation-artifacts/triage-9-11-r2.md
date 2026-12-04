# Triage — Story 9.11, round 2

Base `6d9e69c` (clauses 11-13 at `b1c6633`, 14-15 at `8683f34`); reviewed head `1848f05`.
Sources: `report-verify-9-11-r2.md`, `review-blind-hunter-r2-s9-11.md`,
`review-edge-cases-hunter-r2-s9-11.md`, `review-verification-gap-finder-r2-s9-11.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| P1 | blind | high | `watch_github_usecase.py:385`: an `review_comments` fault returns `()`, the review item is written without the inline words, the cursor advances and the `:366` guard makes the loss permanent. | Return `None` on a read fault; skip that review and keep it out of the seen set so the next loop retries. Test a fault once, then success. |
| P2 | edge | high | `execute_request_usecase.py:1967` marks ready after `_approve` pushes `H1`; a `ready_pr` failure leaves the Plan PR stuck (retry fails `_check_pr` and has no Decision Record at `H1`). | Mark ready before `_approve` pushes the head. Test a failed ready then a retry that succeeds. |
| P3 | gap, verifier | high | The Plan and Silver edit-guard tests never execute the guard (cursor `09:00`, fixture `08:30`); deleting `:355`/`:366` stays green. | Real tests: cursor at now, fixture edited after it, one item and a cursor advance; deleting each guard fails its test. |
| M1 | blind | medium | The review item key changed from node id to numeric, so an upgrade can write a duplicate `user-review` and wake per review. | Keep one stable key across the change (prefer the node id, keep the numeric only for `ref`), or dedupe by author + `submittedAt`. Test the old-key record then the new read. |
| M2 | edge | medium | An inline comment added after its review is submitted reaches no item. | Read `pulls/<n>/comments` as `user-reply` items keyed by comment id, or re-read a review's comments each loop; test a comment added later. |
| M3 | edge | medium | The Silver context caps each quote but not the total; 13 flags measured 21,232 characters against the 20,000 schema cap. | Cap the whole context at 20,000 characters, keeping each quote bounded. Test 13 flags. |
| M4 | edge | medium | Any-kind draft PR is silently marked ready and merged. | Ready only a Plan PR; refuse a draft Story PR with a named reason. Test both kinds. |
| M5 | blind, gap | medium | `_inline_bodies`' `FactoryError` half is untested; the PO skill text is unpinned; `QUOTE_CHARS`/`QUOTE_LINE_CHARS` are untested. | One test each; removing the branch or the constants must fail. |
| M6 | blind, edge | medium | The `CF208` remedy still names an Escalation the PO, Dev, Validator and Architect cannot open. | Design clause 16 (landing now): name the Delivery Manager as the Escalation route. Update the constant and its test. |
| L1 | edge | low | `assignee` accepts an org or another user; a request-id collision; `_body(None)` gives `"None"`; the wiki/merge ready calls are unreachable in tests. | Accept or defer with a note; no product fix this round. |

## Not fixed

L1 items are recorded with owners; they do not block the AC.
