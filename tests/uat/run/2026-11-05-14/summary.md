# UAT run 2026-11-05-14 — Story 5.8, five cases

Story 5.8 (Silver PRs wait for the User) on the Tart VM. Headless (`tart-box start`); no `cua-vm` call,
no desktop step, no real Claude turn. Cases ran in order, each with its own `start-harness.sh fresh`,
and each cleaned up with `stop-harness.sh` even when it failed.

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, `192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, user `admin` |
| Guest checkout | `/Users/admin/celestia-factory` (no `.git`: the rsync excludes it; `PROJECT_ROOT` was exported by hand) |
| Host repo | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `e9465eaf244d48a679152252b3c6c1b0e89df4a2` |
| Sync point | host working tree, not HEAD: 34 changed paths sat on top of `e9465ea`; `rsync -a --delete` (excludes `.git`, `_input`, caches, `.factory-runtime`) ran before the run, and `rsync -a --delete --dry-run --itemize-changes` before the first case listed no difference |
| Case material | sha256 `d5afb89a…` (01), `b20a6d61…` (02), `acee2ab4…` (03), `8b69bc15…` (04), `e280ca3c…` (05); identical on host and guest |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, scratch origin `/tmp/cfuat-37/origin.git` |
| Mode | headless; `cua-vm` not used |
| Runner | one bash process per case, so `SESSION_PID` (`$$`) is the pid `write-session.py` registered |

## Result

| TC | Result | Checks | Cause of the failure |
| --- | --- | --- | --- |
| TC-5.8-01 | FAIL | 3/10 | case material: the seeded `gh-state.json` `pr` has no `title`, and the stand-in answers `gh pr view --json …,title` without that key; the grade refuses `CF502` `gh answered no readable title` |
| TC-5.8-02 | FAIL | 7/9 | case material: the plan gives Story `5-9` `depends_on: ["5-8"]`, so the claim from `parked` refuses `CF413` and no Dev session starts |
| TC-5.8-03 | FAIL | 1/9 | case material: the loop's state commit removes the hand-seeded `runs/5-8/*.jsonl`, because the runner's in-memory write journal never sees the case's `write-journal.txt` append |
| TC-5.8-04 | FAIL | 9/10 | case material: the seed writes one `grading → parked` row, so the log reads three moves; the verify expects the two merge moves alone. The Given also fails to write the `5-9` spec (no `mkdir -p` after the `origin/staging` checkout) |
| TC-5.8-05 | PASS | 9/9 | — |

Counts for Story 5.8: 1 PASS, 4 FAIL. **No product defect found.** Every failure is in the case's
given material or in the shared stand-in, not in the Factory's behaviour.

## Failures

### TC-5.8-01 — the grade refuses `CF502`

`tc-5801-grade.json`:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"request_record_id": "01a1a905-7320-7592-835b-91c89c2b2c91", "state": "accepted", "code": "CF502"}}
```

`tc-5801-grades.json` holds no record, so `celestia records tail --record grades --story-id 5-8 --n 1`
printed `{"records": []}` and the first verify raised `IndexError: list index out of range`.
`tc-5801-comments.txt` reads `comments 0`; the second grade answers `ok` and the PR still holds
`comments 0`.

Reproduced alone against the same seed. The stand-in's answer lacks `title`:

```
$ gh pr view 51 --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title
{"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": "59fcaaf9…", "headRefName": "story/5-8-silver", "baseRefName": "staging", "state": "OPEN", "mergedAt": null, "comments": [], "reviews": []}
```

and `requests.jsonl` holds `CF502 | gh answered no readable title` (`evidence/tc-5801-refusal.txt`).
`runtime/celestia/shared/api/impl/github_gh_api.py:206` reads `_text(answer, "title")`, and
`fake-gh.py:109` `_pull_view` sets defaults for every field but `title`. TC-5.8-04 seeds `title`, so
the same stand-in answers it.

### TC-5.8-02 — the claim of `5-9` refuses `CF413`

`tc-5802-claim.json`:

```json
{"status": "refused", "code": "CF413", "message": "`depends_on`: Story 5-8 is not `done` yet; claim this Story after its merge"}
```

`tc-5802-dev-story.txt` reads `[]`, so no Dev session names `5-9`. The park half passed: `tc-5802-park.json`
`ok`, `tc-5802-facts.txt` `moves [('reviewing', 'grading'), ('grading', 'parked')]`,
`review_cycle 0 lab_loop 0`, `parked [True]`, and the worktree still reads `story/5-8-silver`.
The plan the case writes gives `5-9` `depends_on: ["5-8"]`, and
`runtime/celestia/shared/domain/rules/can_claim.py:80` refuses an open dependency. The AC the case
cites ("the Lab claims the next ready Story") is not in Story 5.8's acceptance criteria in
`epics.md:1626-1635`.

### TC-5.8-03 — the loop removes the seeded run and grade

`tc-5803-items.txt` and every verify printed nothing or `0`; `tc-5803-cursor.txt` holds `[]`, and
`gh-calls.jsonl` names `pr list` four times and never `pr view 51 --json reviews`. The seeded files
are gone before the loop reads them. Measured on the same seed: `runs/5-8` holds `grades.jsonl
state.jsonl` at 20 s, 40 s and 60 s, and nothing from 80 s on. The runner logs the reason:

```
2026-11-05 00:34:22,589 WARNING celestia.modules.publishing.usecases.commit_state_usecase: rejected a change the runner did not write: .factory/runs/5-8/state.jsonl (kept as .factory/archive/rejected/20261105T003422587579Z/.factory/runs/5-8/state.jsonl)
```

`evidence/tc-5803-rejection.txt` holds that line and the `grades.jsonl` one. The case appends the two
paths to `registry/write-journal.txt`, but `runtime/celestia/shared/files/repositories/file_write_journal.py:43`
`_loaded()` caches the path set in the runner's memory, and the file was already loaded by the warm-up
loop's commit, so the append never reaches it. A record the runner writes itself is journaled in
memory and survives.

### TC-5.8-04 — the move list carries the seeded `grading → parked`

`tc-5804-facts.txt`:

```
merges 1
check factory/graded True silver
state [('grading', 'parked'), ('parked', 'merging'), ('merging', 'merged')]
```

so `grep -c "state \[('parked', 'merging'), ('merging', 'merged')\]"` prints `0`. Everything else held:
`decision.recorded silver-pr 51 40`, merge `ok True`, `merges 1`, `check factory/graded True silver`,
and the PR 52 merge refused `CF401` — `PR 52 is silver at a0e7e04c951a; a Silver merge needs the User's
`silver-pr` Decision Record for PR 52 at that SHA` — with `merges 1` and `check_runs 1` unchanged.

The case's own given wrote one `grading → parked` row, so three moves is the correct log. The given also
failed at its second branch:

```
/tmp/tc5804.sh: line 31: /tmp/cfuat-37/scratch-5804/.ai-aftifacts/implementation-artifacts/spec-5-9-silver.md: No such file or directory
```

because `git checkout -q origin/staging` leaves a tree with no `.ai-aftifacts/implementation-artifacts`
and the `mkdir -p` sits above the first branch only. `SHA_59` is therefore the head of `staging`.

## TC-5.8-05 — what passed

`celestia handover write`, `celestia run set` to `claimed` and `celestia comment` all answer `ok`;
`tc-5805-facts.txt` reads `moves [('grading', 'parked'), ('parked', 'claimed')]`, `review_cycle 1`,
`comment **[Domain Keeper · Delivery Manager]** https://github.com/acme/uat37/pull/51#issuecomment-3001`,
and the posted body carries `factory-agent=delivery-manager`.

## State left behind

`stop-harness.sh` ran after every case: `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37`
process runs, and the private tmux server `-L celestia` reports no server. One other runner
(`--home /Users/admin/.celestia/bmad-labs-celestia-factory-test`, pid 442) was already on the guest before
this run; it is not part of the harness and was left alone. The VM stays up, as asked. Nothing on the host
was committed.
