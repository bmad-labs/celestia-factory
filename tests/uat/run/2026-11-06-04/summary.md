# TC-6.1-02 — The report is plain, complete and free of Factory detail

**Runner**: subagent. **VM**: `factory-lab` (192.168.64.50), already running on arrival, left running.
**Guest**: `PROJECT_ROOT=/Users/admin/celestia-factory`, `RUN_DIR=/Users/admin/uat-6107/tc-6102`.
**Harness**: `start-harness.sh fresh`, then `env.sh`, then `stop-harness.sh` after.
All case blocks ran in order in one `bash -s` (`run-tc-6102.sh`, output in `run-output.txt`).
**Verdict**: PASS — 15 / 15 checks. Issue `ok`, CF000, issue 60.

## Preconditions

| Check | Expected | Observed |
| --- | --- | --- |
| `test ! -e /tmp/cfuat-37; echo $?` | `0` | `0` |
| `grep -c 'deployed_exit=0'` harness log | `1` | `1` |

Harness log also printed `socket_exit=0`, `cursor_exit=0`, `main=e393aec…`.

## Checks

| Check | Expected | Observed |
| --- | --- | --- |
| issue status | `ok` | `ok` (issue 60) |
| `signature True` | 1 | 1 |
| `signature_once True` | 1 | 1 |
| `opening_heading False` | 1 | 1 |
| `opening_sentence True` | 1 | 1 |
| `opening_sha True` | 1 | 1 |
| `headings` `## What was built｜## How to try it on staging｜## What to check` | 1 | 1 (same order) |
| `run_states none` | 1 | 1 |
| `lab_names False` | 1 | 1 |
| `record_ids False` | 1 | 1 |
| `celestia_calls False` | 1 | 1 |
| `skill_shape True` | 1 | 1 |
| `skill_forbids True` | 1 | 1 |
| `skill_sha True` | 1 | 1 |
| `skill_sm9 True` | 1 | 1 |

## Observation (stand-in `gh` state, `evidence/tc-6102-gh-state.json`)

```
1  '**[Domain Keeper · Delivery Manager]**'
2  ''
3  'The login screen now works on staging at `56c274e`.'
4  ''
5  '## What was built'
...
14 '- A wrong password shows an error under the field.'
```

`tc-6102-short.txt` = `56c274e`; `gh-calls.jsonl` shows the push target `56c274e2fae6…`, so the opening
sentence names the real tip. One issue, title "The login screen is ready to try", labels
`['factory:release']`, assignee `octocat`, one `issue create` call, no run state, Lab name, record id or
`celestia` command in the body.

## Notes

- **Case sha mismatch**: stated `c87ec87a…`; observed `0e43f2bc1e3df92d…` on host and guest (identical
  bytes). Ran the file as it stands — it carries the signature-skip fix that run 2026-11-06-03 missed.
- Cleanup: `/tmp/cfuat-37` gone, no runner process.
- VM left running because it was not started by this run.

Evidence: `evidence/` (harness log, issue answer, body checks, gh state, gh call log, skill copy).
