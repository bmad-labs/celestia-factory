# UAT run 2026-11-05-11 — Story 5.7

Five cases, run in order, on the Tart VM. Headless (`tart-box start`); no desktop step, no real Claude turn.

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, `192.168.64.50`, macOS 15.7.7, user `admin`, host `Manageds-Virtual-Machine.local` |
| Guest checkout | `/Users/admin/celestia-factory` (no `.git`: the rsync excludes it; `PROJECT_ROOT` was exported by hand) |
| Host repo | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `f222a0881e10d15e1ca9dbc5d699fda2d29a4bd5` |
| Sync point | host working tree, not HEAD: 25 modified and 13 untracked paths were synced with `rsync -a --delete` (excludes `.git`, `_input`, caches, `.factory-runtime`) before TC-5.7-01 |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, scratch origin `/tmp/cfuat-37/origin.git` |
| Mode | headless; `cua-vm` not used; no case needed it |
| Runner | one bash process per case, so `SESSION_PID` (`$$`) is the pid `write-session.py` registers |

## Result

| TC | Result | Cause of the failure |
| --- | --- | --- |
| TC-5.7-01 | FAIL | case recipe: `celestia inbox --n 5` is refused `CF101`; `celestia inbox` proves the assertion. Every product assertion held |
| TC-5.7-02 | FAIL | case seed: `$MOVED` has no `.ai-aftifacts/implementation-artifacts`; also the Given diff expectation is impossible. With a faithful seed the merge lands |
| TC-5.7-03 | FAIL | case seed: `$MOVED` has no `src/`; also the case seeds no `factory-plan.yaml`, so the claim is refused `CF411`. With only `src/` added, the `CF402` half passes |
| TC-5.7-04 | FAIL | case seed: the written `.factory/requests.jsonl` is quarantined by the loop's state commit, so the replay never runs |
| TC-5.7-05 | FAIL | case seed: the written `.factory/worktrees.json` is quarantined 60 s after the dirty merge, so the `dirty: true` read has no file |

Counts: 0 PASS, 5 FAIL. No product defect confirmed: the product behaved as designed wherever it was
observed. Every failure is a case seed or case verify recipe. TC-5.7-01, the `CF402` half of TC-5.7-03,
and the worktree behaviour of TC-5.7-05 held; TC-5.7-04's replay path stayed unproven.

## Failures

### TC-5.7-01 — the verify recipe is not a CLI form

Command, verbatim from the case:

```bash
celestia inbox --n 5
```

Observed, `evidence/tc-5701-driver.txt`:

```
{"status": "invalid", "code": "CF101", "message": "unrecognized arguments: --n 5"}
```

`celestia inbox` takes no argument (`runtime/celestia/apps/cli_app.py:126-132` adds no `--n`), so the
case's own recipe can never hold. The same file holds the intended read and the item:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"items": [{"id": "01a1a882-8b0d-7304-b877-31710570ab2a", ..., "item": "request-outcome", "ref": "01a1a882-8b0b-70eb-90b9-8d46568b7e7b", "summary": "PR 51 squash-merged to staging at e5fc84118f49"}]}}
```

Fix: drop `--n 5`.

### TC-5.7-02 — the seed cannot write its move, and the Given diff can never hold

Command, verbatim from the case:

```bash
git -C "$MOVED" checkout -q staging
printf '%s\n' ... > "$MOVED/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
```

Observed, `evidence/tc-5702-driver-attempt1-verbatim.txt`:

```
/tmp/cfuat-run/2026-11-05-11/blocks/tc02-1.sh: line 60: /tmp/cfuat-37/scratch-5702-moved/.ai-aftifacts/implementation-artifacts/sprint-status.yaml: No such file or directory
```

The clone of `origin/staging` has no `.ai-aftifacts/implementation-artifacts`, and the block runs no
`mkdir -p`, so the commit is empty and `staging` never moves. The merge then lands and the Given
assertion fails:

```
.ai-aftifacts/implementation-artifacts/spec-5-7-merge-proof.md
.ai-aftifacts/implementation-artifacts/sprint-status.yaml
docs/wiki/Home.md
src/merge_proof.py
```

`git diff PR_SHA staging` always names the PR's own files, so "lists `sprint-status.yaml` and
`docs/wiki/Home.md` only" is wrong as written; it should name the two paths the move added.

With `mkdir -p` added, the product refuses (`evidence/tc-5702-driver-attempt2-mkdir-only.txt`):

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"request_record_id": "...", "state": "accepted", "code": "CF402"}}
codes ['CF402']
messages ['`staging` moved since the grade 159e8c0, with more than `done` status lines; the Lab rebases and the PR is validated, reviewed and graded again']
```

The refusal is correct for that seed: the move adds the whole `sprint-status.yaml`, whose `last_updated:`
and `5-7-merge-proof: in-review` lines are not `done` moves. A faithful seed puts
`sprint-status.yaml` on `staging` before the Story branch forks; then the move is one `done` line plus
the wiki file, and the product merges (`evidence/tc-5702-driver-attempt3-faithful-seed.txt`):

```
{"status": "ok", ..., "data": {..., "state": "accepted", "outcome": "PR 51 squash-merged to staging at 8182a4f2e69f"}}
merges 1
codes []
('merging', 'merged')
```

Fix: `mkdir -p "$MOVED/.ai-aftifacts/implementation-artifacts"`, seed the baseline `sprint-status.yaml`
on `staging` first, and rewrite the Given diff expectation.

### TC-5.7-03 — the seed writes no product file, and the plan holds no Story

Command, verbatim from the case:

```bash
printf 'LATE = True\n' > "$MOVED/src/late.py"
```

Observed, `evidence/tc-5703-driver-attempt1-verbatim.txt`:

```
/tmp/cfuat-run/2026-11-05-11/blocks/tc03-1.sh: line 55: /tmp/cfuat-37/scratch-5703-moved/src/late.py: No such file or directory
nothing to commit, working tree clean
```

`staging` did not move, so the merge lands instead of answering `CF402`:

```
{"status": "ok", ..., "data": {"state": "accepted", "outcome": "PR 51 squash-merged to staging at fe798cd562bf"}}
```

With `mkdir -p "$MOVED/src"` added, the `CF402` half passes
(`evidence/tc-5703-driver-attempt2-mkdir.txt`):

```
accepted CF402
merging
0 0
```

The claim then fails, because the case seeds no plan entry:

```bash
celestia run set <<'JSON'
{"request_id": "delivery-manager:run:5-7:stale-base:1", "story_id": "5-7", "to": "claimed", "lab_id": "lab-1", "pr": 51}
JSON
```

Observed:

```
{"status": "refused", "code": "CF411", "message": "5-7 is not a Story in .ai-aftifacts/implementation-artifacts/factory-plan.yaml; add it to the plan, or use an id the plan has"}
```

The plan check is by design (`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:161-171`,
cited to `epics.md:1256`). Fix: add `mkdir -p "$MOVED/src"` and seed `factory-plan.yaml` with `5-7`.

### TC-5.7-04 — the seeded cut request is quarantined before the replay

The case writes the record straight into the gate's state folder and appends its path to
`registry/write-journal.txt`:

```bash
(factory / "requests.jsonl").write_text(json.dumps({... "kind": "request.submitted", ...}) + "\n")
echo "requests.jsonl" >> "$FACTORY_HOME/registry/write-journal.txt"
```

Observed, `evidence/tc-5704-runner.log:26` and `evidence/tc-5704-driver.txt` (reproduced on a second run):

```
26:2026-11-04 22:01:58,820 WARNING celestia.modules.publishing.usecases.commit_state_usecase: rejected a change the runner did not write: .factory/requests.jsonl (kept as .factory/archive/rejected/20261104T220158819375Z/.factory/requests.jsonl)
```

```
FileNotFoundError: [Errno 2] No such file or directory: '/tmp/cfuat-37/home/gate/state/.factory/requests.jsonl'
0 0
0
```

`FileWriteJournal` reads the journal once and caches the set (`file_write_journal.py:27-42`), and the
warm-up loop's state commit clears it. A line the case appends afterwards is never seen, so
`runner_wrote` (`shared/domain/rules/runner_wrote.py:20`) says no, and the commit moves the record to
`archive/rejected/`. No replay ran, no merge, no check run, no new commit.

Fix: seed the cut record where the runner's journal still covers it (restart the runner after the
write), or replay through a submit whose outcome record is removed.

### TC-5.7-05 — the dirty half loses its `worktrees.json` to the same stray rule

The dirty half seeds `$FACTORY/worktrees.json` with `"dirty": true`, then sleeps 65 s. The loop's state
commit runs inside that window. Observed, `evidence/tc-5705-runner.log:48` and `evidence/tc-5705-driver.txt`:

```
48:2026-11-04 21:57:49,658 WARNING celestia.modules.publishing.usecases.commit_state_usecase: rejected a change the runner did not write: .factory/worktrees.json (kept as .factory/archive/rejected/20261104T215749658091Z/.factory/worktrees.json)
```

```
FileNotFoundError: [Errno 2] No such file or directory: '/tmp/cfuat-run/2026-11-05-11/evidence/tc-5705-worktrees.json'
```

The rest held: the clean worktree was removed (`worktree_present=1`), the dirty one stayed
(`worktree_present=0`), and both merges answered `ok` with the squash outcome. Only the `dirty: true`
read has no file.

## What the product did

- TC-5.7-01: `grading → merging → merged`, one `--squash --match-head-commit <new head>` merge, subject
  `5-7: Gold PRs merge to staging (#51)`, `factory/graded` on the new head with external id
  `merge:51:<new head>`, a status-only commit, the clean worktree gone, one `request-outcome` item.
- TC-5.7-02: with a faithful seed, no `CF402`, one merge, `merging → merged`.
- TC-5.7-03: `accepted CF402`, run stops at `merging`, no merge and no check run, cycle still 1.
- TC-5.7-04: unproven; the seeded record never reached the replay.
- TC-5.7-05: clean worktree removed, dirty worktree kept, both merges `done`.

## Cleanup

Every case ran `stop-harness.sh` in the same shell right after its last assertion, on pass or fail.
Final state: `tart-box status` still reports the VM on (left running on request); `/tmp/cfuat-37` is
gone, no `runner_app.py --home /tmp/cfuat-37` process runs. The guest checkout and the scratch product
repo were not modified. The guest's pre-existing runner for the scratch product
(`--home /Users/admin/.celestia/bmad-labs-celestia-factory-test`, pid 425) predates this run and was
left alone.

## Re-run notes

Two reruns were made to separate a case defect from a product defect, and each is kept in `evidence/`:

| File | What it is |
| --- | --- |
| `tc-5701-driver-attempt1.txt` | first attempt, per-block shells: `CF207`, the session pid had exited — driver design, not product |
| `tc-5701-driver.txt` | attempt 2, one shell per case: the run of record |
| `tc-5702-driver-attempt1-verbatim.txt` | case verbatim |
| `tc-5702-driver-attempt2-mkdir-only.txt` | `mkdir -p` for the record folder added |
| `tc-5702-driver-attempt3-faithful-seed.txt` | baseline `sprint-status.yaml` on `staging` first |
| `tc-5703-driver-attempt1-verbatim.txt` | case verbatim |
| `tc-5703-driver-attempt2-mkdir.txt` | `mkdir -p "$MOVED/src"` added |
