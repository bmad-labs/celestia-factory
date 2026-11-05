# UAT run 2026-11-06-03 — Story 6.1 Release report

**Runner**: subagent. **VM**: `factory-lab` (192.168.64.50), synced from host before the run.
**Guest**: `PROJECT_ROOT=/Users/admin/celestia-factory`, per-case `RUN_DIR=/Users/admin/uat-6106/<case>`.
**Harness**: `tests/uat/harness/story-3-7/` — `start-harness.sh fresh` + `env.sh` before each case,
`stop-harness.sh` after each. Each case's bash blocks ran in order in one `bash -s`.
**No product code and no case file was edited.** VM stopped at the end of the run.

## Result

| Case | Verdict | Checks |
| --- | --- | --- |
| TC-6.1-01 A ready unit becomes one Release report | **PASS** | 15 / 15 |
| TC-6.1-02 The report is plain, complete and free of Factory detail | **FAIL** | 11 / 13 |
| TC-6.1-03 A second loop writes no second item | **PASS** | 5 / 5 |

## TC-6.1-01 — PASS

Observed (evidence `evidence/TC-6.1-01/`):

| Check | Expected | Observed |
| --- | --- | --- |
| `deployed_exit=0` | 1 | 1 |
| staging plan `id: 6-` | 2 | 2 |
| `spec-6-1-login.md` `status: 'done'` | 1 | 1 |
| notice items in DM inbox | 1 | 1 |
| notice request id | `runner:release:epic-6:2` | `runner:release:epic-6:2` |
| notice `ref` | `.ai-aftifacts/planning-artifacts/epics.md` | same |
| notice summary names unit + tip | `epic-6`, `9051c1b` | `Every Story of epic-6 is done on staging at 9051c1b; read … and open the Release report.` |
| doorbell lines | 1 | 1 |
| `celestia issue open` answer | `ok 60` | `ok 60` (issue 60) |
| issues / `issue create` calls | 1 / 1 | 1 / 1 |
| labels | `factory:release` | `factory:release` |
| assignee | `octocat` | `octocat` |

## TC-6.1-02 — FAIL

11 checks pass: issue `ok`; `opening_heading False`; `headings ## What was built|## How to try it on
staging|## What to check`; `run_states none`; `lab_names False`; `record_ids False`;
`celestia_calls False`; `skill_shape True`; `skill_forbids True`; `skill_sha True`; `skill_sm9 True`.

Two checks fail. Stored issue body, read from the stand-in `gh` state (`evidence/TC-6.1-02b/tc-6102-gh-state.json`):

```
1  '**[Domain Keeper · Delivery Manager]**'
2  ''
3  'The login screen now works on staging at `47ce03b`.'
4  ''
5  '## What was built'
```

| Check | Expected | Observed |
| --- | --- | --- |
| first non-empty line ends with `.` | `opening_sentence True` | `opening_sentence False` — line 1 ends `]` |
| first non-empty line names the tip SHA | `opening_sha True` | `opening_sha False` — SHA `47ce03b` is on line 3 |

Cause: `celestia issue open` prefixes every Agent body with the signature line. That is the design:
`designs/04-egress-api/github.md:22` — "every Agent body starts with `**[<display name> · <Role>]**`" —
implemented at `runtime/celestia/shared/domain/rules/github_writes.py:61`. The case reads `lines[0]` of
the stored body, so it tests the signature line, not the DM's opening sentence.

The product matches the design. The two checks are written against the body as sent, not as stored.
The case needs the sentence check to start after the signature line. Fix is a case change, not a code change.

Ran twice (`evidence/TC-6.1-02/`, `evidence/TC-6.1-02b/`, second run also saves `gh-state.json`).
Same result both times.

## TC-6.1-03 — PASS

Observed (evidence `evidence/TC-6.1-03/`):

| Check | Expected | Observed |
| --- | --- | --- |
| `deployed_exit=0` | 1 | 1 |
| notices after first 60 s loop | 1 | 1 |
| first request id | `runner:release:epic-6:1` | `runner:release:epic-6:1` |
| notices after a second loop (75 s later) | 1 | 1 |
| ids after the second loop | `runner:release:epic-6:1` | `runner:release:epic-6:1` |
| `issue create` calls | 0 | 0 |

## State left behind

Both PASS cases cleaned up: `/tmp/cfuat-37` absent, no harness runner process, no `-L celestia` tmux
server. Case 03's `stop-harness.sh` ran last, then the VM stopped.
