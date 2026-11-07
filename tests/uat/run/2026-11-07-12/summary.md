# UAT run 2026-11-07-12 — Story 7.2, TC-7.2-02 … TC-7.2-04

Second run for Story 7.2. Branch `feat/7-2-librarian-wiki`, uncommitted. VM `factory-lab`, headless boot
(`tart-box start`). Host tree synced with the `AGENTS.md` §15 `rsync` command before the run. Guest paths
are `/Users/admin/celestia-factory/...`. Case scripts were generated from the case files with
`build-case.py`, so every bash block ran verbatim and every verify command came from the case prose.

Purpose: re-run the three cases that run `2026-11-07-11` did not pass, after the case fixes and the
product fix. Old failures were: `-02` counted `proposal_id` in the decline help; `-03` expected the
decline close to keep the call's request id; `-04` block 4 edited `wiki/index.md` without a journal line.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.2-02 | PASS | 25 of 25 verify lines match. Both other Roles refused `CF201`, no page, log line or index landed, and the Librarian's write and the decline help are served. |
| TC-7.2-03 | PASS | 23 of 23 verify lines match. One `declined` close under `operations-director:wiki-close:<proposal>`, the proposer reads the reason, the same-reason retry answers the first record, another reason is `CF104`, a fold is `CF101` with no write. |
| TC-7.2-04 | PASS | 19 of 19 verify lines match. One Factory notice, one Lab notice, both keys match their `sha256` values, the cap holds at ten, and the second loop writes nothing. |

67 verify lines, 67 PASS, 0 FAIL. No new product defect and no new case defect.

## Harness gate

- Control: YES. The cases drove the real `runner_app.py`, the real `celestia` CLI and the shared Story 3.7
  harness on the VM. `cua-vm` was not needed: every assertion reads a record, a file or the CLI answer.
  The VM booted headless, so the run used `tart-box start`, not `tart-box gui`.
- Observation: YES. Verdicts read `wiki/`, `labs/lab-1/wiki/`, `wiki-proposals/index.jsonl`,
  `agents/*/inbox.jsonl`, `registry/wiki-lint.json`, the CLI answers and `runner.log`. The product's own
  report was not the observation.
- Real GitHub: NO. `evidence/gh-calls.jsonl` holds 17 stand-in calls for `acme/uat37` only.
  The guest credentials for `bmad-labs/celestia-factory-test` were not used.

## Values the cases assert

| Fact | Observed |
| --- | --- |
| Delivery Manager Factory write | `{"status": "refused", "code": "CF201", "message": "The Factory Wiki is the Librarian's; send a Wiki Proposal with `celestia wiki propose`"}` |
| Dev Agent Factory write | `{"status": "refused", "code": "CF201", "message": "The Factory Wiki is the Librarian's; send a Wiki Proposal with `celestia wiki propose`"}` |
| Dev Agent decline | `{"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}` |
| Paths after both refusals | `wiki/notes.md=1`, `wiki/log.md=1`, `wiki/index.md=1` (1 = absent) |
| Librarian write | `{"status": "ok", "code": "CF000", "data": {"path": "wiki/notes.md"}}` |
| Factory page | `# Notes` / `The Librarian wrote this.`; 1 log line `notes: first factory page`; index `- [notes.md](notes.md)` |
| Decline close | `request_id: operations-director:wiki-close:0199a6f0-0720-7000-8000-000000000720`, `result: declined`, reason kept |
| Same-reason retry | `ok`, same `record_id` `01a1b59c-8f1a-713f-adf3-426900cd515b`; still 1 close |
| Other-reason retry | `{"status": "invalid", "code": "CF104", "message": "reason: this proposal was declined with another reason; use a new request id"}` |
| Fold of declined proposal | `CF101`, `closed as declined`; `wiki/testing/refused.md`, `wiki/log.md`, `wiki/index.md` all absent |
| Factory notice | `ref wiki/gone.md`, key `runner:wiki-lint:2026-11-07:wiki:0799da20fdd5` |
| Lab notice | `ref labs/lab-1/wiki/testing/seed-user.md`, key `runner:wiki-lint:2026-11-07:labs/lab-1/wiki:5d0c2d45118d` |
| Lint day | `2026-11-07` |
| Second same-day loop | 1 Operations Director notice, unchanged |
| Cap leg | `capped 10`, `distinct 10`, `total 11` |

## Verify lines

Expected and observed both shown; every row is PASS.

### TC-7.2-02

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 89 | `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt"` | `1` | `1` | PASS |
| 89 | `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt"` | `1` | `1` | PASS |
| 90 | `grep -c 'registered delivery-manager delivery-manager' "$RUN_DIR/evidence/tc-7202-dm-session.txt"` | `1` | `1` | PASS |
| 90 | `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7202-dev-session.txt"` | `1` | `1` | PASS |
| 90 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7202-od-session.txt"` | `1` | `1` | PASS |
| 91 | `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7202-standins.txt")"; echo $?` | `0` | `0` | PASS |
| 108 | `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dm-write.json"` | `1` | `1` | PASS |
| 108 | `grep -c '"status": "refused"' "$RUN_DIR/evidence/tc-7202-dm-write.json"` | `1` | `1` | PASS |
| 109 | `grep -c 'Librarian' "$RUN_DIR/evidence/tc-7202-dm-write.json"` | `1` | `1` | PASS |
| 110 | `grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` | `1` | `1` | PASS |
| 110 | `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` | `1` | `1` | PASS |
| 110 | `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` | `1` | `1` | PASS |
| 129 | `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-write.json"` | `1` | `1` | PASS |
| 130 | `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-decline.json"` | `1` | `1` | PASS |
| 131 | `grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` | `1` | `1` | PASS |
| 131 | `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` | `1` | `1` | PASS |
| 131 | `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` | `1` | `1` | PASS |
| 154 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7202-od-write.json"` | `1` | `1` | PASS |
| 154 | `grep -c '"path": "wiki/notes.md"' "$RUN_DIR/evidence/tc-7202-od-write.json"` | `1` | `1` | PASS |
| 155 | `grep -c '^page # Notes$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` | `1` | `1` | PASS |
| 155 | `grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` | `1` | `1` | PASS |
| 155 | `grep -c '^listed True$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` | `1` | `1` | PASS |
| 156 | `grep -c '^celestia wiki decline — agent.wiki.decline$' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` | `1` | `1` | PASS |
| 156 | `python3 -c 'import sys; text = open(sys.argv[1]).read(); print(all(field in text for field in ("request_id", "proposal_id", "reason")))' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` | `True` | `True` | PASS |
| 156 | `grep -c 'CF201' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` | `1` | `1` | PASS |

### TC-7.2-03

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 105 | `grep -c 'socket_exit=0\\|deployed_exit=0\\|cursor_exit=0' "$RUN_DIR/evidence/tc-7203-harness-2.txt"` | `3` | `3` | PASS |
| 106 | `test -s "$FACTORY/wiki-proposals/team-speed.md"; echo $?` | `0` | `0` | PASS |
| 107 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7203-od-session.txt"` | `1` | `1` | PASS |
| 107 | `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7203-dev-session.txt"` | `1` | `1` | PASS |
| 108 | `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7203-standins.txt")"; echo $?` | `0` | `0` | PASS |
| 134 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline.json"` | `1` | `1` | PASS |
| 134 | `grep -c '"record_id"' "$RUN_DIR/evidence/tc-7203-decline.json"` | `1` | `1` | PASS |
| 135 | `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `1` | PASS |
| 135 | `grep -c '^result declined$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `1` | PASS |
| 135 | `grep -c '^reason The lesson links no Decision Record, issue or merged PR, so it stands on nothing$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `1` | PASS |
| 136 | `grep -c '^key True$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `1` | PASS |
| 178 | `grep -c '^closed 1$' "$RUN_DIR/evidence/tc-7203-read.txt"` | `1` | `1` | PASS |
| 178 | `grep -c '^proposer_reads_reason True$' "$RUN_DIR/evidence/tc-7203-read.txt"` | `1` | `1` | PASS |
| 179 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline-retry.json"` | `1` | `1` | PASS |
| 179 | `grep -c '^same True$' "$RUN_DIR/evidence/tc-7203-retry.txt"` | `1` | `1` | PASS |
| 180 | `grep -c '"code": "CF104"' "$RUN_DIR/evidence/tc-7203-decline-again.json"` | `1` | `1` | PASS |
| 180 | `grep -c 'another reason' "$RUN_DIR/evidence/tc-7203-decline-again.json"` | `1` | `1` | PASS |
| 181 | `grep -c '"code": "CF101"' "$RUN_DIR/evidence/tc-7203-fold.json"` | `1` | `1` | PASS |
| 181 | `grep -c 'closed as declined' "$RUN_DIR/evidence/tc-7203-fold.json"` | `1` | `1` | PASS |
| 182 | `grep -c '^wiki/testing/refused.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` | `1` | `1` | PASS |
| 182 | `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` | `1` | `1` | PASS |
| 182 | `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` | `1` | `1` | PASS |
| 183 | `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-retry.txt"` | `1` | `1` | PASS |

### TC-7.2-04

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 101 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-lab-write.json"` | `1` | `1` | PASS |
| 101 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-factory-write.json"` | `1` | `1` | PASS |
| 102 | `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7204-dev-session.txt"` | `1` | `1` | PASS |
| 102 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7204-od-session.txt"` | `1` | `1` | PASS |
| 103 | `grep -c 'socket_exit=0\\|deployed_exit=0\\|cursor_exit=0' "$RUN_DIR/evidence/tc-7204-harness-2.txt"` | `3` | `3` | PASS |
| 144 | `grep -c '^agent operations-director 1$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 144 | `grep -c '^ref wiki/gone.md$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 145 | `grep -c "^key runner:wiki-lint:$(date +%F):wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' gone.md index-extra gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 146 | `grep -c '^agent delivery-manager 1$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 146 | `grep -c '^ref labs/lab-1/wiki/testing/seed-user.md$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 146 | `grep -c "^key runner:wiki-lint:$(date +%F):labs/lab-1/wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' testing/seed-user.md link-missing testing/notes/gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 147 | `grep -c '^lint_keys 2$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 147 | `grep -c '^lengths_ok True$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 148 | `grep -c "^day $(date +%F)$" "$RUN_DIR/evidence/tc-7204-day.txt"` | `1` | `1` | PASS |
| 166 | `grep -c '^notices 1$' "$RUN_DIR/evidence/tc-7204-notices-2.txt"` | `1` | `1` | PASS |
| 204 | `grep -c 'socket_exit=0\\|deployed_exit=0\\|cursor_exit=0' "$RUN_DIR/evidence/tc-7204-harness-3.txt"` | `3` | `3` | PASS |
| 205 | `grep -c '^capped 10$' "$RUN_DIR/evidence/tc-7204-capped.txt"` | `1` | `1` | PASS |
| 206 | `grep -c '^distinct 10$' "$RUN_DIR/evidence/tc-7204-capped.txt"` | `1` | `1` | PASS |
| 207 | `grep -c '^total 11$' "$RUN_DIR/evidence/tc-7204-capped.txt"` | `1` | `1` | PASS |

## Defects

None opened by this run. The three defects of run `2026-11-07-11` are closed on the evidence:

- D-7202-01 (case, help field count): case line 156 now tests presence of all three fields. Observed `True`
  on `evidence/tc-7202-decline-help.txt`, which names `request_id`, `proposal_id`, `reason`.
- D-7203-01 (product, decline close key): the close record now carries
  `operations-director:wiki-close:0199a6f0-...` (`evidence/7203-after-3/proposals/index.jsonl`), the derived
  key `designs/01-project-structure/modules.md:243` asks for.
- D-7204-01 (case, missing journal line): block 4 now journals `wiki/index.md` before its restart. No
  `rejected a change` line appears in `evidence/runner.log`, and the cap leg reads `capped 10`.

Note, not a defect: `evidence/runner.log` holds the last case only (each `start-harness.sh` truncates it).
Its only warnings are `tmux list-windows failed` / `wake w-1 reached no rung` for the harness sessions,
which have no tmux pane by design. No assertion reads them.

## Evidence

`tests/uat/run/2026-11-07-12/`

| Path | Holds |
| --- | --- |
| `case-720N.sh`, `case-720N.log` | Generated case scripts and full output, one verify block per assertion |
| `build-case.py`, `run-case.sh` | The builder and the guest runner used for this run |
| `evidence/tc-7202-*` | Four CLI answers, the decline `--help` text, the three path checks, the page read |
| `evidence/7202-after-1..4/` | `wiki/notes.md`, `index.md`, `log.md`, sessions and write journal at each leg |
| `evidence/tc-7203-*` | Seeded proposal id, decline, retry, other-reason retry, refused fold, close read, proposer tail read |
| `evidence/7203-after-1..3/` | `wiki-proposals/index.jsonl` and `team-speed.md` at each leg |
| `evidence/tc-7204-*` | Both write answers, notice reads, lint day, cap read |
| `evidence/7204-after-1..4/` | Factory and Lab Wikis, `agents/operations-director/inbox.jsonl`, `agents/delivery-manager/inbox.jsonl`, `registry/wiki-lint.json` |
| `evidence/gh-calls.jsonl` | Stand-in `gh` calls only (`acme/uat37`) |
| `evidence/runner.log` | Runner log of the last case |

## VM and guest

- `tart-box stop` ran after the three cases; `tart-box status` reads `tart-box: factory-lab is off`.
- Guest restored: `/tmp/cfuat-37` absent, `tmux -L celestia` server gone, harness runner gone, guest copy of
  the run folder and `/tmp/case-720*.log` deleted.
- No config value was lowered, no profile changed. Nothing to put back.
- Host: only this untracked run folder is new. No source edit, no commit, no push, no GitHub object.
