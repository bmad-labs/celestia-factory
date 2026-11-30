# Triage — Story 8.6, round 1

Head: `cde9232` on `feat/8-6-one-window-two-tabs`, base `ad65b78`.
Sources: `report-verify-8-6.md`, `review-blind-hunter-8-6-r1.md`, `review-edge-cases-8-6-r1.md`,
`review-verification-gap-8-6-r1.md`.

The verifier passed the gates, the AC map and four mutants. The lenses then found two ways the command can
still fail or stay silent, and one gap the verifier's fakes hide.

## Fix now

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| R1 | high | `api/impl/macos_iterm_api.py:86-88` and `:108` | `plistlib` raises `InvalidFileException` for a bad file, but a truncated or malformed XML answer raises `xml.parsers.expat.ExpatError` (and a bad value `ValueError`) — neither is caught, so `tmux_settings` raises, the view never opens and the CLI answers `CF999` exit 1. That breaks both "still opens" and "never fails" | Make the read total: one guard around the whole parse that answers "no settings" for every parse fault, as it already does for a missing domain or a timeout. Add a regression test per fault class (`ExpatError`, `ValueError`, `InvalidFileException`) and one that raises from `tmux_settings` itself to prove `open_view` still opens |
| R2 | high | `transports/cli/iterm_view.py:53-56` | The attached check returns before `iterm.tmux_settings()` is read, so a User whose pair is off sees only `ALREADY_ATTACHED` and never the setting path — and the test asserts `settings_reads == 0`, so the silence ships green | Read the settings on every path and append the advice when the state is not `READY`. Keep `ALREADY_ATTACHED` as the first sentence. Change the test's expectation from "no read" to "the advice is present" |
| R3 | medium | `iterm_view.py:53-54` | The same early return also skips `tmux.open_placeholder(LABS_TAB, …)`, so a view attached by hand — the very fallback the CLI prints — has one tab forever | Write the placeholder before the attached check, as the open path does |
| R4 | medium | `api/impl/macos_iterm_api.py:61` | The pair read treats the string `"2"` as absent, so a working pair (`defaults write … -string 2`) gets the "not set" advice | Accept both `2` and `"2"`; a non-numeric value stays "not set". One test per spelling |
| R5 | medium | `iterm_view.py:53-54` | `view_attached()` is trusted, so a stale control-mode client makes the command answer `ALREADY_ATTACHED` while the User has no window. `TmuxCliApi.view_attached()` has no test at all | Treat a client list that holds no live control-mode client as not attached, and add the missing `view_attached` tests (one attached, one empty, one non-control client) |
| R6 | medium | `iterm_view.py`, the advice text | The advice ends with `Then run: tmux -L celestia -CC attach -d -t factory`, and that command detaches the view the CLI has just opened — a User who follows it loses the window | Do not print the attach command after a successful open. Say to quit and reopen iTerm2, then run `celestia open` again |
| R7 | medium | `transports/cli/test_iterm_view.py:194` | No test covers an old iTerm2 whose window fails to open, so whether the failure reason survives the advice is unpinned (the mutation keeps the suite green) | One test: `NO_SETTING` state and a reason, assert the reason is in the sentence |
| R8 | low | the three sentences | `TABS_UNSUPPORTED` tells the User to update to 3.7 while the floor the rule enforces is 3.6 | Say 3.6 |

## Accepted, with the reason

| Finding | Reason |
| --- | --- |
| No structural test forbids `subprocess` in `shared/transports/`; the verifier's mutant was caught only by a counter | Pre-existing gap in the layer guard, not this Story's contract. The domain import test does catch the `shared/domain/` half. Recorded for the epic-close sweep |
| The UAT cases prove "the view opened" with an absolute window count that `open -a iTerm` already satisfies | The verifier already corrected the two case defects it found; the remaining check is the screenshot plus `count tabs of window 1`, which is the criterion's own shape. Tightening the count is a case edit, not a product fix |
| `aligned` docstring says unknown is not the same as off, while the rule folds them | The rule's table is the contract and the behaviour is right for the User; the docstring follows in R8's batch if it is cheap |

## Round rule

R1 and R2 decide the Story: with R1 a corrupt plist turns a view command into `CF999`, and with R2 the User
whose setting is wrong never learns it. After the fix: gates, the mutants, then a second round with the
Verification Gap Finder and the Edge Cases lens (product code changed in two files).
