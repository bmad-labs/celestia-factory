# Triage — Story 9.9, round 1

Recorded at the epic close from the round-1 evidence; the findings were fixed in the rounds named.

Sources: `report-verify-9-9-r1.md`, `review-blind-hunter-r1-s9-9.md`,
`review-edge-cases-hunter-r1-s9-9.md`, `review-verification-gap-finder-r1-s9-9.md`.

| Id | Source | Severity | Finding | Verdict |
| --- | --- | --- | --- | --- |
| 9.9-1 | edge | high | `hold --clear-draft` cleared without proving a prompt line was read (copy mode); the record lost the draft | fixed in `a095c5ed` (copy-mode refusal, no-line refusal, record before keys) |
| 9.9-2 | blind | medium | the clear keys ran before the record write; a failed write lost the text | fixed in `a095c5ed` |
| 9.9-3 | verifier | medium | `control.status.ended` outside the closed answer schema | clause 30 `842b1910`; fixed in `a095c5ed` |
| 9.9-4 | gap | high | `control.status` emitted a field the schema refused | fixed with clause 30 |
| 9.9-5 | blind | medium | `board_is_missing` accepted any 404 | fixed in `d96d0755` (the real `gh project` message) |
| 9.9-6 | edge | medium | a 300-line draft kept only the visible tail silently | fixed in `bb332a0c` (the real box top + marker) |
| 9.9-7 | edge | medium | a retried stop overwrote the finished record and its ended Agents | fixed in `d96d0755` |
| 9.9-8 | blind | medium | the grey hint was recorded as a draft; multi-line drafts truncated | fixed in `d96d0755`/`bb332a0c` |
| 9.9-9 | verifier | low | `hold: null` answered `CF302`, not `CF101`; no-session `CF102` | fixed in `a095c5ed` |
| 9.9-10 | gap | low | a held ended Agent appeared twice in `control.status.agents` | fixed in `d96d0755` |
| 9.9-11 | verifier | low | the UAT grep expected a semicolon the output dropped | case fixed by the case owner |
