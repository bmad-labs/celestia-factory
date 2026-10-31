# UAT run 2026-10-31-01 — Story 1.12

**Cases**: TC-1.12-01 .. TC-1.12-06
**Environment**: scratch home `/tmp/cfuat-01/home` (symlinked from `home/`), the Factory's private tmux server
`-L celestia`, a real runner process, the real `celestia` CLI and `celestia-hook` scripts.
**Not used**: GitHub, keychain, product repo, Claude Code turns.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.12-01 `celestia inbox` returns and acks | PASS | `evidence/tc-01.json`, `tc-01.err`, inbox log |
| TC-1.12-02 `SessionStart` saves the socket, answers the watch | PASS | `evidence/tc-02.json`, registry |
| TC-1.12-02b a wrong marker ends the session | PASS | `evidence/tc-02b.json` |
| TC-1.12-03 `FileChanged` rings the doorbell | PASS | `evidence/tc-03.out`, `tc-03.err`, `tc-03.exit` |
| TC-1.12-03b a non-doorbell bell line stays silent | PASS | `evidence/tc-03b.*` |
| TC-1.12-04 `CwdChanged` re-registers the watch | PASS | `evidence/tc-04.json` |
| TC-1.12-04b an unknown session gets no watch | PASS | `evidence/tc-04b.out` |
| TC-1.12-05 live wake of a real Agent | BLOCKED | needs the User's App/board/blueprint and an inbox writer (Story 1.14) |
| TC-1.12-06 paused Factory wakes only for a notice | BLOCKED | same |

## Findings

1. **The pane had no run environment.** `harness.env` exists on disk, but the Agent pane's shell did not
   export `RUN_DIR`, so the first TC-1.12-01 attempt failed before the product ran. The setup now exports
   the run variables into the pane. This is a harness defect, not a product defect.
2. **TC-1.12-02 wrote its input to the wrong folder.** The heredoc wrote `$RUN_DIR/tc-02-input.json` while
   the script read `$RUN_DIR/evidence/tc-02-input.json`. The case was corrected and re-run; the product
   passed.
3. **The CLI shim is not part of the runner's own shims.** `home/bin` gains `celestia-hook`, but not
   `celestia`; the installer writes that one. The run created the same wrapper the installer writes. Worth
   checking in TC-1.2 (install).
4. **A live wake cannot be triggered until an inbox writer is exposed.** `PostInboxItemUseCase` has no
   caller outside the tests. That is the approved scope of Story 1.12, and it is why TC-1.12-05 and 06 are
   blocked, not skipped.
