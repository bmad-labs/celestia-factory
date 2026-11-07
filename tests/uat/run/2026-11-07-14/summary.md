# UAT run 2026-11-07-14 — Story 7.4, TC-7.4-01

First run for Story 7.4. Branch `feat/7-4-session-log`, uncommitted. VM `factory-lab`, headless boot
(`tart-box start`). Host tree synced with the `AGENTS.md` §15 `rsync` command before the run. Guest paths
are `/Users/admin/celestia-factory/...`. `case-7401.sh` was generated from the case file with
`build-case.py`, so every bash block ran verbatim and every verify command came from the case prose.
Guest local time is UTC.

TC-7.4-02 is declared BLOCKED by the leader (its prose leg needs a live Operations Director turn) and
was not run.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.4-01 | PASS | 14 of 14 verify lines match. One slice for the Dev Agent's session, 6 entries, `compacted: true`, path `slices/7-4/lab-1-dev-7-4-0.jsonl`, 7 file lines (6 entries plus the subagent marker), no `attachment`, the post-merge turn absent, summary kept, and the Dev Agent refused `CF201` with no `slices` key. |

14 verify lines, 14 PASS, 0 FAIL. No product defect and no case defect.

## Harness gate

- Control: YES. The case drove the real `runner_app.py` and its real socket, the real `celestia` CLI,
  and the shared Story 3.7 harness on the VM. `cua-vm` was not needed: every assertion reads a record,
  a file or the CLI answer. The VM booted headless, so the run used `tart-box start`, not `tart-box gui`.
- Observation: YES. Verdicts read the CLI answer, the slice file the runner wrote under the runner home,
  `registry/sessions.json`, `registry/write-journal.txt` and the refusal answer. The product's own report
  was not the observation.
- Real GitHub: NO. `evidence/gh-calls.jsonl` holds 5 stand-in calls for `acme/uat37` only, all reads.
  No guest credential was used.

## Values the cases assert

| Fact | Observed |
| --- | --- |
| Harness after the seed restart | `socket_exit=0`, `deployed_exit=0`, `cursor_exit=0`, `main=f6f48a46…`, `runner_pid=1375` (first start was 1019) |
| Seeded transcript on disk | `test -f …/6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5.jsonl` → `1` |
| Answer | `{"status": "ok", "code": "CF000", "message": "Done", "data": {"slices": [{"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "path": "/tmp/cfuat-37/home/slices/7-4/lab-1-dev-7-4-0.jsonl", "entries": 6, "compacted": true}]}}` |
| Slice file | 668 bytes, 7 lines |
| Slice line 1 | `{"type":"user","timestamp":"2026-11-07T09:05:00Z","message":{"content":"build Story 7-4"}}` |
| Slice line 2 | `{"type":"assistant","timestamp":"2026-11-07T11:00:00Z","message":{"content":[{"type":"tool_use","id":"toolu_keep","name":"Read"}]}}` |
| Slice line 3 | `{"type":"system","timestamp":"2026-11-07T11:30:00Z","subtype":"compact_boundary","content":"Conversation compacted"}` |
| Slice line 4 | `{"type":"user","timestamp":"2026-11-07T11:30:00Z","isCompactSummary":true,"message":{"content":"The summary"}}` |
| Slice line 5 | `{"type":"subagent","tool_use_id":"toolu_keep","file":"agent-a1.jsonl"}` |
| Slice lines 6–7 | the subagent's `11:01` user turn and `11:02` assistant turn |
| Absent from the slice | the `attachment` entry, and the `13:00` user turn after `merged` |
| Write journal | `runs/7-4/state.jsonl`, `labs/lab-1/agents/lab-1-dev/sessions.jsonl`, `agents/operations-director/sessions.jsonl` all journalled before the restart |
| Dev Agent refusal | `{"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}`, no `slices` key |

Windows are `[2026-11-07T09:00:00Z, 2026-11-07T12:00:00Z)` from `claimed` to `merged`, so the `13:00`
turn is out and the `10:30` `attachment` is dropped by kind. The slice keeps 4 base entries plus 2
subagent entries; the marker line is not counted as an entry.

## Verify lines

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 120 | `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7401-harness-2.txt"` | `3` | `3` | PASS |
| 121 | `test -f "$FACTORY_HOME/claude/projects/-tmp-cfuat-37-work-lab-1-story-7-4/6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5.jsonl" && echo 1` | `1` | `1` | PASS |
| 162 | `grep -c '^status ok$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 162 | `grep -c '^slices 1$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 163 | `grep -c '^session 6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 163 | `grep -c '^entries 6$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 164 | `grep -c '^compacted True$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 164 | `grep -c '^has-summary True$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 165 | `grep -c '^path-ok True$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 166 | `grep -c '^has-attachment False$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 166 | `grep -c '^lines 7$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 166 | `grep -c '^has-marker True$' "$RUN_DIR/evidence/tc-7401-facts.txt"` | `1` | `1` | PASS |
| 184 | `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7401-refused.json"` | `1` | `1` | PASS |
| 185 | `grep -c '"slices"' "$RUN_DIR/evidence/tc-7401-refused.json"` | `0` | `0` | PASS |

## Defects

None opened by this run. The case matches its prose on every runnable line.

Notes, not defects:

- The case was run twice in this folder. Attempt 1 passed all 14 lines but the generated `snap` helper
  did not copy the runner home's `slices/` folder, so the slice bytes were gone by cleanup. Attempt 2
  re-ran the same generated case with `snap` extended to copy `slices/` (mechanics only; no block and no
  verify line changed). Both logs are kept. Verdicts are identical.
- `start-harness.sh` writes `evidence/runner.log` fresh on each start, so it holds only the second start.
  Its last line is `runner for acme/uat37 serving /tmp/cfuat-37/home/registry/runner.sock`. No assertion
  reads it.
- The `xargs -r kill` in the case's Given worked on the guest: the second `start-harness.sh` printed
  `runner_pid=1375`, and the first start printed `runner_pid=1019`, so the seeded runner was replaced
  before the restart.

## Evidence

`tests/uat/run/2026-11-07-14/`

| Path | Holds |
| --- | --- |
| `case-7401.sh`, `case-7401.log` | Generated case script and full output, one verify block per assertion (attempt 2) |
| `attempt-1/` | The first attempt: same script without slice capture, its log and evidence |
| `build-case.py`, `run-case.sh` | The builder and the guest runner used for this run |
| `evidence/tc-7401-harness.txt`, `…-harness-2.txt` | The first start and the restart after the seed |
| `evidence/tc-7401-answer.json` | The Operations Director's answer |
| `evidence/tc-7401-facts.txt` | The slice facts read from the answer and the file on disk |
| `evidence/tc-7401-od-session.txt`, `…-dev-session.txt` | The two session registrations |
| `evidence/tc-7401-refused.json` | The Dev Agent's `CF201` answer |
| `evidence/7401-after-1/` | Sessions, write journal and empty slices folder after the seed restart |
| `evidence/7401-after-2/slices/7-4/lab-1-dev-7-4-0.jsonl` | The slice file itself, 7 lines |
| `evidence/7401-after-3/` | State after the refusal |
| `evidence/gh-calls.jsonl` | Stand-in `gh` calls only (`acme/uat37`), 5 reads |
| `evidence/runner.log` | Runner log of the last start |

## VM and guest

- `tart-box start` before the run, `tart-box stop` after the case; `tart-box status` reads
  `tart-box: factory-lab is off` and `tart list` reads `stopped`.
- Guest restored: `/tmp/cfuat-37` absent, `tmux -L celestia` server gone, no runner process, guest copy
  of the run folder and `/tmp/case-7401.log` deleted.
- No config value was lowered, no profile changed, no guest credential used. Nothing to put back.
- Host: only this untracked run folder is new. No source edit, no commit, no push, no GitHub object.
