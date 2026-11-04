# UAT run 2026-11-05-12 — Story 5.7 rerun

Five corrected cases, run in order, on the Tart VM. Headless (`tart-box start`); no desktop step, no
`cua-vm` call, no real Claude turn.

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, `192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, user `admin` |
| Guest checkout | `/Users/admin/celestia-factory` (no `.git`: the rsync excludes it; `PROJECT_ROOT` was exported by hand) |
| Host repo | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `f222a0881e10d15e1ca9dbc5d699fda2d29a4bd5` |
| Sync point | host working tree, not HEAD: 25 modified and 14 untracked paths were synced with `rsync -a --delete` (excludes `.git`, `_input`, caches, `.factory-runtime`); an `rsync --dry-run --itemize-changes` after the run listed no difference |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, scratch origin `/tmp/cfuat-37/origin.git` |
| Mode | headless; `cua-vm` not used; no case needed it |
| Runner | one bash process per case, so `SESSION_PID` (`$$`) is the pid `write-session.py` registers |

## Result

| TC | Result | Cause of the failure |
| --- | --- | --- |
| TC-5.7-01 | PASS | — (9/9 checks) |
| TC-5.7-02 | FAIL | case seed: the move adds `sprint-status.yaml` to `staging` for the first time, so its `last_updated:` and `5-7-merge-proof: in-review` lines are not `done` moves and the product refuses `CF402` (1/5 checks) |
| TC-5.7-03 | PASS | — (6/6 checks) |
| TC-5.7-04 | PASS | — (5/5 checks) |
| TC-5.7-05 | PASS | — (10/10 checks) |

Counts: 4 PASS, 1 FAIL. No product defect confirmed: the product answered as designed wherever it was
observed. Every product assertion in TC-5.7-01, TC-5.7-03, TC-5.7-04 and TC-5.7-05 held.

## Failures

### TC-5.7-02 — the seeded move adds a whole `sprint-status.yaml` instead of moving one line to `done`

The Given's diff assertion held: `evidence/tc-5702-staging-diff.txt` lists `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`
and `docs/wiki/Home.md`, and no product file.

Command, verbatim from the case:

```bash
celestia request <<JSON > "$RUN_DIR/evidence/tc-5702-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
```

Observed, `evidence/tc-5702-merge.json`:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"request_record_id": "01a1a8a7-d419-71ad-9ff1-b73b8b20bf1c", "state": "accepted", "code": "CF402"}}
```

Observed, `evidence/tc-5702-refusal.txt:1-3`:

```
merges 0
codes ['CF402']
messages ['`staging` moved since the grade 051f517, with more than `done` status lines; the Lab rebases and the PR is validated, reviewed and graded again']
```

The three failed checks: `outcome` is absent (printed `ok None`), `codes ['CF402']` instead of `codes []`,
`merges 0` instead of `merges 1`; the run reads `('grading', 'merging')` instead of `('merging', 'merged')`.

Why the refusal is correct for this seed: `origin/staging` holds only `README.md` and
`.ai-aftifacts/planning-artifacts/epics.md` (`tests/uat/harness/story-3-7/setup.py:157-162`), so the case's
`$MOVED` commit creates `sprint-status.yaml` (`TC-5.7-02-a-harmless-staging-move-still-merges.md:89-97`) and
its whole content is added. `staging_move_harmless` accepts a sprint line only when every changed line moves
an existing key to `done` (`runtime/celestia/shared/domain/rules/staging_move.py:40-51`); `last_updated:
11-05-2026 12:10` and `5-7-merge-proof: in-review` fail that test. `docs/wiki/Home.md` alone passes: the
default `factory_wiki_path` is `docs/wiki/` (`runtime/config/factory.toml:15`).

Fix: seed a baseline `sprint-status.yaml` on `staging` before the Story branch forks (one commit holding
`5-8-silver-prs: backlog`), then let the move change only that line to `done`. Run `2026-11-05-11` reached
the same conclusion with a hand-made faithful seed (`tests/uat/run/2026-11-05-11/summary.md`, TC-5.7-02);
this rerun's correction added the `mkdir -p` the earlier seed lacked but not the baseline file.

## Case-material notes, not failures

- TC-5.7-01, fourth check: the verify text says the commit "lists exactly `status: 'done'` and
  `  5-7-merge-proof: done`", while the command matches `[+-]` and therefore also prints the two removed
  `in-review` lines. Observed, from the case's own stdout:

  ```
  -status: 'in-review'
  +status: 'done'
  -  5-7-merge-proof: in-review
  +  5-7-merge-proof: done
  ```

  The substance held: the status commit changed those two lines and nothing else. The case writes no
  evidence file for this check, and its cleanup removes the origin, so the read is not re-readable after
  the run.
