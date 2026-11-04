# UAT run 2026-11-05-09 — Story 5.6 (five cases)

## Environment

- **Guest**: Tart VM `factory-lab`, macOS 24.6.0 (`Manageds-Virtual-Machine.local`), user `admin`, reached over SSH with `~/.ssh/factory_lab`. `tart-box status` at run start: `tart-box: factory-lab is running (pid 5273) at 192.168.64.50`.
- **Headless**: the run used the running headless `tart-box start` guest. No `gui` or `vnc` boot, no desktop step, no `cua-vm` call.
- **Guest checkout**: `/Users/admin/celestia-factory` (rsync copy, no `.git`, so no guest SHA). Paths substituted in the cases: `PROJECT_ROOT=/Users/admin/celestia-factory`, `RUN_DIR=/tmp/cfuat-run/2026-11-05-09`.
- **Host checkout**: `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `3fd5ea0a9d06a9c45f0b85fe00490d26caf6b3ac`, working tree dirty with the Story 5.6 build (19 modified, 1 untracked before this run).
- **Sync point**: the host tree was synced to the guest with `rsync -a --delete` (excluded `.git`, `_input`, caches) before the run. `shasum -a 256` gave one value on host and guest for five files: `shared/domain/rules/pr_grade.py` (`705c0a1c…`), `shared/domain/rules/risk_flags.py` (`fce6f018…`), `apps/quality_app.py` (`fc5dbd0a…`), `shared/api/impl/github_gh_api.py` (`6278ed62…`), `tests/uat/testcases/TC-5.6-01-a-clean-pr-grades-gold.md` (`bd603327…`).
- **Harness**: `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, real `runner_app.py`, `fake-gh.py` stand-in. No real GitHub, keychain, product repo or Claude Code turn.

## Results

| Case | Verdict | Checks | Evidence |
| --- | --- | --- | --- |
| TC-5.6-01 A clean PR grades Gold and the run moves to `grading` | FAIL | 7/8 | `evidence/tc-5601-grades.json`, `evidence/tc-5601-state.json`, `evidence/tc-5601-inbox.json`, `evidence/tc-5601-harness.txt` |
| TC-5.6-02 A path in `always_review` grades Silver and names it | FAIL | 3/4 | `evidence/tc-5602-grades.json`, `evidence/tc-5602-config.txt`, `evidence/tc-5602-state.json` |
| TC-5.6-03 A failing check grades Bronze and the claim spends one Review Cycle | FAIL | 3/5 | `evidence/tc-5603-grades.json`, `evidence/tc-5603-claim.json`, `evidence/tc-5603-claim-state.json` |
| TC-5.6-04 A second grade at one SHA answers the first | FAIL | 4/6 | `evidence/tc-5604-first.json`, `evidence/tc-5604-second.json`, `evidence/tc-5604-state-lines.txt`, `evidence/tc-5604-grading-count.txt` |
| TC-5.6-05 A new dependency grades Silver, a compatible bump Gold | FAIL | 4/6 | `evidence/tc-5605-first-grades.json`, `evidence/tc-5605-second-grades.json`, `evidence/tc-5605-base-package.json`, `evidence/tc-5605-head-package.json` |

Counts: 0 PASS, 5 FAIL, 0 BLOCKED. 29 checks, 21 PASS.

## Failures

### 1. The five case seeds omit `app.slug`, so every check run is filtered out and every grade is Bronze (TC-5.6-01, -02, -03, -05)

`GitHubGhApi.check_runs` (`runtime/celestia/shared/api/impl/github_gh_api.py:245-255`) keeps only runs whose
`app.slug` is the Factory App's:

```python
slug = self._token.identity().slug
...
if _app_slug(run) == slug
```

The case seeds write runs without an `app` key, so `_app_slug` gives `""` and no run survives. With no gate
run, `pr_grade._failed` appends `GATE_CHECK` (`shared/domain/rules/pr_grade.py:84-86`) and answers Bronze.

Observed lines:

- TC-5.6-01, expected `gold [] [] True`:
  `grade_facts=` `bronze ['factory-quality'] [] True` (`evidence/tc-5601-grades.json`)
- TC-5.6-02, expected `silver []` then `[{"flag": "always-review", "path": "src/auth/login.py"}]`:
  `bronze ['factory-quality']` then `[]` (`evidence/tc-5602-grades.json`)
- TC-5.6-03, expected `bronze ["factory-quality/tests"] []`:
  `bronze ['factory-quality'] []` (`evidence/tc-5603-grades.json`)
- TC-5.6-05 part 1, expected `silver []` + `unplanned-dependency`; part 2, expected `gold [] []`:
  `bronze ['factory-quality']` then `[]` in both (`evidence/tc-5605-first-grades.json`, `evidence/tc-5605-second-grades.json`)

The grade command itself answered `"state": "accepted"` with exit `0` in every case, and the move record is
correct in every case (`reviewing grading True 51`, `evidence/tc-5601-state.json`).

Diagnostic, not a case verdict: the same five scenarios rerun with `app: {"slug": "celestia-factory"}` added to
each seeded run (driver `evidence/diag/seed-diag.py`, harness `evidence/diag/harness.txt`) graded correctly:

```
d1=gold [] []                                            (clean PR)
d2=silver [] [{'flag': 'always-review', 'path': 'src/auth/login.py'}]
d3=bronze ['factory-quality/tests'] []
d5a=silver [] [{'flag': 'unplanned-dependency', 'path': 'package.json'}]
d5b=gold [] []
```

Evidence: `evidence/diag/d1-grades.json` … `evidence/diag/d5b-grades.json`. So the grading rule is right and
the case seed is what fails. Two ways to close it, and the User or the Story owner picks one:

- add `"app": {"slug": "celestia-factory"}` to every seeded check run in the five case files (matches what
  GitHub returns and what `test_github_gh_api.py:440-500` already assumes), or
- have `fake-gh.py` fill `app.slug` for every seeded run.

The design does not state the App-slug filter: `designs/02-factory-records/grade.pr.md` and
`designs/01-project-structure/error-codes.md` say nothing about it, and the code comment
(`github_gh_api.py:246`) is the only place it is written down. If the filter stays, the design owes it a
clause.

### 2. TC-5.6-03 `run set` assertion greps a field the command does not answer

Command: `grep -c '"state": "accepted"' "$RUN_DIR/evidence/tc-5603-claim.json"`, expected `1`, observed `0`.

`celestia run set` answered:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id": "01a1a814-303f-703c-a617-88024dd4802c", "from": "grading", "to": "claimed"}}
```

`agent.run.set`'s design output is `record_id`, `from`, `to`
(`designs/03-ingress-api/_api.json`, `agent.run.set`). There is no `state` field, so the product is right and
the assertion is wrong. Evidence: `evidence/tc-5603-claim.json`. The next assertion passed:
`grading claimed 2 0` (`evidence/tc-5603-claim-state.json`).

### 3. TC-5.6-04 `staging` move step writes into a directory that does not exist

Command: `printf 'OTHER = True\n' > "$MOVE/src/other.py"`. Observed:

```
/tmp/cfuat-run/2026-11-05-09/tc-5604.sh: line 88: /tmp/cfuat-37/scratch-5604-move/src/other.py: No such file or directory
fatal: pathspec 'src/other.py' did not match any files
```

`staging` has no `src/` directory, so the move never happened and the push after it was a no-op. The case needs
`mkdir -p "$MOVE/src"` before the write. Evidence: the command output above; the case's own
`evidence/tc-5604-second.json` still shows the second grade ran.

### 4. TC-5.6-04 outcome assertion reads `state` at the top level of the answer

Command:

```
python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); print(a["state"], b["state"], a["outcome"] == b["outcome"])' ...
```

Expected `accepted accepted True`. Observed: `KeyError: 'state'`. Both answers carry the field under `data`:

```json
{"status": "ok", ..., "data": {"state": "accepted", "outcome": "PR 51 graded bronze at b855782917db"}}
```

Evidence: `evidence/tc-5604-first.json`, `evidence/tc-5604-second.json`. With the field read at
`["data"]["state"]` the two outcomes are equal.

### 5. TC-5.6-04 counts a state record with a spacing the record writer does not use

Commands: `grep -c '"to": "grading"' "$FACTORY/runs/5-6/state.jsonl"`, expected `1`, observed `0`.
`wc -l` printed `2` for the same file. Every record line the runner appends is compact
(`json.dumps(..., separators=(",", ":"))`, `shared/files/repositories/jsonl_record_repository.py:182`), so the
grading row reads `"to":"grading"` and the pattern with a space can never match. Evidence:
`evidence/tc-5604-state-lines.txt` (`2`), `evidence/tc-5604-grading-count.txt` (`0`), and the product rows in
`evidence/diag/state.jsonl`, for example
`{"id":"01a1a818-3f38-76ef-ab70-3fe47fb65757",...,"from":"reviewing","to":"grading",...}`.

## Observations

- The five product behaviours are correct once the seed matches GitHub (see the diagnostic above). No product
  defect was found. The eight failed assertions are five case-seed or case-assertion defects, listed above.
- The idempotency behaviour of TC-5.6-04 held on its numbers: `records tail --n 5` returned one `grade.pr`
  (`evidence/tc-5604-grades.json`) and the state log held the seed plus one `grading` row
  (`evidence/tc-5604-state-lines.txt`, `2`).
- TC-5.6-01 also held: one `request-outcome` item reached the Delivery Manager's inbox
  (`evidence/tc-5601-inbox.json`), and the run record is `reviewing → grading` at the graded SHA and PR 51.
- TC-5.6-03 also held: the claim moved `grading → claimed` and spent the second Review Cycle with `lab_loop 0`
  (`evidence/tc-5603-claim-state.json`).
- The case preconditions say `tart-box status` prints `tart-box: factory-lab is on`; it printed
  `tart-box: factory-lab is running (pid 5273) at 192.168.64.50`. The VM was running, so the precondition
  held. The wording is stale.
- The case blocks were run with `PATH=/opt/homebrew/bin:…` so `uv`, `git` and `tmux` answered the
  preconditions; `env.sh` sets the same path for the harness itself.
- Cleanup ran after every case: `stop-harness.sh` printed `home_removed=0` and `tmux_stopped=0`. At the end no
  `runner_app.py --home /tmp/cfuat-37` process and no tmux server `-L celestia` was left, and `/tmp/cfuat-37`
  is gone. The VM stays running, as the run instructions required.
