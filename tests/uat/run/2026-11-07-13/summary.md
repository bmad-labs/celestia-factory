# UAT run 2026-11-07-13 — Story 7.3, TC-7.3-01 … TC-7.3-02

First run for Story 7.3. Branch `feat/7-3-daily-report`, uncommitted. VM `factory-lab`, headless boot
(`tart-box start`). Host tree synced with the `AGENTS.md` §15 `rsync` command before the run. Guest paths
are `/Users/admin/celestia-factory/...`. Case scripts were generated from the case files with
`build-case.py`, so every bash block ran verbatim and every verify command came from the case prose.
Guest local time is UTC; every day value in this run is `2026-11-07`.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.3-01 | PASS | 15 of 15 verify lines match. One `daily-review` item keyed `runner:daily-review:2026-11-07`, `ref wiki`, summary names the day and `reports/2026-11-07.md`, one bell line, and two later loops add neither. |
| TC-7.3-02 | PASS (17 of 17 mechanical); prose leg BLOCKED | The lesson is refused `CF101` "has no evidence" with no page on disk; the report answers `ok` and lands with `index.md`, `log.md` and the page; the four absence counts do not move. The report's analysis prose needs a live Operations Director turn, which the case's own Harness gate marks BLOCKED. |

32 verify lines, 32 PASS, 0 FAIL. No new product defect and no case defect.

## Harness gate

- Control: YES. The cases drove the real `runner_app.py` and its real `loop` timer, the real `celestia`
  CLI through the runner socket, and the shared Story 3.7 harness on the VM. `cua-vm` was not needed:
  every assertion reads a record, a file or the CLI answer. The VM booted headless, so the run used
  `tart-box start`, not `tart-box gui`.
- Observation: YES. Verdicts read the Operations Director's `inbox.jsonl`, the doorbell
  `operations-director.bell`, `wiki/index.md`, `wiki/log.md`, `wiki/reports/<date>.md`,
  `escalations.jsonl`, `channels/`, the stand-in `gh` call log and the CLI answers. The product's own
  report was not the observation.
- Real GitHub: NO. `evidence/gh-calls.jsonl` holds 5 stand-in calls for `acme/uat37` only, all reads.
  The guest credentials for `bmad-labs/celestia-factory-test` were not used.

## Values the cases assert

| Fact | Observed |
| --- | --- |
| `daily-review` item count after the restart, before the loop | `0` (`tc-7301-harness-2.txt`, `tc-7301-od-session.txt`) |
| One item after the first loop | `items 1` (`evidence/tc-7301-facts.txt`) |
| Item key | `runner:daily-review:2026-11-07`, `key-ok True` |
| Address and ref | `to operations-director`, `ref wiki`, `to-ok True`, `ref-ok True` |
| Summary | `Daily review for 2026-11-07: write reports/2026-11-07.md from the day's records.`, `summary-ok True` |
| Bell after the first loop | 1 line: `[factory-wake id=w-1] New work is waiting. Run \`celestia inbox\`. Do not reply to this message.` |
| Two more loops | `items 1`, `same True`, `bell-before 1`, `bell-after 1`, `bell-still True` (`evidence/tc-7301-facts-2.txt`) |
| Lesson write | `{"status": "invalid", "code": "CF101", "message": "text: the lesson \"Daily review lesson\" has no evidence; link a Decision Record id, an issue the User filed, or a merged PR that passed all checks"}` |
| Refused page on disk | absent (`test ! -e ...` answers `0`); `evidence/7302-after-1/` holds no `factory-wiki/` at all |
| Report write | `{"status": "ok", "code": "CF000", "message": "Done", "data": {"path": "wiki/reports/2026-11-07.md"}}` |
| Page | 42 lines, `page True`, `parts-ok True` (SM-1, SM-10, both "what" sections, cost per merged PR by Role, all 8 waste items) |
| `index.md` | `- [reports/2026-11-07.md](reports/2026-11-07.md)`, `index-ok True` |
| `log.md` | one line: `- 2026-11-07T14:10:01Z 2026-11-07: daily report`, `log-ok True`, `log-lines 1` |
| Write journal | `wiki/reports/2026-11-07.md`, `wiki/log.md`, `wiki/index.md` appended (`evidence/7302-after-2/registry/write-journal.txt`) |
| Counts before the write | `{"escalations": 0, "messages": 0, "channel-posts": 0, "github-writes": 0, "daily-review-items": 1, "github-calls": 5}` |
| Counts after the write | same four zero counts; `quiet-escalations`, `quiet-messages`, `quiet-channel-posts`, `quiet-github-writes` all `True` |
| Controls | `quiet-controls True`: the same readers saw 1 `daily-review` item and 5 `gh` calls |
| Independent recount from the snapshot | `7302-after-2`: 1 inbox item, 1 `daily-review`, 0 `message`, no `escalations.jsonl`, 0 `channel.message`, 5 `gh` calls, 0 GitHub write argv |

No Escalation opened, no `message` item sent, no Channel post, no GitHub write. AC 4 holds on this
evidence.

## Verify lines

### TC-7.3-01

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 66 | `grep -c '"item":"daily-review"' "$FACTORY/agents/operations-director/inbox.jsonl"` | `0` | `0` | PASS |
| 67 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7301-od-session.txt"` | `1` | `1` | PASS |
| 68 | `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7301-harness-2.txt"` | `3` | `3` | PASS |
| 104 | `grep -c '^items 1$' "$RUN_DIR/evidence/tc-7301-facts.txt"` | `1` | `1` | PASS |
| 105 | `grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` | `1` | `1` | PASS |
| 105 | `grep -c "^key runner:daily-review:$(date +%F)$" "$RUN_DIR/evidence/tc-7301-facts.txt"` | `1` | `1` | PASS |
| 106 | `grep -c '^to-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` | `1` | `1` | PASS |
| 106 | `grep -c '^ref-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` | `1` | `1` | PASS |
| 107 | `grep -c '^summary-ok True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` | `1` | `1` | PASS |
| 108 | `grep -c '^wake-rung True$' "$RUN_DIR/evidence/tc-7301-facts.txt"` | `1` | `1` | PASS |
| 140 | `grep -c '^items 1$' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` | `1` | `1` | PASS |
| 141 | `grep -c '^same True$' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` | `1` | `1` | PASS |
| 142 | `grep -c '^bell-before [1-9]' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` | `1` | `1` | PASS |
| 143 | `grep -c '^bell-still True$' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` | `1` | `1` | PASS |
| 143 | `grep -c '^bell-after [1-9]' "$RUN_DIR/evidence/tc-7301-facts-2.txt"` | `1` | `1` | PASS |

### TC-7.3-02

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 198 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7302-od-session.txt"` | `1` | `1` | PASS |
| 199 | `grep -c '"code": "CF101"' "$RUN_DIR/evidence/tc-7302-refused-out.json"` | `1` | `1` | PASS |
| 200 | `grep -c 'has no evidence' "$RUN_DIR/evidence/tc-7302-refused-out.json"` | `1` | `1` | PASS |
| 201 | `test ! -e "$FACTORY/wiki/reports/$(cat "$RUN_DIR/evidence/tc-7302-day.txt")-lesson.md"; echo $?` | `0` | `0` | PASS |
| 286 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7302-report-out.json"` | `1` | `1` | PASS |
| 286 | `grep -c "\"path\": \"wiki/reports/$(cat "$RUN_DIR/evidence/tc-7302-day.txt").md\"" "$RUN_DIR/evidence/tc-7302-report-out.json"` | `1` | `1` | PASS |
| 287 | `grep -c '^page True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 287 | `grep -c '^parts-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 288 | `grep -c '^index-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 289 | `grep -c '^log-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 289 | `grep -c '^log-lines 1$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 290 | `grep -c '^quiet-escalations True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 291 | `grep -c '^quiet-messages True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 292 | `grep -c '^quiet-channel-posts True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 293 | `grep -c '^quiet-github-writes True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 294 | `grep -c '^quiet-controls True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` | `1` | `1` | PASS |
| 294 | `test -s "$RUN_DIR/evidence/tc-7302-quiet-before.json"; echo $?` | `0` | `0` | PASS |

Case line 295 (the report's prose is the Operations Director's own turn) has no command. It is
BLOCKED, as the case's own Harness gate states: no harness runs a live model turn.

## Defects

None opened by this run. Both cases match their prose on every runnable line.

Notes, not defects:

- `evidence/runner.log` holds the last case only, because each `start-harness.sh` truncates it. Its
  warnings are `tmux list-windows failed` for the harness session, which has no tmux pane by design, and
  `blueprint_drift_report` on a product repo with no plan. No assertion reads them.
- The `daily-review` wake lands on the bell rung and stays there: the session has no messaging socket,
  and the later ticks do not re-wake a wake that already landed. Bell stays at one line.
- TC-7.3-01's Given drops the harness's own first item by hand so the case can observe the first loop
  of the day. The restart then writes it under the same derived key, as the case intends.

## Evidence

`tests/uat/run/2026-11-07-13/`

| Path | Holds |
| --- | --- |
| `case-7301.sh`, `case-7301.log`, `case-7302.sh`, `case-7302.log` | Generated case scripts and full output, one verify block per assertion |
| `build-case.py`, `run-case.sh` | The builder and the guest runner used for this run |
| `evidence/tc-7301-*` | Harness answers, OD session, inbox copy, bell copy, facts and facts-2 |
| `evidence/7301-after-1..3/` | Inbox, doorbell, `gh` calls, sessions and write journal after the restart, the first loop and the two later loops |
| `evidence/tc-7302-*` | `CF101` request and answer, report request and answer, day, `index.md`, `log.md`, the page, the facts and the before counts |
| `evidence/7302-after-1..2/` | Factory Wiki (absent, then `index.md`, `log.md`, `reports/2026-11-07.md`), OD inbox, doorbell, `gh` calls, write journal |
| `evidence/gh-calls.jsonl` | Stand-in `gh` calls only (`acme/uat37`), 5 reads |
| `evidence/runner.log` | Runner log of the last case |

## VM and guest

- `tart-box start` before the run, `tart-box stop` after the second case; `tart-box status` reads
  `tart-box: factory-lab is off`, and `tart list` reads `stopped`.
- Guest restored: `/tmp/cfuat-37` absent, `tmux -L celestia` server gone, no runner process, the leftover
  `sleep 3600` of TC-7.3-02's Operations Director shell killed, guest copy of the run folder and
  `/tmp/case-730*.log` deleted.
- No config value was lowered, no profile changed, no guest credential used. Nothing to put back.
- Host: only this untracked run folder is new. No source edit, no commit, no push, no GitHub object.
