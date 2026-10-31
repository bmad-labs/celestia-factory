# TC-1.17-03: A runtime that fails its own config check never runs, and the problem is recorded

Proves Story 1.17 acceptance criterion 2: a runtime on `main` that does not converge is recorded in the
health list on every attempt, the old SHA keeps running, and no half-changed tree reaches an Agent.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-06`).

**Host / environment**: the same scratch home as TC-1.17-01, restarted, after `main` gained a
`.factory-runtime/config/factory.toml` whose required `budget_usd_per_day` is empty (`CF604`).

## Preconditions

- [ ] The old deploy `111e3e78…` runs (verify: `cat "$FACTORY_HOME/registry/runtime.json"`)
- [ ] `main`'s `.factory-runtime` is the bad tree `c9369875…` (verify: `git -C "$FACTORY_HOME/gate" rev-parse origin/main:.factory-runtime`)

---

### TC-1.17-03: Three failed loops keep the old runtime and record `runtime`

**Priority**: Critical
**Design Ref**: `01-project-structure/error-codes.md` CF604, CF608 "raised by start, deploy"; `01-project-structure/configuration.md` "The runner validates every file at `start` and at every deploy"

**Given** the old SHA `111e3e78…` runs and `main` holds an invalid runtime at `c9369875…`  
**When** the loop runs three times  
```bash
grep "was not deployed" "$RUN_DIR/evidence/tc-1703-failed-loops.log"
```  
**Then** each run refuses `CF604` naming `budget_usd_per_day`  
**And** `registry/runtime.json` still names `111e3e78…`, and `runtime/c9369875…` does not exist  
  — verify: `ls "$FACTORY_HOME/runtime"` prints the two good trees only  
**And** `registry/health.json` holds one problem keyed `runtime` that names the SHA and the reason  
  — verify: `python3 -c 'import json,sys; [print(p["key"], p["message"]) for p in json.load(open(sys.argv[1]))["problems"]]' "$FACTORY_HOME/registry/health.json"`  
**And** `celestia status` counts it for the User  
  — verify: `cd /tmp/cfuat-17/seed && FACTORY_HOME=/tmp/cfuat-17/home "$FACTORY_HOME/bin/celestia" status`
  prints `Budget used today: 0 %. 2 health problems.` (the second is TC-1.17-06's `restart`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-17
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-06/summary.md`.
