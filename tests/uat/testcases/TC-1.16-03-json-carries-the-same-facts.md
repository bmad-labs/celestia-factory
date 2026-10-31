# TC-1.16-03: `--json` carries the same facts as the summary

Proves Story 1.16 acceptance criterion 1's `--json` half on the real runner and the real CLI: a paused
Factory answers `state: paused`, and the data carries the same facts as the plain words — the Agents, the
budget share, the guard, the open health problems and the question count.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-05`).

**Host / environment**: the same scratch Factory as TC-1.16-01 and TC-1.16-02. Two health problems are
written to `registry/health.json`, which is the file the runner's parts add to; `celestia pause` is the
real CLI. No GitHub, no keychain, no product repo.

## Preconditions

- [ ] `$PROJECT_ROOT` and `$RUN_DIR/evidence/` exist (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] Two health problems are open (verify: `python3 -c 'import json,os; print(len(json.load(open(os.environ["FACTORY_HOME"]+"/registry/health.json"))["problems"]))'`
  prints `2`)

---

### TC-1.16-03: A paused Factory and the same facts as data

**Priority**: High
**Design Ref**: `03-ingress-api/user-control.md` "CLI rules" (`--json` prints the response object); `03-ingress-api/_api.json` `control.status`; `05-claude-code-integration/status-line.md` (budget percentage)

**Given** two open health problems, 92 % of today's budget spent with the claims guard on, and one Agent
held  
**When** the User runs `celestia pause`, then `celestia status --json`  
```bash
"$FACTORY_HOME/bin/celestia" pause > "$RUN_DIR/evidence/tc-1603-pause.txt" 2>&1
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-1603-status.txt" 2>&1
"$FACTORY_HOME/bin/celestia" status --json > "$RUN_DIR/evidence/tc-1603-status.json" 2>&1
```  
**Then** the first line says paused and keeps the Agent states  
  — verify: `head -1 "$RUN_DIR/evidence/tc-1603-status.txt"` prints `Paused. 3 working, 1 blocked, 1 held.`  
**And** the second line counts the health problems instead of naming them  
  — verify: `sed -n '2p' "$RUN_DIR/evidence/tc-1603-status.txt"` prints `Budget used today: 92 %. Guard on: claims stopped. 2 health problems.`  
**And** the data says paused and carries the budget share, the guard and the question count  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], d["budget_used"], d["guard"], d["open_escalations"])' "$RUN_DIR/evidence/tc-1603-status.json"` prints `paused 0.92 claims-stopped 0`  
**And** the data carries both health problem messages  
  — verify: `python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["data"]["health_problems"]))' "$RUN_DIR/evidence/tc-1603-status.json"` prints `2`  
**And** the summary holds at most three lines  
  — verify: `python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["data"]["summary"].splitlines()))' "$RUN_DIR/evidence/tc-1603-status.json"` prints `3`  

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" resume
rm -rf "$FACTORY_HOME"
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-05/summary.md`.
