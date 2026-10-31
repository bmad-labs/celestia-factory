# TC-1.16-01: The status fits three plain lines

Proves Story 1.16 acceptance criterion 1 on the real runner and the real CLI: `celestia status` answers a
running Factory in at most three short lines that give the Agent states, today's budget with the guard
that is on, the open health problems and whether a question waits for the User.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-05`).

**Host / environment**: a scratch Factory home on a short path, served by the real `runner_app.py` from a
scratch copy of `runtime/` whose `factory.toml` holds `budget_usd_per_day = 100`. Five shared Agents are
registered, and a stand-in `claude` at `<home>/../tools/claude/2.1.308/claude` answers
`agents --json` with their pids and states, so the tick keeps those states and opens no health problem.
One meter reading reports $92.00. No GitHub, no keychain, no product repo, no Claude Code turn.

## Preconditions

- [ ] `$PROJECT_ROOT` and `$RUN_DIR/evidence/` exist (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The registry holds five Agents with three `busy`, one `idle` and one `blocked`
  (verify: `python3 -c 'import json,os; print([s["status"] for s in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"]])'`
  prints `['busy', 'idle', 'busy', 'blocked', 'busy']`)
- [ ] `budget.json` holds 92 % with `claims-stopped` (verify: `python3 -c 'import json,os; d=json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/budget.json")); print(d["spent_usd"], d["budget_usd"], d["guard"])'`
  prints `92.0 100.0 claims-stopped`)
- [ ] `$FACTORY_HOME/registry/health.json` is absent (verify: `test ! -f "$FACTORY_HOME/registry/health.json"`)

---

### TC-1.16-01: One call gives every fact in three lines

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-12 "Status source", AD-13 "Budget guard"; `03-ingress-api/user-control.md` "Example"; `01-project-structure/modules.md` `GetStatusUseCase`

**Given** a running Factory with three Agents working, one idle and one blocked on a permission prompt,
92 % of today's budget spent with the claims guard on, and no health problem  
**When** the User runs `celestia status`  
```bash
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-1601-status.txt" 2>&1
```  
**Then** the command exits 0  
**And** the first line says running and the Agent states, with working and idle as counts  
  — verify: `head -1 "$RUN_DIR/evidence/tc-1601-status.txt"` prints `Running. 3 working, 1 idle, 1 blocked.`  
**And** the second line gives today's budget and the guard, or says no health problem  
  — verify: `sed -n '2p' "$RUN_DIR/evidence/tc-1601-status.txt"` prints `Budget used today: 92 %. Guard on: claims stopped. No health problem.`  
**And** the third line names the blocked Agent and says no question waits  
  — verify: `sed -n '3p' "$RUN_DIR/evidence/tc-1601-status.txt"` prints `Neuvillette is blocked. Look in its tab. No question for you.`  
**And** the summary holds at most three lines, each short  
  — verify: `python3 -c 'import json,sys; lines=json.load(open(sys.argv[1]))["data"]["summary"].splitlines(); print(len(lines), [len(line) for line in lines])' "$RUN_DIR/evidence/tc-1601-status.json"` prints `3 [38, 69, 61]`  

**Cleanup**:
```bash
rm -rf "$FACTORY_HOME"
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-05/summary.md`.
