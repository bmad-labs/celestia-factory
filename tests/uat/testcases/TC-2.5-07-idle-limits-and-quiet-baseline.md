# TC-2.5-07: The idle trigger respects the token minimum and the quiet baseline

Proves Story 2.5 acceptance criteria 5 (second half) and 6 on a real runner: an idle session below
`active_compact_idle_min_tokens` is not compacted however long it waits, and a session whose meter cost is
still at `quiet_baseline_cost_usd` is not compacted after `active_compact_idle_min` either.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-18`).

**Host / environment**: the same scratch home and stand-in `claude` as TC-2.5-01. The state is seeded with
`written_at` 45 and 90 minutes back, so the real idle trigger sees a session that has waited long enough;
no case waits 40 real minutes.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock`
- [ ] The bell of `po` is absent (verify: `test ! -e "$FACTORY_HOME/registry/doorbell/po.bell"`)

---

### TC-2.5-07: No doorbell below the token minimum and at the baseline

**Priority**: High
**Design Ref**: `05-claude-code-integration/compaction.md` "Quiet sessions (D27)" and the `Flow` idle branch; `01-project-structure/configuration.md` `active_compact_idle_min_tokens`, `quiet_baseline_cost_usd`

**Given** a `po` session registered `idle`  
**When** it waits 45 minutes with 90,000 tokens and no baseline, and then 90 minutes with 150,000 tokens and a cost equal to its baseline  
```bash
sh -c '
  . "$RUN_DIR/env.sh"
  python3 "$RUN_DIR/write-session.py" po po Nahida idle 10 "$(cat "$RUN_DIR/evidence/tc-2503-window.txt")" 2026-10-31T00:00:00Z
  session=$(python3 "$RUN_DIR/session-id.py" po)
  rm -f "$FACTORY_HOME/registry/doorbell/po.bell"
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 90000
  python3 "$RUN_DIR/seed-state.py" "$session" normal 45 "" "" false 18.0 > "$RUN_DIR/evidence/tc-2507-seeded-a.json"
  sleep 15
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2507-state-a.json"
  test -f "$FACTORY_HOME/registry/doorbell/po.bell" && cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-2507-bell-a.txt" || echo "no bell" > "$RUN_DIR/evidence/tc-2507-bell-a.txt"
  latest=$(python3 -c "import json,sys; lines=[json.loads(l) for l in open(sys.argv[1])]; print([r for r in lines if r[\"scope\"]==\"checkpoint\"][-1][\"id\"])" "$FACTORY_HOME/gate/state/.factory/agents/po/handover/notes.jsonl")
  python3 "$RUN_DIR/write-meter.py" "$session" 4.21 150000
  python3 "$RUN_DIR/seed-state.py" "$session" normal 90 "$latest" 4.21 false 30.0 > "$RUN_DIR/evidence/tc-2507-seeded-b.json"
  sleep 15
  cp "$FACTORY_HOME/meter/$session.state.json" "$RUN_DIR/evidence/tc-2507-state-b.json"
  test -f "$FACTORY_HOME/registry/doorbell/po.bell" && cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-2507-bell-b.txt" || echo "no bell" > "$RUN_DIR/evidence/tc-2507-bell-b.txt"
'  
**Then** the low-token session rang nothing — verify: `cat "$RUN_DIR/evidence/tc-2507-bell-a.txt"` prints `no bell`  
**And** its state stayed at `normal` with its original `written_at`, so no step began — verify: `python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d['phase'] == 'normal' and d['written_at'] == json.load(open(sys.argv[2]))['written_at'])" "$RUN_DIR/evidence/tc-2507-state-a.json" "$RUN_DIR/evidence/tc-2507-seeded-a.json"` prints `True`  
**And** the quiet session rang nothing — verify: `cat "$RUN_DIR/evidence/tc-2507-bell-b.txt"` prints `no bell`  
**And** its state kept the same phase and clock — verify: the same comparison prints `True` for the B files  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/meter/$(python3 "$RUN_DIR/session-id.py" po).state.json" "$FACTORY_HOME/registry/doorbell/po.bell"
```

## Observed (2026-11-01)

1. Scenario A: the bell stayed absent for 15 s (three ticks) with 90,000 tokens and 45 idle minutes,
   although the baseline was absent; the state file kept `written_at` 45 minutes back.
2. Scenario B: the bell stayed absent with 150,000 tokens, 90 idle minutes and `cost_usd` 4.21 equal to
   `quiet_baseline_cost_usd` 4.21; the state kept its phase and clock.
