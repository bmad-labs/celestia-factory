# Triage — Story 9.12, round 2

Base `67de6ed`; reviewed head `16fcaec`.
Sources: `report-verify-9-12-r2.md`, `review-blind-hunter-r2-s9-12.md`,
`review-edge-cases-hunter-r2-s9-12.md`, `review-verification-gap-finder-r2-s9-12.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| S1 | blind F1 | high | `quality_contract.py:296-301`: a `min`/`max`/`no-new` failure may carry no tail, so the preset checks post `40 < 80` and `CF304`/the DM carry no output line. | Attach the command's output tail to every rule's failure when output exists. Test a coverage check with output. |
| S2 | blind F2 | high | `agent.inbox` drops `detail` (`inbox_presenter.py:35`), so the DM cannot read the tail the item promises; `summary` cuts at 200. | Present `detail` in the answer; test that a DM item with detail returns it. |
| S3 | verifier F1 | medium | The total `CF304` is uncapped (6 failing checks → 6,251 chars); removing the DM slice leaves a test green. | Cap the whole refusal at the named limit; test six failing checks and pin the DM slice. |
| S4 | edge E1 | medium | Planned package names compare byte-for-byte (`PyYAML`/`pyyaml`, `zope.interface`/`zope-interface`). | Normalize case and `_`/`-` before the compare. Test both forms. |
| S5 | edge E2 | medium | The HTML strip runs before `unescape`, so `&lt;script&gt;` becomes live; the regex eats `<nil>` and `Vec<String>`. | Unescape, then strip only real tags; keep non-tag angle-bracket text. Tests. |
| S6 | edge E3a | medium | A superseded failed check run still blocks a green retry; nothing reads `CheckRun.id`. | Use the newest attempt per check name (highest id). Test an old failure plus a new success. |
| S7 | edge E4 | medium | The tail caps after joining, so stderr can push stdout's real error out. | Cap stdout and stderr separately, stdout first. Test 10 stderr lines plus one stdout error. |
| S8 | verifier F3, F2 | medium | The case fix is now committed (`02bd2da`); the record's "drivable" wording is corrected. The DM slice is unpinned. | Record updated; add the slice test (S3). |
| S9 | gap | low | `NO_SCENARIO` is asserted against its own constant. | Assert the literal sentence. |
| S10 | verifier F5 | low | The catalog still allows `staging` + `criterion`. | Record with the design owner; the rule refuses it. |
| S11 | edge F3 | medium | A covered Story passes on a criterion record (the 5.6 gap). | Accepted; recorded with the 5.6 owner. |

## Process

Third review round follows with Blind and Edge (the lenses that found the highs) plus the verifier.
