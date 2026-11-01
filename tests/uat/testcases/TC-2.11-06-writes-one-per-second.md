# TC-2.11-06: writes go one at a time, at most one per second, under each Agent's own name

Proves Story 2.11 acceptance criterion 2's pace and identity: GitHub writes go one at a time, at most one per
second, across all Agents, and every body is signed by the Agent that asked — its display name and its Role.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: the same scratch home as TC-2.11-01. The stand-in `gh` stamps every call with
`time.time()`, so the gap between two writes is visible in `evidence/gh-calls.jsonl`.

## Preconditions

- [ ] Anyone may comment: the scratch config and PR 42 exist (verify: `grep -c '"pr", "create"' "$UAT_GH_LOG"` is at least `1`)

---

### TC-2.11-06: two writes from two Agents are at least one second apart

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Pace"; `GitHubApi`; AD-14

**Given** a shell registered as the Delivery Manager, then one registered as the Architect  
**When** each posts one comment in a row  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21106-dm.json"
{"request_id": "delivery-manager:comment:uat:pace", "target": "pr", "number": 42, "text": "One point per comment."}
JSON
cat "$RUN_DIR/evidence/tc-21106-dm.json"
python3 "$RUN_DIR/write-session.py" architect architect Zhongli >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21106-architect.json"
{"request_id": "architect:comment:uat:pace", "target": "pr", "number": 42, "text": "The design agrees."}
JSON
cat "$RUN_DIR/evidence/tc-21106-architect.json"
grep '"issue", "comment"' "$UAT_GH_LOG" | tail -2 > "$RUN_DIR/evidence/tc-21106-calls.jsonl"
python3 "$RUN_DIR/gap.py" "$RUN_DIR/evidence/tc-21106-calls.jsonl" > "$RUN_DIR/evidence/tc-21106-gap.txt"
```
**Then** both answers are `ok`  
**And** the two `issue comment` calls are at least 1.0 s apart — verify: `cat "$RUN_DIR/evidence/tc-21106-gap.txt"` prints `1.0` or more  
**And** each body is signed by its own Agent — verify: one stdin holds `**[Domain Keeper · Delivery Manager]**` with `factory-agent=delivery-manager`, the other holds `**[Zhongli · Architect]**` with `factory-agent=architect`  
**And** the later call waited on the runner's write gate, not on the Agent: the two calls were made in one shell, one after the other  

**Cleanup**:
```bash
true
```

## Observed

1. The Delivery Manager's comment answered `ok`, then the Architect's answered `ok`.
2. The two `issue comment` calls were 1.04 s apart.
3. The bodies were `**[Domain Keeper · Delivery Manager]**` / `factory-agent=delivery-manager` and
   `**[Zhongli · Architect]**` / `factory-agent=architect`.
