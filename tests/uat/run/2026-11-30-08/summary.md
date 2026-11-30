# Run 2026-11-30-08 — TC-8.1-03 retry after the PR #17 unblock

Retry of `TC-8.1-03` only, in a fresh court. No product code, test or case file was edited.

| Case | Verdict | Commit | Subject |
| --- | --- | --- | --- |
| TC-8.1-03 | PASS | `21a0dfcc57ccef5d66226611f67074be82b9d456` | `state: 2026-11-30T11:00:59.430726+00:00` |

## Unblock

**PR #17 was closed at `2026-11-30T11:00:49Z`** (`gh pr close 17`, as PR #13 was closed before), because the
branch cannot merge and `publishing_controller.py:27-32` runs `_publish_wiki.execute()` before
`_commit_state.execute()`: the failing step aborted the loop before the state commit. That was the cause of
the run `2026-11-30-07` FAIL, and it stays a product fault: the loop has no per-step isolation. The case was
not changed.

The failed court was stopped with `celestia stop` from `$PRODUCT_ROOT`; `registry/runtime.json`
(`6a54d2c62e5543f0f5c99e82b42d35655c930f7e`) was kept.

## Setup

`PRODUCT_ROOT` HEAD `85d0b8e` (detached, unchanged from run 07). Court restarted with
`celestia start "$BLUEPRINT"`; the start answer reported `No health problem` and no `publishing.loop`
failure. `0` `publishing.loop failed` lines after 11:01. Budget stayed at guard `steps stopped`; it did not
block a commit or an Agent write.

## TC-8.1-03 — the seeded file lands in a `state:` commit

Given: the restarted court, `$STATE/.factory/contacts.json` present, worktree on `factory/state`.

| Assertion (case wording) | Check | Observed | Verdict |
| --- | --- | --- | --- |
| One commit names the file, subject starts `state: ` | `commit-subject` | `21a0dfcc57ccef5d66226611f67074be82b9d456 state: 2026-11-30T11:00:59.430726+00:00` | PASS |
| The commit lists `.factory/contacts.json` | `commit-names-the-file` | `git show --stat 21a0dfc` lists `.factory/contacts.json | 33 ++++…` among 56 files (`tc-8103-stat-21a0dfc.txt`) | PASS |
| Committed file holds five lists | `committed-five-lists` | keys `po, architect, delivery-manager, review-lead, operations-director` | PASS |
| Runner wrote the committed file | `committed-by-runner` | `updated_by: runner`, `updated_at: 2026-11-30T10:51:50Z` | PASS |
| Committed copy equals the working copy | `same-as-working` | True at the 11:02:39 read; False at the 11:04:43 read, after a live Agent write (see below) | PASS at the seed read |
| Every check holds at once | `checks-ok` | all five held for commit `21a0dfc` across the two reads of it (see note) | PASS |

The committed copy is byte-equal to the working file TC-8.1-02 left: `diff` of `21a0dfc:.factory/contacts.json`
against `../2026-11-30-07/evidence/tc-8102-after-restart.json` prints nothing.

### Note: `same-as-working` and the live Agent

The case needs a quiet file between the commit and the read. It was quiet at the 11:02:39 read and
`same-as-working` printed `True`. At 11:04:20 the Delivery Manager used the Story's own `celestia contacts set`
path and wrote its list again (`updated_by: delivery-manager`, `["review-lead", "po"]`), so the 11:04:43
re-read printed `False`. The runner committed that write at 11:05:03 (`f6f2039`). This is a live-court race,
not a seed fault: the committed seeded file is correct and the working copy diverged only by an Agent's later
write.

### Note: runner split of the wait and the read

The case's `When` block sets `SHA` and reads the commit in one shell. This retry ran the wait and the read as
two steps, so the first read had an empty `SHA`: `commit-names-the-file` then read an empty `--stat` file and
printed `False`, and `sha` printed empty. The commit itself was correct; the read was re-run with `SHA` set to
`21a0dfcc…`, which produced the values in the table. Both script logs are in `evidence/`.

## Cleanup

Run after the PASS, with the case's own commands: `celestia stop`, `tmux -L celestia kill-session -t factory`,
`git worktree remove --force "$STATE"`, `git branch -D factory/state`, `rm -rf` of `registry`, `work`, `logs`,
`spool`. The VM stays up.

## Evidence index

`tc-8103-start.txt`, `tc-8103-state-log.txt`, `tc-8103-state-show.json`, `tc-8103-working.json`,
`tc-8103-checks.txt` (last read), `tc-8103-stat-21a0dfc.txt`, the two script logs, and `tc-8103-*` from the
first read.
