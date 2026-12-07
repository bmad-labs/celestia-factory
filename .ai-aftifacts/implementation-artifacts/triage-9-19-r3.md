# Story 9.19 round 3: leader triage (final parser pass)

Base `8cc25b25` (code `ea4ca7e0`). Reports: `review-blind-hunter-r3-s9-19.md`,
`review-edge-cases-r3-s9-19.md`, `review-verification-gap-r3-s9-19.md`, `report-verify-9-19.md`.

The last lens round found only parser/guard shapes. Fix these, then the verifier re-runs; no further
lens round (convergence decision), and the UAT is the live proof.

| # | Source | Finding | Fix |
| --- | --- | --- | --- |
| R3-19-1 | BH M1, EC3-3 | Any line with `|` is dropped, so a prose question containing a pipe is missed. | A table is a run of lines containing a separator row (a `---` cell). A lone pipe in a prose line stays. Test `… gh pr list | jq . … Should I do that?` blocks. |
| R3-19-2 | BH M2 | A 4-space nested list item (`    - Should I park it?`) is dropped as code. | Only non-list 4-space lines are code; a list marker at any indent is prose. Test the nested list. |
| R3-19-3 | BH M3, EC3-1, EC3-2 | Fence matching ignores the marker type and a heading's closing `##` can hide a bare question; a footnote continuation can hide it. | Track the fence marker type (` ``` ` vs `~~~`); strip a heading's closing ` #+` only when it follows whitespace; drop footnote definitions and their continuations only when the continuation is indented and the footnote block has no `?`. Test the three shapes. |
| R3-19-4 | BH M4, EC3-4 | An inline quoted span can eat the sentence's own `?`; `_escalated` misses `TypeError`/`KeyError` from a bad log line. | Remove only the quoted span; keep a trailing `?` outside it. Catch `TypeError`, `KeyError`, `ValueError`, `OSError`; log and treat as no Escalation. Test both. |
| R3-19-5 | VG medium | `cut_for_turn` (the `report_stop_request.py:47` guard) is unverified; reverting it leaves 9 green. | Test it: a >20000 message keeps the tail through `from_hook_input`. |
| R3-19-6 | VG medium | The corrupt-log test raises `ValueError`; the real reader raises `KeyError`; dropping `KeyError` stays green. | Test `KeyError` and a non-object line. |
| R3-19-7 | VG lows | The eighth-block `rows` branch and the quote branch are unpinned. | Assert one `_rows` call on both eighth-block paths; make the quote test's last paragraph the quoted question. |

EC3-5 (an unterminated `~~~` at the cut) is a low: keep the plain-fence test and record the cut-in-fence
limit in the rule's docstring; do not add a cut-repair mechanism now.

After: gates, mutants for R3-19-1..4; commit; verifier re-run; then the UAT.
