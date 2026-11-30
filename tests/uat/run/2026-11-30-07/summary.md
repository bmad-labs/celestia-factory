# Run 2026-11-30-07 — Story 8.1 recovery

Recreates the observation the destroyed folder `tests/uat/run/2026-11-29-05/` held. Runs the three Story
8.1 cases, in order, on the VM `factory-lab` (headless). No product code, test or case file was edited.

| Case | Verdict | Key numbers |
| --- | --- | --- |
| TC-8.1-01 | PASS | seeded at `2026-11-30T10:47:04.90Z`, first `session.started` `10:47:08.895Z` (3.99 s later), 5 Roles × 4 contacts, 0 transcript hits, 0 pane hits |
| TC-8.1-02 | PASS | DM list `["review-lead"]` equal before stop, after stop and after restart; 4 Roles added; `updated_by: runner` |
| TC-8.1-03 | FAIL | no commit names `.factory/contacts.json` after 302 s; state HEAD stays `3d42610 factory state`; `.factory/` untracked; `publishing.loop` failed 10 times |

## Environment

| Fact | Value |
| --- | --- |
| Deployed runtime (`registry/runtime.json`) | `6a54d2c62e5543f0f5c99e82b42d35655c930f7e`, deployed `2026-11-30T10:34:06Z` |
| Seed in deployed `start_factory_usecase.py` | `SeedContactsCommand` imported (line 25) and executed (line 150) |
| `PRODUCT_ROOT` HEAD | `85d0b8e` detached (`chore: deploy the auth before start and drop bytecode`), 0 modified files; not on `staging`, as the dispatch note said. `origin/main` = `3d30dbd` |
| Budget | `101 %` at case 2 stop, `103 %` at case 3 read, guard `steps stopped` |
| Pre-existing health problem | Wiki publish PR `#17` is not mergeable; `publishing.loop` fails with `CF401` |
| Court | 5 sessions idle after case 2 restart; left running because case 3 failed |

## Method note

1. Case 1 was first launched as two separate shells (Given, then When). The When block only re-exports
   `PROJECT_ROOT RUN_DIR PRODUCT_ROOT BLUEPRINT STATE CELESTIA`, so `$CELESTIA` was empty and the start
   never ran (`line 3: : command not found`). That attempt was killed 15 s in, before any session started.
2. Case 1 was then rerun from its Given block with all blocks of a case in one shell, as the case text
   implies. The reset is idempotent. All evidence files come from that rerun.
3. Cases 2 and 3 ran the same way: one shell per case, blocks concatenated in order.

## TC-8.1-01 — a fresh court has `contacts.json` before the first turn

Given: `celestia stop`, tmux session killed, runner killed, state worktree and `factory/state` removed on
the clone and on `origin`, `registry/*` state files removed, `registry/runtime.json` kept
(`sha 6a54d2c6…`). `test ! -e "$STATE/.factory/contacts.json"` held before the start.

| Assertion (case wording) | Check | Observed | Verdict |
| --- | --- | --- | --- |
| File exists before first `session.started` | `contacts-first`, `contact-before-first-turn` | `contacts-mtime 1796035624.9007015` = `10:47:04.900Z`; `po` first at `10:47:08.895Z`, last `operations-director` at `10:47:09.948Z` | PASS |
| Five started ids, four contacts each | `keys-five`, `four-contacts-each` | keys `po, architect, delivery-manager, review-lead, operations-director`; each list length 4 | PASS |
| No Agent lists itself | `no-self` | True | PASS |
| `updated_by` is `runner` | `updated-by` | `runner` | PASS |
| Rule sees the failure and the reassurance | `rule-selfcheck` | `true-missing True expected True`, `true-missing-with-exists True expected True`, `benign-present False expected False`, `benign-names-the-file False expected False`, `selfcheck-ok True` | PASS |
| No Agent reports the file missing (transcripts) | `no-missing-in-transcripts` | 0 hits over the 5 session transcripts | PASS |
| No Agent reports the file missing (panes) | `no-missing-in-panes` | `panes 41 hits 0`; `tc-8101-missing-count.txt` = `0` | PASS |
| Every check holds at once | `checks-ok` | `checks-ok True` | PASS |

Note: the start answer carried the pre-existing `publishing.loop` `CF401` health problem and
`the Blueprint has no spec and no Holdout Scenarios`. Neither touches a Story 8.1 assertion.

## TC-8.1-02 — the Delivery Manager's list survives a restart

Given: the court of TC-8.1-01, file with the five seeded lists, DM pane from `registry/sessions.json`,
DM `idle`.

| Assertion (case wording) | Check | Observed | Verdict |
| --- | --- | --- | --- |
| DM's call answers `CF000` | `tc-8102-set.json` | `{"status": "ok", "code": "CF000", "message": "Done", "data": {"path": "contacts.json"}}` | PASS |
| File holds only the DM list after `contacts set` | `dm-list-before` | `{"delivery-manager": ["review-lead"]}`, `updated_by: delivery-manager` | PASS |
| DM list equal before stop, after stop, after restart | `dm-list-kept`, `stop-wrote-nothing` | before `["review-lead"]`; after stop `["review-lead"]`; after restart `["review-lead"]` | PASS |
| Restart adds the four Roles once | `four-added-once` | 5 keys, each of the other four length 4 | PASS |
| Restart marks the file `runner` | `runner-topped-up` | `updated_by: runner`, `updated_at: 2026-11-30T10:51:50Z` | PASS |
| Every check holds at once | `checks-ok` | `checks-ok True` | PASS |

Stop answer: `Stopped. No Agent runs.` / `Budget used today: 101 %. Guard on: steps stopped.`
Restart brought 5 sessions; wait met at attempt 1.

## TC-8.1-03 — the seeded file lands in a `state:` commit

Given: the court of TC-8.1-02, `$STATE/.factory/contacts.json` holds the five lists, worktree on
`factory/state`.

| Assertion (case wording) | Check | Observed | Verdict |
| --- | --- | --- | --- |
| One commit names the file, subject starts `state: ` | `commit-subject`, `commit-names-the-file` | `git log --format=%H -n 1 -- .factory/contacts.json` printed nothing; `tc-8103-state-log.txt` empty; `SHA` empty | FAIL |
| Committed file holds five lists, written by runner | `committed-five-lists`, `committed-by-runner` | no committed copy: `git show ':.factory/contacts.json'` answered `fatal: ambiguous argument`; the check script stopped with `IndexError: list index out of range` and `tc-8103-checks.txt` is empty | FAIL |
| Committed copy equals working copy | `same-as-working` | not evaluated: no commit to compare | FAIL |
| Every check holds at once | `checks-ok` | no line: script aborted | FAIL |

State at the failure (`tc-8103-failure.txt`):

```
## factory/state
?? .factory/
3d42610 factory state
```

The working file is correct (`updated_by: runner`, `updated_at: 10:51:50Z`, five lists). The commit is
what is absent.

Cause, from the runner log (`tc-8103-loop-errors.txt`, `runner.err.log`):

```
publishing.loop failed 10 times in a row
... publish_wiki_handler.py:169 in _merge -> GitHub did not merge Wiki publish PR 17 ...
```

`publishing_controller.py:27-32` runs the steps in this order:

```python
def loop(self) -> None:
    self._prepare_state.execute()
    self._publish_wiki.execute()
    self._sync_board.execute()
    self._commit_state.execute()
```

`_publish_wiki.execute()` raises on the unmergeable PR `#17`, so `_commit_state.execute()` never runs and
no `state:` commit happens. The last three failures are at `10:56:20`, `10:57:30`, `10:58:41`.

Two facts the case cannot separate: PR `#17` is a pre-existing environment fault, and the loop has no
per-step isolation, so one failing step stops all later steps. The case verdict is FAIL either way: the
observed file is not committed.

## Cleanup

None run. Case 3 FAILED, so its state is kept for investigation.

Still running on the VM: the court — 5 idle sessions under the launchd runner at `6a54d2c6…`, tmux server
`-L celestia`, state worktree `factory/state` at `3d42610` with `.factory/` untracked, budget guard on at
`103 %`.

## Evidence index

`evidence/` holds: `tc-8101-*` (start answer, contacts copy, mtimes, panes, transcripts, rule self-check,
checks), `tc-8102-*` (set answer and script, before/after-stop/after-restart copies, stop and start
answers, checks), `tc-8103-*` (state log, stat, show, working copy, checks, failure facts, loop errors),
and one script log per case. `run-case0N.sh` is the exact shell each case ran.
