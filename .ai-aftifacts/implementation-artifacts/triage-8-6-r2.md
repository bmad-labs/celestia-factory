# Triage — Story 8.6, round 2

Head: `d0b14ef`. The verifier passed and the gap lens killed 9 of 9 mutants for R1–R7. Three things remain:
one contradiction the fix created, one over-broad guard, and two proofs that a case can pass without a view.

## Fix now, product

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| S1 | medium | `transports/cli/iterm_view.py:60-62` | R3 moved the `Labs` placeholder before the attached check, so `ALREADY_ATTACHED` — "nothing new was opened" — can now add a tmux window. That contradicts criterion 3 and the sentence the User reads | Write the placeholder only on the path that opens a window. An attached view is left untouched, and the sentence becomes true again. Invert the R3 test |
| S2 | medium | `transports/cli/iterm_view.py:86` | The blanket `except Exception` around the open call hides a programming fault as if it were an iTerm2 refusal, so a bug would read as "iTerm2 did not answer" forever | Catch the faults the call can raise (`OSError`, `subprocess.TimeoutExpired`, `FactoryError`), and let a programming error surface in tests |
| S3 | low | `api/impl/macos_iterm_api.py:61` | `" 2"`, `"2.0"` and a float `2` still read as absent, so a working pair gets the advice | Strip and parse as a number; a non-numeric value stays absent |
| S4 | low | `api/impl/macos_iterm_api.py` read guards | The `OSError` half of both read guards is unpinned, so an old-iTerm2 advice can degrade to the wrong step | One test each: `OSError` from `defaults` and from `plutil` |
| S5 | low | `rules/tmux_tabs.py` | The pair-before-version order is unpinned; reordering the rule keeps the suite green | One test: an old iTerm2 whose pair is off answers `NO_SETTING` |

## Fix now, cases — the verifier owns these

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| T1 | medium | `TC-8.6-03` | The Given runs `open -a iTerm`, which leaves a plain window, so `windows-before` reads `2` and the case cannot pass on a correct product | Drop the `open -a iTerm` from that Given |
| T2 | medium | `TC-8.6-02`, `TC-8.6-04` | Both prove "the view opened" with `count windows >= 1`, which the case's own `open -a iTerm` already satisfies; neither re-reads `list-clients` | After the open, require one control-mode client on the `factory` session |

## Accepted

| Finding | Reason |
| --- | --- |
| Criterion 1's pixel proof lives only in the UAT | It is a screen fact; no unit test can hold it. The screenshot plus `count tabs of window 1` is the criterion's own shape |
| `view_attached` answers `False` for a few seconds while a client attaches | A retry window, not a defect; the command's fallback prints the attach command it would need |
| The 120 s read and the UTF-8 decode of `plistlib` output are disclosed, not fixed | Both are bounded by the API's existing timeouts and the plist format's declared encoding; a failure answers no settings |

## Round rule

S1 decides the Story: it makes the "nothing new was opened" sentence false. After this batch: gates, the
mutants, the verifier's case edits, and the leader's own diff read. No third lens round for a batch this small
that changes no contract.
