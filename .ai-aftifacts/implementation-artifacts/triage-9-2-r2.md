# Triage — Story 9.2, round 2

Base `003bdec`; reviewed head `1fbab22` (round-1 fix `216c66d`).
Sources: `report-verify-9-2-r2.md`, `review-blind-hunter-r2-s9-2.md`,
`review-edge-cases-hunter-r2-s9-2.md`, `review-verification-gap-finder-r2-s9-2.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| R1 | edge F1 | high | `agent_command.py:105-106`: one `select` poll before the writer is scheduled answers "not ready", the drain returns `""`, and a no-flag call runs with `{}`; measured 1 of 5 runs on a 20 KiB object. | Drain with a bounded grace period: wait up to `STDIN_FIRST_BYTE_WAIT` for the first byte, then read while ready; after data, stop on EOF or `STDIN_QUIET_WAIT` of silence; total bounded by `STDIN_TOTAL_WAIT`. Never call a blocking read on a non-regular stream. Test a writer that sleeps 50 ms before writing. |
| R2 | edge F2 | medium | The loop truncates any object above the pipe buffer (~64 KiB); 0 of 5 parsed at 1 MiB. | Same loop reads chunks until EOF or quiet, so a multi-chunk object parses. Test a 100 KiB object. |
| R3 | gap, edge, verifier | medium | The 1 MiB cap has no test; removing it stays green; over-cap input currently reports "not JSON" after truncation. | Refuse over-cap input with a clear `InputError` ("larger than the stdin limit"), not truncation. Tests at the cap, just below, and just above. |
| R4 | blind H1, gap, edge F5 | high | `config.py:109` `return self.names[fixed_id]` returns the whole `{name, pronouns}` mapping; measured `display_name("po")` is a dict and the tmux name becomes `"{'name': 'Sumeru'} 1 Dev Agent"`. `execute_request_usecase.py:1608` stops reserving Term Set names; `set_hold_usecase.py:68,84` cannot resolve a display name. | One normalization in the domain: a `name_of(value)` helper for both forms, and a `TermSet.display_names` mapping of id to name string. Every reader uses it: `config.py`, `display_names.py`, the name reservation, the hold resolver. A malformed entry (no string `name`) is refused at load as `CF608`, not a crash. Tests for each reader. |
| R5 | gap | medium | The flags-path test counts `TextIOWrapper.read`, but the code now reads with `os.read`, so a read-then-discard passes. | Assert the pipe still holds its object after a flags call (read the test end and compare), or count every read path. |
| R6 | edge | low | `_name_of` raises `KeyError`/`TypeError` on a malformed mapping; `_lab_names` assumes a string; a missing `lab` key is unguarded. | Fold into R4's load validation and guards; no crash on any accepted config, `CF608` on a refused one. |
| R7 | edge, gap | low | UTF-8 is forced over the stream's encoding; a directory fd and a fd ≥ `FD_SETSIZE` are swallowed as `{}`; an oversized body is mislabelled as invalid JSON. | Decode with the stream's encoding, defaulting to UTF-8; treat an unreadable descriptor as no input; the over-cap message is R3's. Record the `FD_SETSIZE` limit as accepted, or use `select.poll` if it is small. |
| R8 | blind | medium | The design's `--clear-draft` has no CLI, request or use case (`cli_app.py:131-139`). | Not this Story: the design clause is the contract, Story 9.9 builds the command. Record as deferred with that owner. |
| R9 | blind, gap | medium | The Story record cites the removed `_input_ready`, denies the design edits on the branch, and its UAT/`TC-2.1-03` statement is imprecise. | Update the record: the real helper names, commits `6445dd5`/`860d444`, the CAP-2 case state, and the no-UAT reason. |
| R10 | blind | medium | No UAT; `TC-2.1-03` is `NOT RUN`. | Accepted: the decision is no UAT for a unit-proved rule, and the case is updated and awaits the next run. Record both. |

## Not fixed in this round

- R8 waits for Story 9.9.
- The `FD_SETSIZE` boundary (R7) may stay accepted with a measured note.
