# Story 4.11 UAT run 2026-11-04-14

The Delivery Manager health check every 15 minutes. Four cases: three run, one BLOCKED. One harness home per
case, run in order.

## Environment

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, macOS 15.7.7 (24G720), arm64, `Manageds-Virtual-Machine.local`, user `admin` |
| Checkout | `/Users/admin/celestia-factory` (rsync copy; `.git` excluded) |
| `PROJECT_ROOT` | `/Users/admin/celestia-factory` |
| `RUN_DIR` | `/tmp/cfuat-run/2026-11-04-14` |
| Host SHA | `aa92f3a191b8386a04e8eaf45d65c256c2be3b62` — "merge: Story 4.10, shared Agents see Lab work" |
| Sync point | host working tree **with the uncommitted Story 4.11 changes** (not the bare SHA). `shasum -a 256` matched host and guest for `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py`, `runtime/celestia/shared/domain/rules/health_digest.py` and `runtime/celestia/apps/runner_app.py` before case 01 |
| Mode | headless. No desktop step: every assertion reads a record, a file, a tmux list or a CLI answer |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, rebuilt `fresh` for each case |
| Deploy | `registry/runtime.json` sha `3f0d14bf16eae6d3fd72c7294ec26a3a6073aa87`, carries `run_health_digest_usecase.py` (case 01 precondition, `exit=0`) |

## Results

| Case | Result | Checks | Evidence | Notes |
| --- | --- | --- | --- | --- |
| TC-4.11-01 The digest names a stale claim | PASS | 8/8 | `evidence/tc-4111-*` | 2 digests, newest `ok:false` with `stale-claim 4-11`; one `health` item whose `ref` is that digest id; one wake line |
| TC-4.11-02 A clean digest wakes nobody | PASS | 7/7 | `evidence/tc-4112-*` | 2 digests, newest `ok:true problems:[]`; no `health` item, no `delivery-manager.bell` file |
| TC-4.11-03 A health problem reaches the digest | PASS | 7/7 | `evidence/tc-4113-*` | 2 digests, newest `health-problem sync:main-staging`; one item, one wake; `registry/health.json` still holds `sync:main-staging` |
| TC-4.11-04 A sleep does not age the digest | BLOCKED | — | — | the guest cannot sleep: `pmset sleepnow` is refused in `factory-lab` and `tart suspend` comes back as a cold boot (`AGENTS.md` §15 "Known limits") |

Counts: 3 cases run, 3 PASS, 0 product defects, 0 case defects, 1 BLOCKED.

## Observed facts

Case 01, `evidence/tc-4111-health-after.jsonl:2`:

```
{"time":"2026-11-04T05:50:25.821Z",...,"kind":"health.digest",...,"ok":false,"problems":[{"check":"stale-claim","subject":"4-11","detail":"claimed 36 minutes ago with no live Dev Agent session"}]}
```

`evidence/tc-4111-dm-inbox.jsonl:1` names that digest:
`"item":"health","ref":"01a1a51b-d046-728a-b06b-f653c79827f6"`. The bell holds one
`[factory-wake id=w-1] New work is waiting.` line (`evidence/tc-4111-dm-bell.txt`).

Case 02, `evidence/tc-4112-health-after.jsonl:2`:
`{"time":"2026-11-04T05:53:19.932Z",...,"ok":true,"problems":[]}`. No
`tc-4112-dm-inbox.jsonl` and no `tc-4112-dm-bell.txt` exist, so the Delivery Manager got nothing.

Case 03, `evidence/tc-4113-health-after.jsonl:2`:
`{"ok":false,"problems":[{"check":"health-problem","subject":"sync:main-staging","detail":"main does not merge into staging; CF609"}]}`.
`evidence/tc-4113-health-json-after.json` still holds `"key": "sync:main-staging"`, so the digest reports
and closes nothing.

## Failures

No product defect. No case defect.

## State left behind

The harness home `/tmp/cfuat-37`, the harness runner and the private tmux server `-L celestia` were removed
after each case (`home_removed=0`, `no_runner`, `no server running`). The VM stays running for the next run.
The product-repo runner on `/Users/admin/.celestia/bmad-labs-celestia-factory-test` was already running
before case 01 and was not started by this run; it was left alone.
