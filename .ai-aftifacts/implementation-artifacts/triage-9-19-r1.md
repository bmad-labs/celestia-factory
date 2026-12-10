# Story 9.19 round 1: leader triage

Base for the fix: `ee46e3b5` (code `4bc27640`). Reports:
`review-blind-hunter-r1-s9-19.md`, `review-edge-cases-r1-s9-19.md`,
`review-verification-gap-r1-s9-19.md`, `report-verify-9-19.md`.

Fix every row except the accepted/deferred ones. Test first.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R1-19-1 | BH F1, EC F1 | The 2000-char cut drops `celestia turn done` and the command list when five legal 200-char summaries fill the rows (`turn_outcome.py:84-90`). | Compose the closing clause first (headline, commands, `celestia turn done`), then add row lines until the budget ends; cut each summary or drop rows and raise "and N more". The limit test must assert `celestia turn done` is present, not only the length. |
| R1-19-2 | VG high | The AC 1 fixture sets `last_stop_at=02:39:00`, before the DM's real 02:40:48 `agent.run.set` claim, so the replay had an outcome and the rule would allow. | Include the real claim record and set the stop after it (a synthetic boundary is fine; say so in a comment) so the 02:41:02 turn has no outcome since the stop. Assert the block; add the mutant that drops the comparison and goes red. |
| R1-19-3 | BH F2 | `message[:20000]` keeps the head and drops the last paragraph, so a long message ending in a question bypasses AC 2. | Keep the **last** 20000 characters (or the last paragraph beside the cut text). Test a 26000-char message ending in a question still blocks. |
| R1-19-4 | BH F3, EC F9 | The question reason orders `celestia escalation open` for PO, Dev, Architect and Validator, who get `CF201`. | Build the question reason per Role: name `celestia escalation open` only when the Role has `agent.escalation.open`; otherwise "ask the Agent that owns the answer". Test the PO and the DM. |
| R1-19-5 | BH F4 | Every Stop reads eleven log families and the projection, even on the allow path where none is used. | Read the escalation log only when the message asks a question; build the rows only when the turn will block. Test that the allow path does not call the reader (a spy). |
| R1-19-6 | BH F5 | AC 4's mechanism is untested: the named test sets `last_outcome_at` by hand and never exercises `agent.turn.done`. | One socket-level test: call `agent.turn.done`, then `hook.turn-check`, and assert the stop is allowed with the marked outcome. |
| R1-19-7 | EC F2, BH F6 | Registry times are second-truncated; a same-second outcome blocks a compliant turn and a just-before-stop Escalation lets a pane question pass. | Store `last_stop_at`/`last_outcome_at` with milliseconds (the record time already does); test the same-second pair and the pre-stop Escalation. |
| R1-19-8 | EC F3, BH F8 | A trailing `---`, footnote definition or table after the question hides it from `asks_the_user`. | Drop trailing blocks with no prose (rules, footnote defs, tables) before taking the last paragraph; add the table test. |
| R1-19-9 | VG | The `on_outcome` callback wiring in `runner_app.py` is uncaught: deleting it leaves all runner tests green. | Add a test that the composed runner passes `sessions_controller.note_outcome` to the RPC server. |
| R1-19-10 | VG | The outcome set test checks only four methods; other expected methods and the absent reads are unprotected. | Assert the full expected set and the excluded reads/self-notes. |
| R1-19-11 | VG | The nine question phrases are not all pinned. | Table-test all nine, casefolded. |
| R1-19-12 | VG | The unsettled counter is not asserted. | Assert `blocks: 8` and the one record. |
| R1-19-13 | VG | The ownership filter in the unsettled path is not tested. | Two owned rows and one foreign row; only the owned move. |
| R1-19-14 | BH F7, EC F6 | A `/clear` keeps the old outcome marker, and a process restart at `turn_blocks=7` lets the next Stop write unsettled with no block. | Reset the turn state on a new/resumed `SessionStart` as the spec says, as well as on `/clear`; test both. |
| R1-19-15 | BH F11 | The Role-skill paragraph omits `push`, `holdout result`, `review verdict`, `wiki` and `issue open`. | List every outcome class; the skill test asserts the full list. |
| R1-19-16 | BH F12 | The check reads the registry twice; a save can land between the entry and the rows. | Pass the first session list into the projection. |
| R1-19-17 | BH F14, EC F8 | No hook-app test proves a non-Dev Stop reaches `hook.turn-check` with the four fields while the runner is up. | Add one. |
| R1-19-18 | EC F5 | An unparseable `last_stop_at` is silent. | Log one warning and keep the `started_at` fallback. |
| R1-19-19 | BH F10 | On a turn-check fault, the Dev's `hook.stop` read is skipped (the old hook read it every stop). | Decide the order and pin it in a test. The build result is read at the next allowed stop; if the spec's fail-open order is kept, test that a fault allows and does not throw, and say the Dev read waits. Prefer keeping the spec's fail-open order. |

## Accepted / deferred

- **BH F9** (duplicated `_background_count`/`_moment` helpers): low, and the two request models mirror two API schemas. Add a deferred entry with the blocker "a shared rule must read the same API schema"; do not refactor before the close.
- **BH F13** (an `unsettled` append lost after the state reset): the plan accepts a stop that is allowed with a logged failure; the ledger row is best-effort at the eighth block. Defer with the blocker "a retry marker is a design change"; record it.
- **EC F4** (an Escalation for another Story allows a pane question): the spec's rule is agent + time; changing it needs a spec change. Defer.
- **EC F7** (a Stop timeout consumes a block): the hook fails open by design; an ack would need a new hook answer. Defer.

## After the fix

- Four gates, renders/checks, mutants for R1-19-1, R1-19-3, R1-19-7, R1-19-8; all red.
- Commit on the branch; the same verifier re-runs; a new three-lens round follows because product code changed.
