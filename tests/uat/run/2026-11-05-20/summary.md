# TC-5.9-03 — the fix merge names the fix Story

**Verdict: BLOCKED.** The case seeds `story_id: "5-9-fix"`. That is not a legal Factory Story id per
`06-data-modeling/_common.schema.json:32` (`^([1-9][0-9]*-[1-9][0-9]*|[a-z0-9][a-z0-9-]*\.[A-Za-z0-9][A-Za-z0-9._-]*)$`)
and AD-6 (`designs/README.md:61`, `<epic>-<story>` or `<slug>.<id>`). The product rejected its own rise
at append time, so the rise never landed. The case cannot pass as written.

Run: 2026-11-05T15:08:06Z → 15:12:35Z on `factory-lab`, headless. `stop-harness.sh` ran, VM stopped.

## Checks

| Check | Command | Expected | Observed |
| --- | --- | --- | --- |
| runner deployed | `grep -c deployed_exit=0` | 1 | 1 |
| runner restarted | `grep -c socket_exit=0` | 1 | 1 |
| one silver drop | count `grade == silver` | 1 | 1 |
| DM holds drop notice | count `runner:readiness-drop:222…` | 1 | 1 |
| both + start read back | `^records 3$` | 1 | **0** (`records 2`) |
| start gold | `^trigger start grade gold$` | 1 | 1 |
| silver drop | `^trigger merge grade silver$` | 1 | 1 |
| gold rise | `^trigger merge grade gold$` | 1 | **0** |
| rise previous | `^previous silver$` | 1 | **0** (`previous gold`) |
| rise merge | `^merge_pr 63$` | 1 | **0** (`merge_pr 62`) |
| rise fix Story | `^fix_story_id 5-9-fix$` | 1 | **0** (`fix_story_id None`) |
| rise clean | `^failed none$` | 1 | **0** (`failed holdouts-on-staging`) |

## Expected vs observed

Expected `fix_story_id 5-9-fix`; observed no third record. `runner.log:53`:

```
FactoryError: grade.readiness fix_story_id: '5-9-fix' does not match
'^([1-9][0-9]*-[1-9][0-9]*|[a-z0-9][a-z0-9-]*\.[A-Za-z0-9][A-Za-z0-9._-]*)$'
```

`_fix_story` did its work: `gh api repos/acme/uat37/commits/bf4d7a3…/pulls` was called each loop and
returned PR 63, and the merged run record for `5-9-fix` was read. `_write` then built the record with
`fix_story_id='5-9-fix'`, and `jsonl_record_repository._validate` refused it
(`grade_readiness_usecase.py:406` → `jsonl_record_repository.py:133`). The timer entry raised, so the
rise was lost. This repeated on every 60 s tick (15:10, 15:11, 15:12, 15:13, 15:14).

## Secondary finding (not this verdict)

The use case's unit tests assert the same illegal ids — `test_grade_readiness_usecase.py:351`
(`"5-9-fix"`), `:935`, `:967`, `:1065`. They pass on the in-memory fake, which does no schema check, so
the real repository's rejection is never exercised. The case author most likely copied the id from
there. Two things to decide: which legal id the fix Story carries (e.g. `5-9` or `epic-5.fix-1`), and
whether a rejected rise should degrade instead of raising out of the timer.

## Evidence (`evidence/`)

`tc-5903-harness.txt`, `tc-5903-restart.txt`, `tc-5903-script.log`, `tc-5903-fields.txt`,
`tc-5903-readiness.json`, `tc-5903-validate-error.txt`, `runner.log`, `gh-calls.jsonl`,
`tc-5903-tip.txt`, `tc-5903-cleanup.txt`, `tc-5903-preharness.txt`, `tc-5903-session.txt`,
`tc-5903-start.txt`.

## Notes

- Case file sha256 on host and guest is `79bfdd11…`; the dispatch said `123d103c…`. Both copies match,
  so the file I ran is the one the guest holds.
- Preconditions held: `test ! -e /tmp/cfuat-37` → 0 before the run.
- Unobserved: whether a legal fix Story id makes the rise pass. Not run — that is a different case.
- `runner.log` also shows `tmux list-windows failed` each tick: the harness VM has no attached tmux
  client. Unrelated to this case's checks.
