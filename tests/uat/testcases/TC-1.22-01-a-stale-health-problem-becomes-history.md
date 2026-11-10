# TC-1.22-01 — a stale health problem becomes history

**Priority**: Medium  
**Design ref**: `tokens/` no; rule `health_age.stale`, `ArchiveStaleHealthUseCase`, `HEALTH_PROBLEM_TTL_HOURS`  
**Preconditions**: the Factory is deployed on `factory-lab` at a runtime that carries `clocks.archive-stale-health`; its runner answers `celestia status`.  
**Cleanup**: stop the Factory, remove the seeded problem, stop the VM.

## Given  
`registry/health.json` holds one problem whose `since` is two days old, and no other problem.  

## When  
The runner's `loop` runs once (60 s) with the new runtime.  

## Then  
`registry/health.json` holds no problem.  

## And  
`archive/health-problems/<local date>.jsonl` holds one line for that problem with `key`, `message`, `since` and `archived_at`.  

## Run `2026-11-10-03`

Commands: seed a `uat:stale` problem with `since` = now − 48 h, wait one loop, read both files.

Observed:

```
health.json      -> {"problems": [], "updated_at": "2026-11-10T04:05:17Z"}
archive file     -> {"key":"uat:stale","message":"seeded stale problem",
                     "since":"2026-11-08T04:04:41.706142+00:00",
                     "archived_at":"2026-11-10T04:05:17.282513+00:00"}
```

Verdict: **PASS**. The problem is gone from the live snapshot and kept, whole, in the archive.
