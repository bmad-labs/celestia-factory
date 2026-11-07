# UAT run 2026-11-07-10 — Story 7.1, TC-7.1-02 (third run)

Branch `feat/7-1-story-cost`, uncommitted. VM `factory-lab`, headless boot (`tart-box start`). Every
assertion reads a record, a file or the CLI answer, so `cua-vm` was not needed and no window was
observed. Host tree synced with the `AGENTS.md` §15 `rsync` command before the run. Guest paths are
`/Users/admin/celestia-factory/...`.

This run repeats only `TC-7.1-02`, after the case file gave the replayed merge a `:replay` suffix
(case line 225). No other change was made. The case was generated from the file with `build-case.py`,
so every block ran verbatim.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.1-02 | PASS | 16 of 16 verify lines match. The merge wrote one `cost.summary`; the replay answered `PR 51 was already merged` and wrote no second summary. |

No product defect. No case defect. Third run closes the D-7102-01 finding from run `2026-11-07-09`.

## Harness gate

- Control: YES. The case drove the real runner, the real `celestia request` and the real stand-in
  GitHub on the VM.
- Observation: YES. Every verdict reads `runs/7-1/cost.jsonl`, `runs/7-1/state.jsonl`, `budget.json`,
  the session records, the recorded `gh` calls or the CLI answer. The product's own report was not
  used as the observation.

## Verify lines

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| 174 | `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7102-harness.txt"` | `1` | `1` |
| 174 | `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7102-harness.txt"` | `1` | `1` |
| 175 | `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7102-harness-2.txt"` | `3` | `3` |
| 176 | `python3 -c` count of `cost.jsonl` rows and summaries | `4 0` | `4 0` |
| 207 | `python3 -c` merge status and first outcome word | `ok PR` | `ok PR` |
| 208 | `grep -c '^summaries 1$' "$RUN_DIR/evidence/tc-7102-summary.txt"` | `1` | `1` |
| 208 | `grep -c '^key runner:cost-summary:7-1 7-1$' "$RUN_DIR/evidence/tc-7102-summary.txt"` | `1` | `1` |
| 209 | `grep -c '^roles dev=3.5,review-lead=1.0,validator=1.5$' ...` | `1` | `1` |
| 210 | `grep -c '^overhead 0.0$' ...` | `1` | `1` |
| 211 | `grep -c '^total 6.0$' ...` | `1` | `1` |
| 212 | `grep -c '^rounds 0 0$' ...` | `1` | `1` |
| 213 | `grep -c '^profiles claude-sonnet-5-5 / high / 500K \| claude-opus-5-5 / high / 1M$' ...` | `1` | `1` |
| 214 | `grep -c '^size True 3$' ...` | `1` | `1` |
| 215 | `grep -c '^kind feature$' ...` | `1` | `1` |
| 231 | `grep -c 'already merged' "$RUN_DIR/evidence/tc-7102-merge-again.json"` | `1` | `1` |
| 232 | `grep -c '^1$' "$RUN_DIR/evidence/tc-7102-replay.txt"` | `1` | `1` |

Every line also returned `rc: 0`. `case-7102.log` holds the full run with one
`VERIFY <line> PASS expected=<value>` line per command.

## The summary record

`evidence/7102-after-2/runs/cost.jsonl` holds 5 rows: the 4 seeded `cost.reading` records and the one
`cost.summary` written at the merge.

```json
{"id": "01a1b413-e28f-7429-bae6-3cd5a2df13ee", "time": "2026-11-07T03:36:04.495Z",
 "agent": "runner", "kind": "cost.summary", "request_id": "runner:cost-summary:7-1",
 "story_id": "7-1", "total_usd": 6.0,
 "by_role": {"dev": 3.5, "review-lead": 1.0, "validator": 1.5},
 "shared_overhead_usd": 0.0, "lab_loops": 0, "review_cycles": 0,
 "profiles": {"dev": "claude-sonnet-5-5 / high / 500K",
              "review-lead": "claude-opus-5-5 / high / 1M",
              "validator": "claude-sonnet-5-5 / high / 500K"},
 "changed_lines": 12, "changed_files": 3, "story_kind": "feature"}
```

- Dev reads 3.5, not 11.5. The seeded readings were `building` 3.0, `validating` 5.0, `reviewing` 1.0,
  `grading` 2.5. The 2.5 after 1.0 is a drop, so it restarts the baseline and adds nothing. Only the
  two positive steps count.
- `shared_overhead_usd` 0.0. `budget.json` holds `history: {"2026-11-07": {}}`, so no day has shared
  cost.
- Total 6.0 = 3.5 + 1.5 + 1.0, plus the zero overhead.
- Profiles match the three `session.started` records: `lab-1-dev` and `lab-1-validator` at
  `claude-sonnet-5-5` / `high` / 500000, `review-lead` at `claude-opus-5-5` / `high` / 1000000.
- Change size 12 lines over 3 files, measured against the branch point. The seed commit adds
  `spec-7-1-cost.md`, `sprint-status.yaml` and `runtime/cost.py`.
- Story kind `feature`, read from `factory-plan.yaml`.
- Rounds 0 and 0, as seeded.

## The merge and the replay

First request, `request_id` `...merge:51:<sha12>`:

```json
{"status": "ok", "code": "CF000", "message": "Done",
 "data": {"request_record_id": "01a1b413-dd5f-77e8-93db-7427f282be23", "state": "accepted",
          "outcome": "PR 51 squash-merged to staging at d8d509fa3a3c"}}
```

Second request, same id plus `:replay`, case line 225:

```json
{"status": "ok", "code": "CF000", "message": "Done",
 "data": {"request_record_id": "01a1b413-e35a-73e3-9b36-c4090f4cb293", "state": "accepted",
          "outcome": "PR 51 was already merged"}}
```

`evidence/tc-7102-replay.txt` prints `1`, and `evidence/7102-after-3/runs/cost.jsonl` still holds
5 rows and 1 summary. `evidence/gh-calls.jsonl` records exactly one `pr merge` call
(`pr merge 51 --squash --match-head-commit 5e21265af07d`), so the replay merged nothing a second time.

The new id makes the runner read the PR again. It saw the merged state and answered `already merged`,
which is the behaviour case line 231 asserts. The same-id path returns the first outcome, by design;
both paths are correct, and the case now uses the one that proves the replay.

`budget.json` keeps `spent_usd: 0.0` and empty `history` for the day. `registry/health.json` is
absent in `evidence/7102-after-3/registry/`, so no `cost:7-1` health problem was opened.

## Defects

None. No product defect, no case defect.

D-7102-01 from run `2026-11-07-09` (case reused the first `request_id`, so `already merged` could not
match) is fixed at case line 225 and proved by this run.

## Evidence

| Path | Holds |
| --- | --- |
| `case-7102.sh`, `build-case.py`, `run-case.sh` | the case, generated from the file; the generator; the guest runner |
| `case-7102.log` | the run, with one `VERIFY <line> PASS/FAIL` line per command |
| `evidence/tc-7102-facts.txt` | derived values: row counts, summary fields, budget, profiles, both answers, gh call counts |
| `evidence/7102-after-1/runs/cost.jsonl` | 4 readings, no summary, before the merge |
| `evidence/7102-after-2/runs/cost.jsonl` | the same 4 readings plus the one summary |
| `evidence/7102-after-3/runs/cost.jsonl` | unchanged after the replay: 5 rows, 1 summary |
| `evidence/7102-after-{1,2,3}/agents/*.jsonl` | the three `session.started` records the profiles come from |
| `evidence/7102-after-3/budget.json` | the budget snapshot: `spent_usd 0.0`, empty day history |
| `evidence/7102-after-3/registry/` | `sessions.json`, `write-journal.txt`; `health.json` absent |
| `evidence/7102-after-3/plan.yaml` | the plan entry the Story kind comes from |
| `evidence/tc-7102-merge.json` | the first merge answer |
| `evidence/tc-7102-merge-again.json` | the replay answer: `PR 51 was already merged` |
| `evidence/tc-7102-replay.txt` | `1` summary after the replay |
| `evidence/tc-7102-summary.txt` | the summary lines the case asserts |
| `evidence/gh-calls.jsonl` | one `pr merge` call for the whole run |
| `evidence/runner.log` | the runner's own log for the run |
| `evidence/tc-7102-harness.txt`, `evidence/tc-7102-harness-2.txt` | the two harness starts, all exit lines `0` |
| `evidence/tc-7102-sha.txt`, `evidence/tc-7102-session.txt` | the graded SHA and the Delivery Manager session |

## Guest state

Restored. The case's own cleanup ran in block 4: `/tmp/cfuat-37` is absent
(`test ! -e /tmp/cfuat-37` returns `0`) and no `runner_app.py --home /tmp/cfuat-37` process runs. The
guest's own scratch-product runner (`--home ~/.celestia/bmad-labs-celestia-factory-test`) was running
before this run and was left alone. Nothing was committed and no product file was edited. The only
host change is this run folder.

## VM state

`tart-box status` after the run and `tart-box stop`: `tart-box: factory-lab is off`, relay on
`http://127.0.0.1:8011/mcp`, `guest bridge off`, `tart list` shows `factory-lab ... stopped`.
