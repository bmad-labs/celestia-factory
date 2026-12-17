# UAT run 2026-12-17-04 — Story 1.21 (`celestia login --clipboard`)

Runner: uat-r1-1-21. Host: macOS. VM: `factory-lab`, headless. Product build `fa2473fb`, spec `b1c1d820`, verified tree commit `79f9d1b7`. Gate path in guest: `/Users/admin/celestia-factory`.

| Case | Verdict | Note |
| --- | --- | --- |
| TC-1.21-01 | PASS | All assertions printed their expected markers; exit 0; exact two-line stdout; URL opened once and redacted; baseline ignored; trimmed code sent once; login cleared; secrets absent; zero unredacted authorize query strings in evidence. |
| TC-1.21-02 | FAIL (case defect, not product) | Part A and Part B product observations hold, but the Part A assertion at line 76 reads `$CFUAT19_STATE/pbpaste/calls`, while the case's own stand-in writes `$CFUAT19_STATE/pbpaste.calls` (line 181). The command failed with `cat: .../state/pbpaste/calls: No such file or directory`, so `repeated-poll-ok` did not print. The previous wait `test "$(cat "$CFUAT19_STATE/pbpaste/count")" -ge 4` met after 2s (attempt 3) and `tc-1.21-02-waiting.out` has 2 lines. |
| TC-1.21-03 | NOT RUN | Stopped after the TC-1.21-02 case defect, per run rule. |
| TC-1.21-04 | BLOCKED for the User | Not run (real browser/account/clipboard). |

Run folder copied to host before VM stop. Evidence redacted with the case `sed`; a grep for real authorize query strings in the run folder found none in evidence or logs.

TC-1.21-02 cleanup removed its scratch root `$RUN_DIR/cfuat-21`; evidence remains here. Case 01 and 02 scratch roots, runners and tmux server are cleaned. The pre-existing demo runner under `~/.celestia/bmad-labs-celestia-factory-test` was not touched.
