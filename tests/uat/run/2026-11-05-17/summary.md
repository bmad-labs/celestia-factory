# UAT run 2026-11-05-17 — Story 5.9, four cases

Run headless on the Tart VM `factory-lab` (192.168.64.50); no `cua-vm` call, no desktop step. Each case
ran in one bash process (so `SESSION_PID=$$` is the pid the case registered), with `start-harness.sh fresh`
before it, then the case's own blocks and its inline `verify:` commands in document order, then
`stop-harness.sh`. Guest checkout `/Users/admin/celestia-factory`; host working tree `6d99f40` plus 40
changed paths, synced byte-identical (`shasum` on `grade_readiness_usecase.py`, `readiness_grade.py`,
`setup.py`). Case docs sha256-16: `712c007a13618f6c`, `a4a0354958c19f6f`, `4c02488f34b4ec06`,
`8da51c150ae3ca04`.

## Result

| Case | Result | Checks (observed) | Evidence |
| --- | --- | --- | --- |
| TC-5.9-01 | FAIL | 2/9 — `deployed_exit=0`→1, pre-tick merge→0; then `readiness.jsonl` **missing**, merge 0/1, gold 0/1, previous 0/1, merge_pr 0/1, failed 0/1, sha 0/1 | `evidence/tc-5901/` |
| TC-5.9-02 | FAIL | 1/10 — `deployed_exit=0`→1; `records` empty, silver 0/1, previous 0/1, merge_pr 0/1, failed 0/1, notice 0/1, `to` 0/1, both sentences 0/1, ref IndexError | `evidence/tc-5902/` |
| TC-5.9-03 | FAIL | 3/10 — deployed 1, silver seed 1, `start grade gold` 1, `merge grade silver` 1; `records 3`→`records 2`, `merge grade gold` 0/1, previous 0/1, merge_pr 0/1, fix_story_id 0/1, failed 0/1 | `evidence/tc-5903/` |
| TC-5.9-04 | FAIL | 2/7 — deployed 1, pre-tick merge 0; then `readiness.jsonl` **missing**, merge 0/1, id 0/1, second loop merge 0/1, total 0/1, lookups `3`≠1 | `evidence/tc-5904/` |

## Failures

**TC-5.9-01 — the seed is archived before the loop reads it.** Expected one merge grade `gold` at the
settled tip. Observed `tc-5901-early.txt`:

```
FileNotFoundError: '/tmp/cfuat-37/home/gate/state/.factory/grades/readiness.jsonl'
```

`runner.log:26` names the cause: `rejected a change the runner did not write:
.factory/grades/readiness.jsonl (kept as .factory/archive/rejected/20261105T133736607775Z/…)`. The case
appends the path to `registry/write-journal.txt`, but `file_write_journal.py:43` `_loaded()` caches the set
in the runner's memory, so the append never reaches it.

**TC-5.9-02 — same loss, plus no notice.** Expected `grade silver`, `previous gold`, `merge_pr 62`,
`failed holdouts-on-staging`, one `notice` to the DM. Observed `tc-5902-readiness.json` `{"records": []}`
and `tc-5902-items.txt` `FileNotFoundError: …/agents/delivery-manager/inbox.jsonl`. `runner.log`
13:47:01Z rejects both `grades/readiness.jsonl` and `grades/staging-holdouts.jsonl`.

**TC-5.9-03 — no rise is ever written.** Expected 3 records with a `gold` rise naming `fix_story_id 5-9-fix`.
Observed `tc-5903-fields.txt` `records 2` (the two Given seeds). Two causes: the wait loop watches
`trigger == merge` at 1, which the Given's own silver seed already satisfies, so the read precedes any tick;
and, measured for 200 s with the seeds visible and no rejection (`evidence/diag/`), the log still holds
`rows 2 merge 1`. The loop does read the tip's PR each tick (`gh-calls.jsonl`), the stand-in answers
`[{"number": 63}]` (`evidence/diag/commit-pulls-answer.txt`), and `github_gh_api.py:681` needs
`base.ref == "staging"` and `merged_at`; `_merged_into_staging({"number": 63})` → `(None, None)`, so
`pull_for_commit` answers None and the loop writes nothing.

**TC-5.9-04 — same loss; the PR is read on every tick.** Expected `merge 1`, `total 2`, one lookup.
Observed missing `readiness.jsonl` and `tc-5904-lookups.txt` `3`. `runner.log` 13:56:02Z rejects both
seeded files.

## Not observed

No case reached the writer, so the grade value, the `previous`/`merge_pr` fields, the DM notice text and
`fix_story_id` are unverified on this build. The VM stayed up; `stop-harness.sh` ran after every case
(`/tmp/cfuat-37` gone, no harness runner, tmux `-L celestia` has no server). Nothing on the host was changed
except this run folder.

## Verdict

All four cases FAIL on their own given material: the seeded `commit_pulls` entry and the hand-appended write
journal cannot produce a merge grade, so Story 5.9's grading path is not proven by this run.
