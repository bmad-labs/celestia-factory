# Run 2026-11-10-03 — health problem aging

Case: `TC-1.22-01` — a stale health problem becomes history.  Verdict: **PASS**.

## Setup

- `factory-lab`, product `bmad-labs/celestia-factory-test` at `7172fa0`, runtime `e892df7a` deployed and the runner restarted on it (`clocks.archive-stale-health` present).
- Seeded `registry/health.json` with one problem, `key: uat:stale`, `since` = now − 48 h.

## Observation

After one `loop` tick:

```
health.json   -> {"problems": [], "updated_at": "2026-11-10T04:05:17.284093+00:00"}
archive file  -> archive/health-problems/2026-11-10.jsonl
                 {"key":"uat:stale","message":"seeded stale problem",
                  "since":"2026-11-08T04:04:41.706142+00:00",
                  "archived_at":"2026-11-10T04:05:17.282513+00:00"}
```

The live snapshot is empty; the archive keeps the whole problem with its original `since` and the time it
was archived.

## Notes

- The first two attempts proved the runtime matters: the runner kept `04d53993` (pre-fix) until it was
  stopped and restarted, and a start from a shell without the login `PATH` failed with `uv is missing`.
  Both are harness facts, not product faults.
- Factory stopped and VM stopped after the run.
